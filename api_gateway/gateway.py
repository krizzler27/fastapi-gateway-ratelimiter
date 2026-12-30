from fastapi.responses import Response
from httpx import AsyncClient
import httpx
from fastapi import APIRouter, HTTPException, Depends, Request, BackgroundTasks
from api_gateway.schemas import ServiceRequest, GatewayResponse
from api_gateway.services import get_service_url, get_http, check_rate_limit, redis_stream
import asyncio
import random
from api_gateway.config import config
from api_gateway.logger import logging
import time

router = APIRouter()

@router.post("/route", response_model=GatewayResponse)
async def route_request(request: ServiceRequest, http: AsyncClient = Depends(get_http)):
    base_url = get_service_url(request.service_name)
    target_url = f"{base_url}/{request.endpoint.strip('/')}"
    print(request.model_dump())
    logging.info(f"Routing request: {request.service_name} -> {request.endpoint}")

    try:
        if request.method.upper() == "GET":
            response = await http.get(target_url, params=request.params)

        elif request.method.upper() == "POST":
            response = await http.post(target_url, json=request.params)

        elif request.method.upper() == "PUT":
            response = await http.put(target_url, json=request.params)

        elif request.method.upper() == "PATCH":
            response = await http.patch(target_url, json=request.params)

        elif request.method.upper() == "DELETE":
            response = await http.delete(target_url, params=request.params)

        else:
            raise HTTPException(
                status_code=405, detail="Unsupported Method"
            )

        return GatewayResponse(status="success", data=response.json())

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=str(e)
        )

@router.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def catch_all(
    full_path: str,
    request: Request,
    background_task: BackgroundTasks,
    max_retries: int = 5, delay: int = 1,
    http: AsyncClient = Depends(get_http),
    _ = Depends(check_rate_limit)
):

    start = time.perf_counter()

    # Header handling
    headers = {
        k:v for k,v in request.headers.items()
        if k.lower() in {"authorization", "content-type"}
    }

    status_code = 500
    event = ""

    try:
        for attempt in range(max_retries):
            try:
                response = await http.request(
                    url=f"{config.APP_BASE_URL}{request.url.path}",
                    method=request.method,
                    params=request.url.query,
                    content= await request.body(),
                    headers=headers
                )
                status_code, event = response.status_code, response.content

                return Response(
                    content=response.content,
                    status_code=response.status_code,
                    media_type=response.headers.get("content-type")
                )

            except HTTPException as e:
                if attempt == max_retries - 1:
                    status_code, event = e.status_code, e.detail
                    raise e

                backoff = random.uniform(0, delay * (2 ** attempt))
                await asyncio.sleep(backoff)

            except httpx.ConnectError:
                status_code, event = 502, "Server Unreachable"
                raise HTTPException(
                    status_code=502, detail="Server Unreachable"
                )

            except httpx.ConnectTimeout:
                status_code, event = 504, "API Gateway Timed out"
                raise HTTPException(
                    status_code=504, detail="API Gateway Timed out"
                )

            except httpx.HTTPError as e:
                status_code, event = 502, f"Upstream Error: {e}"
                raise HTTPException(
                    status_code=502, detail=f"Upstream Error: {e}"
                )

            except Exception as e:
                status_code, event = 500, str(e)
                raise HTTPException(
                    status_code=500, detail=str(e)
                )

    finally:
        log = {
            "client_ip" : request.client.host,
            "path": request.url.path,
            "method": request.method,
            "status_code" : status_code,
            "event": event,
            "latency_ms" : (time.perf_counter() - start) * 1000
        }

        background_task.add_task(redis_stream, request.app.state.redis_breaker, request.app.state.redis, config.REDIS_STREAM_NAME, log)

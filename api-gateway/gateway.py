from fastapi.responses import Response
from httpx import AsyncClient
import httpx
from fastapi import APIRouter, HTTPException, Depends, Request
from schemas import ServiceRequest, GatewayResponse
from services import get_service_url, get_http, APP_BASE_URL

from logger import logging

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
async def catch_all(full_path: str, request: Request, http: AsyncClient = Depends(get_http)):

    # Header handling

    headers = {
        k:v for k,v in request.headers.items()
        if k.lower() in {"authorization", "content-type"}
    }

    try:
        response = await http.request(
            url=f"{APP_BASE_URL}{request.url.path}",
            method=request.method,
            params=request.url.query,
            content= await request.body(),
            headers=headers
        )

        return Response(
            content=response.content,
            status_code=response.status_code,
            media_type=response.headers.get("content-type")
        )

    except httpx.ConnectError:
        raise HTTPException(
            status_code=502, detail="Server Unreachable"
        )

    except httpx.ConnectTimeout:
        raise HTTPException(
            status_code=504, detail="API Gateway Timed out"
        )

    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=502, detail=f"Upstream Error: {e}"
        )

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=str(e)
        )

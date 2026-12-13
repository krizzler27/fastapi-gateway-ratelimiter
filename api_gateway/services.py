from fastapi import Request
from fastapi.exceptions import HTTPException
from httpx import AsyncClient
from api_gateway.config import config
import asyncio
import time


services = {
    "entry" : f"{config.APP_BASE_URL}"
}

def get_service_url(service_name: str) -> str:

    if service_name in services:
        return services[service_name]
    else:
        raise ValueError(f"Service {service_name} not registered")

def get_http(request: Request) -> AsyncClient:
    return request.app.state.http

async def check_rate_limit(request: Request):
    start = time.perf_counter()
    rate_limiter = request.app.state.rate_limiter
    client_ip = request.client.host

    data = await rate_limiter.is_allowed(client_ip)

    log = {
        "client_ip" : request.client.host,
        "path": request.url.path,
        "method": request.method,
        "status_code" : 429,
        "event": "Too many Requests",
        "latency_ms" : (time.perf_counter() - start) * 1000
    }


    if not data.get("allowed"):
        asyncio.create_task(redis_stream(request.app.state.redis, config.REDIS_STREAM_NAME, log))

        raise HTTPException(
            status_code=429,
            detail={"message" : "Too many Requests"},
            headers = {
                "Retry-After" : str(data["retry_after"]),
                "X-RateLimit-Remaining" : str(data["remaining"])
            }
        )

async def redis_stream(redis, redis_key, log):
    await redis.xadd(redis_key, log)

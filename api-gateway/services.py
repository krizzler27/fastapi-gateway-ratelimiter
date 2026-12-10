from fastapi import Request
from fastapi.exceptions import HTTPException
from httpx import AsyncClient

APP_BASE_URL = "http://localhost:8001"

services = {
    "entry" : f"{APP_BASE_URL}"
}

def get_service_url(service_name: str) -> str:

    if service_name in services:
        return services[service_name]
    else:
        raise ValueError(f"Service {service_name} not registered")

def get_http(request: Request) -> AsyncClient:
    return request.app.state.http

async def check_rate_limit(request: Request):
    rate_limiter = request.app.state.rate_limiter
    client_ip = request.client.host

    data = await rate_limiter.is_allowed(client_ip)

    if not data.get("allowed"):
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

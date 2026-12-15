from fastapi import Request
from fastapi.exceptions import HTTPException
from httpx import AsyncClient
import asyncio
import time
import json


from api_gateway.config import config
from api_gateway.logger import logging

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
    redis = request.app.state.redis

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
        REDIS_RATELIMIT_COUNTER: str = f"rl:{client_ip}:counter"

        count = await request.app.state.violation_script(
            keys=[REDIS_RATELIMIT_COUNTER],
            args=[3600]
        )

        if count == 1:
            violation_info = {
                "client_id" : client_ip,
                "count" : count
            }

            asyncio.create_task(
                kafka_producer(
                request.app.state.kafka_producer,
                key=client_ip,
                value=json.dumps(violation_info).encode("utf-8")
            ))

        raise HTTPException(
            status_code=429,
            detail={"message" : "Too many Requests"},
            headers = {
                "Retry-After" : str(data["retry_after"]),
                "X-RateLimit-Remaining" : str(data["remaining"])
            }
        )

async def redis_stream(redis, redis_key, log):
    await redis.xadd(redis_key, log, maxlen=2500, approximate=True)

async def kafka_producer(kafka_producer, key, value):
    try:
        fut = await kafka_producer.produce(
            topic=config.KAFKA_RL_VIOLATION_TOPIC,
            key=key,
            value=value
        )
        await fut
    except Exception as e:
        logging.error(f"Task was never retrieved. {e}")

from contextlib import asynccontextmanager
from httpx import AsyncClient, Limits, Timeout
from fastapi.responses import JSONResponse
from fastapi import FastAPI
import redis.asyncio as redis

from gateway import router as gateway
from rate_limiter import TokenBucket


@asynccontextmanager
async def lifespan(app: FastAPI):

    app.state.http = AsyncClient(
        limits = Limits(
            max_connections=25,
            max_keepalive_connections=10,
            keepalive_expiry=30.0
        ),
        timeout=Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)
    )

    app.state.redis = redis.Redis(host="localhost", port=6379, decode_responses=True)
    app.state.rate_limiter = TokenBucket(redis=app.state.redis, refill_rate=1, limit=20, window_seconds=60)

    yield
    await app.state.redis.close()
    await app.state.http.aclose()

app = FastAPI(title="API Gateway", lifespan=lifespan)

@app.get("/health")
def health():
    return {"Message" : "API Gateway is Healthy"}

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"error": str(exc)}
    )


app.include_router(gateway)

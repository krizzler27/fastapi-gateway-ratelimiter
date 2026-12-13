import asyncio
from contextlib import asynccontextmanager
from httpx import AsyncClient, Limits, Timeout
from fastapi.responses import JSONResponse
from fastapi import FastAPI

import redis.asyncio as r
from db.redis_engine import redis_client as redis
from db.db_engine import Database
from api_gateway.gateway import router as gateway
from api_gateway.rate_limiter import TokenBucket
from api_gateway.config import config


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

    app.state.redis = redis
    app.state.rate_limiter = TokenBucket(redis=app.state.redis, refill_rate=1, limit=20, window_seconds=60)

    try:
        await redis.xgroup_create(config.REDIS_STREAM_NAME, "requests", id="$", mkstream=True)
    except r.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise

    stop_event = asyncio.Event()

    db_session = Database()
    import db.models
    db_session.create_tables()

    from api_gateway.worker import run_worker
    worker_task = asyncio.create_task(run_worker(stop_event))

    yield

    stop_event.set()
    await worker_task

    db_session.dispose()
    await app.state.redis.close()
    await app.state.http.aclose()

app = FastAPI(title="API gateway", lifespan=lifespan)

@app.get("/health")
def health():
    return {"Message" : "API gateway is Healthy"}

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"error": str(exc)}
    )


app.include_router(gateway)

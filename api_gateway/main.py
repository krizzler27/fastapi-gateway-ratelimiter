import asyncio
from contextlib import asynccontextmanager
from httpx import AsyncClient, Limits, Timeout
from fastapi.responses import JSONResponse
from fastapi import FastAPI
from confluent_kafka.aio import AIOProducer, AIOConsumer
from confluent_kafka.admin import AdminClient, NewTopic

import redis.asyncio as r
from db.redis_engine import redis_client as redis
from db.db_engine import Database
from api_gateway.gateway import router as gateway
from api_gateway.rate_limiter import TokenBucket
from api_gateway.config import config
from api_gateway.redis_lua import RL_VIOLATION_LUA
from api_gateway.logger import logging
from api_gateway.circuit_breaker import CircuitBreaker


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
    app.state.violation_script = app.state.redis.register_script(RL_VIOLATION_LUA)

    app.state.redis_breaker = CircuitBreaker("redis")
    try:
        await redis.xgroup_create(config.REDIS_STREAM_NAME, "requests", id="$", mkstream=True)
    except r.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


    admin_client = AdminClient(
        {
            "bootstrap.servers" : config.BOOTSTRAP_SERVERS
        }
    )

    all_topics = admin_client.list_topics(timeout=5)
    if config.KAFKA_RL_VIOLATION_TOPIC in all_topics.topics:
        logging.info(f"{config.KAFKA_RL_VIOLATION_TOPIC} Topic Already Exists")

    else:
        new_topic = NewTopic(topic=config.KAFKA_RL_VIOLATION_TOPIC, num_partitions=2, replication_factor=1)
        admin_client.create_topics([new_topic])
        logging.info(f"{config.KAFKA_RL_VIOLATION_TOPIC} Topic Created")

    producer_config = {
        "bootstrap.servers" : config.BOOTSTRAP_SERVERS
    }

    consumer_config = {
        "bootstrap.servers" : config.BOOTSTRAP_SERVERS,
        "group.id" : "violation-tracker",
        "auto.offset.reset": "earliest"
    }

    app.state.kafka_producer = AIOProducer(producer_config)
    app.state.kafka_consumer = AIOConsumer(consumer_config)


    stop_event = asyncio.Event()

    db_session = Database()
    import db.models
    await db_session.create_tables()

    from api_gateway.worker import run_worker
    worker_task = asyncio.create_task(run_worker(stop_event, app.state.kafka_consumer))

    yield

    stop_event.set()
    await worker_task

    await app.state.kafka_producer.flush()
    await app.state.kafka_consumer.close()
    await app.state.kafka_producer.close()

    await db_session.dispose()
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

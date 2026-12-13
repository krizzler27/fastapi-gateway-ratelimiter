from api_gateway.config import config
from db.redis_engine import redis_client as redis
from api_gateway.schemas import AnalyticsData
from db.models import Analytics
from db.db_engine import Database
import asyncio

db = Database()

async def read_redis_stream(stop_event):

    while not stop_event.is_set():
        messages = await redis.xreadgroup("requests", "consume-requests", {config.REDIS_STREAM_NAME: ">"}, count=5, block=1000)

        if not messages:
            continue
        else:
            for stream_name, entries in messages:
                for msg_id, data in entries:
                    print(msg_id, data)
                    validate_data = AnalyticsData.model_validate(data)
                    with db.write_session() as session:
                        data = Analytics(**validate_data.model_dump())
                        session.add(data)

                    await redis.xack(config.REDIS_STREAM_NAME, "requests", msg_id)

async def run_worker(stop_event):
    await asyncio.create_task(read_redis_stream(stop_event))

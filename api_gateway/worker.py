from api_gateway.config import config
from db.redis_engine import redis_client as redis
from api_gateway.schemas import AnalyticsData
from db.models import Analytics
from db.db_engine import Database
import asyncio
import json

from api_gateway.logger import logging

db = Database()

async def read_redis_stream(stop_event):

        while not stop_event.is_set():
            try:
                messages = await redis.xreadgroup("requests", config.REDIS_CONSUMER_NAME, {config.REDIS_STREAM_NAME: ">"}, count=5, block=250)

                if not messages:
                    continue
                else:
                    for stream_name, entries in messages:
                        for msg_id, data in entries:
                            print(msg_id, data)
                            validate_data = AnalyticsData.model_validate(data)
                            async with db.session() as session:
                                data = Analytics(**validate_data.model_dump())
                                session.add(data)

                            await redis.xack(config.REDIS_STREAM_NAME, "requests", msg_id)
            except Exception as e:
                logging.error(f"Error Occured : {e}")
                await asyncio.sleep(0.5) # to prevent spamming error logs tightly while Redis is down


async def kafka_violations(stop_event, consumer):
    await consumer.subscribe([config.KAFKA_RL_VIOLATION_TOPIC])
    try:
        while not stop_event.is_set():
            msg = await consumer.poll(1.0)
            if msg is None:
                continue

            if msg.error():
                logging.error(f"Error occured in Kafka consumer {msg.error()}")
                continue

            task = msg.value().decode("utf-8")
            task = json.loads(task)

            #! Todo
            # if user record exist in db and count less than 10:
                # update count in db
            # else:
                # block the IP and send a mail.

            logging.info("Kafka Consumer is processed an event")
            await asyncio.sleep(0.1)

    except Exception as e:
        logging.error(f"Unexpected error occured: {e}")

async def run_worker(stop_event, kafka_conusmer):

    async with asyncio.TaskGroup() as tg:
        tg.create_task(read_redis_stream(stop_event))
        tg.create_task(kafka_violations(stop_event, kafka_conusmer))

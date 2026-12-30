import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from api_gateway.config import config

_redis_instance = None

def get_redis():
    global _redis_instance
    if not _redis_instance:
        _redis_instance = redis.Redis(host=config.REDIS_HOST, port=config.REDIS_PORT, decode_responses=True,
            socket_timeout=0.5, socket_connect_timeout=1, retry_on_timeout=False, retry=Retry(NoBackoff(), 0))

    return _redis_instance

redis_client: redis.Redis = get_redis()

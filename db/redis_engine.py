import redis.asyncio as redis
from api_gateway.config import config

_redis_instance = None

def get_redis():
    global _redis_instance
    if not _redis_instance:
        _redis_instance = redis.Redis(host=config.REDIS_HOST, port=config.REDIS_PORT, decode_responses=True)

    return _redis_instance

redis_client: redis.Redis = get_redis()

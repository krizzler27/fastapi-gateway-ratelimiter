from redis_lua import TOKEN_BUCKET_LUA
from abc import abstractmethod, ABC
import redis.asyncio as redis
import time
import uuid
import math

redis = redis.Redis(host="localhost", port=6379, decode_responses=True)

class BaseRateLimiter(ABC):

    def __init__(self, redis, limit: int = 20, window_seconds: int = 60):
        self.redis = redis
        self.limit = limit
        self.window = window_seconds

    @abstractmethod
    def is_allowed(self, key: str) -> dict:
        pass

class FixedWindow(BaseRateLimiter):

    async def is_allowed(self, key: str) -> dict:

        current_window = int(
            time.time() // self.window
        )
        redis_key = f"rl:fixed:{key}:{current_window}"

        pipe = self.redis.pipeline()
        pipe.incr(redis_key)
        pipe.expire(redis_key, self.window)
        count, o = await pipe.execute()
        print(count, o)

        res = {
            "allowed" : count <= self.limit,
            "remaining" : max(0, self.limit - count),
            "retry_after" : (current_window + 1) * self.window - time.time()
        }
        return res

class SlidingWindowLog(BaseRateLimiter):

    async def is_allowed(self, key: str) -> dict:

        now = time.time()
        current_window = now - self.window

        redis_key = f"rl:slide:{key}"
        member = f"{now}:{uuid.uuid4().hex}"

        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(redis_key, 0, current_window) # remove old request from sorted set
            pipe.zadd(redis_key, {member:now})
            pipe.zcard(redis_key) # Count of sorted Set
            pipe.expire(redis_key, self.window)
            _, _, count, _ = await pipe.execute()

        oldest = await self.redis.zrange(redis_key, 0, 0, withscores=True)  # [(member, timestamp)]
        retry_after = oldest[0][1] + self.window - now

        if count <= self.limit:
            return {
                "allowed" : True,
                "remaining" : max(0, self.limit - count),
                "retry_after" : retry_after
            }


        await self.redis.zrem(redis_key, member) # don't count rejected requests
        return {
            "allowed" : False,
            "remaining" : max(0, self.limit - count),
            "retry_after" : retry_after
        }

class SlidingWindowCount(BaseRateLimiter):

    async def is_allowed(self, key: str) -> dict:

        now = time.time() # 90

        #  Which fixed bucket are we in?
        current_window = int(now // self.window) # 90 // 60 = 1  (bucket B)

        # How far into that bucket, as a fraction
        elapsed = (now % self.window) / self.window  # 30 / 60 = 0.5

        current_key = f"rl:slide:{key}:{current_window}" # bucket B
        previous_key = f"rl:slide:{key}:{current_window - 1}" # bucket A

        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.incr(current_key) # count this request in B
            pipe.expire(current_key, self.window * 2) # keep B long enough to be "previous"
            pipe.get(previous_key) # read A's count
            current, _, previous = await pipe.execute() # current = 2, previous = 8

        # A has no key if there were no requests then
        # Prev can be None
        previous = int(previous or 0) # 8

        # Share of A still inside the sliding window
        overall = 1 - elapsed # 1 - 0.5 = 0.5

        # Guessed part from A + counted part from B
        estimate = previous * overall + current # 8 * 0.5 + 2 = 6

        if estimate <= self.limit:
            return True

        await self.redis.decr(current_key) # Over the limit: undo the count for this request
        return False


class TokenBucket(BaseRateLimiter):

    def __init__(self, redis, refill_rate: float, limit: int = 20, window_seconds: int = 60):
        self.refill_rate = refill_rate # Token per seconds
        super().__init__(redis, limit, window_seconds)

        # Time to refill from empty to full. After this, the key is useless.
        self.ttl = math.ceil(self.limit / refill_rate)

        # register_script wraps the Lua text in a callable. redis-py loads it
        # into Redis once, then sends a short hash instead of the full text.
        self.script = redis.register_script(TOKEN_BUCKET_LUA)

    async def is_allowed(self, key: str) -> dict:

        allowed, remaining, retry_after =  await self.script(
            keys=[f"rl:token:{key}"],
            args=[self.limit, self.refill_rate, self.ttl]
        )

        result = {}
        result["allowed"] = True if allowed == 1 else False
        result["remaining"] = remaining
        result["retry_after"] = retry_after

        return result

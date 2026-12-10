import redis.asyncio as redis
import httpx

redis = redis.Redis(host="localhost", port=6379, decode_responses=True)

async def test_rl(host = "http://127.0.0.1:8000/api/entry"):
    async with httpx.AsyncClient() as client:
        for _ in range(500):
            try:
                res = await client.get(host)
                print(res.status_code)
                print(res.text)
            except Exception as e:
                print(e)
        print(await redis.xlen("analytics"))

import asyncio
asyncio.run(test_rl())

from db.redis_engine import redis_client as redis
import httpx

async def test_rl(host = "http://127.0.0.1:8000/api/entry"):
    async with httpx.AsyncClient() as client:
        for _ in range(500):
            try:
                res = await client.get(host)
                print(res.status_code, res.text)
            except Exception as e:
                print(e)
        print(await redis.xlen("analytics"))

import asyncio
asyncio.run(test_rl())

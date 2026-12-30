from collections import Counter
import asyncio
import httpx

# from db.redis_engine import redis_client as redis

async def test_rl(host="http://127.0.0.1:80/api/entry", total=500, concurrency=50):
    sem = asyncio.Semaphore(concurrency)  # max requests in flight

    async def hit(client):
        async with sem:
            try:
                res = await client.get(host)
                print(res.status_code, res.text)
                return res.status_code
            except httpx.HTTPError as e:
                return type(e).__name__

    limits = httpx.Limits(max_connections=concurrency)
    async with httpx.AsyncClient(limits=limits, timeout=10) as client:
        results = await asyncio.gather(*(hit(client) for _ in range(total)))

    print(Counter(results))  # e.g. Counter({429: 400, 200: 100})
    # print("stream length:", await redis.xlen("analytics")) Moved to docker

asyncio.run(test_rl())

"""Scenario 3: Redis Outage Test (timeout / fail-open vs fail-closed)."""

import asyncio

from _helpers import DEFAULT_URL, print_summary, run_docker, send_burst

REDIS_CONTAINER = "api-gateway-redis-1"


async def main() -> None:
    print(f"Pausing {REDIS_CONTAINER} ...")
    run_docker("pause", REDIS_CONTAINER)
    try:
        result = await send_burst(url=DEFAULT_URL, total=30, concurrency=10, timeout=5.0)
        print_summary("Scenario 3: Redis Paused (30 req, concurrency=10)", result)
        print("Expected: fast fail-open (200) or fail-closed (503/429), NO hangs/timeouts.")
    finally:
        print(f"Unpausing {REDIS_CONTAINER} ...")
        run_docker("unpause", REDIS_CONTAINER)


if __name__ == "__main__":
    asyncio.run(main())

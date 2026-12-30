"""Scenario 2: Gateway Node Kill Test (High Availability failover)."""

import asyncio

from _helpers import DEFAULT_URL, print_summary, run_docker, send_burst

TARGET_CONTAINER = "api-gateway-api-gateway-2"


async def main() -> None:
    print(f"Stopping {TARGET_CONTAINER} ...")
    run_docker("stop", TARGET_CONTAINER)
    try:
        result = await send_burst(url=DEFAULT_URL, total=200, concurrency=30)
        print_summary("Scenario 2: Gateway Node Kill (200 req, concurrency=30)", result)
        bad = {k: v for k, v in result["codes"].items() if k not in (200, 429)}
        print("Errors / timeouts / 5xx:", bad or "NONE (PASS)")
    finally:
        print(f"Restarting {TARGET_CONTAINER} ...")
        run_docker("start", TARGET_CONTAINER)


if __name__ == "__main__":
    asyncio.run(main())

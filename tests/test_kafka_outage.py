"""Scenario 4: Kafka Outage & Recovery Test (non-blocking 429 responses)."""

import asyncio

from _helpers import DEFAULT_URL, print_summary, run_docker, send_burst

KAFKA_CONTAINER = "api-gateway-kafka-1"


async def main() -> None:
    print(f"Stopping {KAFKA_CONTAINER} ...")
    run_docker("stop", KAFKA_CONTAINER)
    try:
        result = await send_burst(url=DEFAULT_URL, total=100, concurrency=20, timeout=5.0)
        print_summary("Scenario 4: Kafka Down (100 req, concurrency=20)", result)
        print("Expected: fast 200/429 responses (no hangs waiting on Kafka).")
    finally:
        print(f"Restarting {KAFKA_CONTAINER} ...")
        run_docker("start", KAFKA_CONTAINER)


if __name__ == "__main__":
    asyncio.run(main())

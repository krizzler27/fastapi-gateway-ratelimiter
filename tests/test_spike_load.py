"""Scenario 1: Baseline & Spike Load Test (Concurrency + p95/p99 latency)."""

import asyncio

from _helpers import DEFAULT_URL, print_summary, send_burst


async def main() -> None:
    result = await send_burst(url=DEFAULT_URL, total=500, concurrency=50)
    print_summary("Scenario 1: Spike Load (500 req, concurrency=50)", result)

    # Check PRD criteria: no 5xx/errors, p95 < 15ms, p99 < 30ms
    codes = result["codes"]
    bad = {k: v for k, v in codes.items() if k not in (200, 429)}
    print("Non-200/429 responses:", bad or "NONE (PASS)")
    print(
        "Latency SLA (p95 < 15ms, p99 < 30ms):",
        "PASS" if result["p95_ms"] < 15 and result["p99_ms"] < 30 else "FAIL (needs tuning)",
    )


if __name__ == "__main__":
    asyncio.run(main())

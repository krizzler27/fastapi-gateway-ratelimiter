"""Shared helpers for Milestone 3 Python load & chaos tests."""

from collections import Counter
import asyncio
import subprocess
import time

import httpx

DEFAULT_URL = "http://127.0.0.1:80/api/entry"


def run_docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = max(0, min(len(sorted_values) - 1, int(len(sorted_values) * pct) - 1))
    return round(sorted_values[idx], 2)


async def send_burst(
    url: str = DEFAULT_URL,
    total: int = 200,
    concurrency: int = 50,
    timeout: float = 10.0,
) -> dict:
    """Send `total` GET requests with max `concurrency` in flight."""
    sem = asyncio.Semaphore(concurrency)
    codes: list[int | str] = []
    latencies_ms: list[float] = []

    async def hit(client: httpx.AsyncClient) -> None:
        async with sem:
            t0 = time.perf_counter()
            try:
                res = await client.get(url)
                codes.append(res.status_code)
            except httpx.HTTPError as exc:
                codes.append(type(exc).__name__)
            latencies_ms.append((time.perf_counter() - t0) * 1000)

    limits = httpx.Limits(max_connections=concurrency)
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
        await asyncio.gather(*(hit(client) for _ in range(total)))

    latencies_ms.sort()
    return {
        "codes": Counter(codes),
        "p50_ms": percentile(latencies_ms, 0.50),
        "p95_ms": percentile(latencies_ms, 0.95),
        "p99_ms": percentile(latencies_ms, 0.99),
        "max_ms": round(max(latencies_ms), 2) if latencies_ms else 0.0,
    }


def print_summary(name: str, result: dict) -> None:
    print(f"\n=== {name} ===")
    print(f"codes: {result['codes']}")
    print(
        f"latency_ms: p50={result['p50_ms']}  "
        f"p95={result['p95_ms']}  p99={result['p99_ms']}  max={result['max_ms']}"
    )

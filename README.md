# Distributed API Gateway & Rate Limiter

A learning-focused backend engineering project implementing a stateless **FastAPI** API gateway with distributed rate limiting (**Redis**), real-time usage tracking (**Redis Streams** → **Postgres**), async abuse/security event logging (**Kafka**), dynamic **Nginx** load balancing (**Docker Compose**), and fault-injection/load testing (**Python `httpx` + `asyncio`**).

See [docs/PRD.md](docs/PRD.md) for the full architecture, functional/non-functional requirements, and "Break It" validation plan.

## Architecture & Key Design Decisions

```mermaid
flowchart LR
    Client["Client"] --> Nginx["Nginx (:80)<br/>dynamic DNS + retries"]
    Nginx --> GW["3x api-gateway (:8000)<br/>FastAPI + uvicorn --proxy-headers"]
    GW -->|"Lua + fail-open CB"| Redis["Redis (:6379)<br/>Token Bucket + Streams"]
    GW -->|"allowed"| Server["server (:8001)"]
    GW -.->|"async >=10 429s"| Kafka["Kafka (:9092)<br/>rate-limit-violations"]
    Redis -.->|"XREADGROUP + XACK"| PG["Postgres (:5432)<br/>gateway.analytics"]
```

- **Atomic Redis Lua scripts (`api_gateway/redis_lua.py`):** Token Bucket and `429` violation counting execute atomically inside Redis in one round-trip, avoiding race conditions across 3 concurrent gateway replicas without slow distributed locks.
- **Nginx dynamic load balancing (`nginx/nginx.conf`):** Uses `resolver 127.0.0.11 valid=5s` with `upstream ... resolve`, `proxy_connect_timeout 2s`, and `proxy_next_upstream error timeout` so Nginx tracks dynamic replica IPs and fails over cleanly when a replica stops.
- **Real client IP forwarding:** Nginx sets `X-Forwarded-For` / `X-Real-IP` and `uvicorn` runs with `--proxy-headers` + `FORWARDED_ALLOW_IPS=*` inside the closed Docker network so rate limiting keys on the caller IP rather than Nginx's container IP.
- **Decoupled async pipelines:** Request analytics (`analytics` Redis Stream, bounded with `maxlen=2500`) and abuse alerts (Kafka `rate-limit-violations`) run off the HTTP hot path via `asyncio.create_task` / `BackgroundTasks` and async Postgres (`sqlalchemy[asyncio]` + `psycopg`).
- **Reusable circuit breaker (`api_gateway/circuit_breaker.py`):** In-memory per-replica `CLOSED` / `OPEN` / `HALF-OPEN` breaker (thread-safe, cancellation-safe, generation-guarded) paired with short Redis timeouts (`socket_timeout=0.5`, `0` retries) for fast `fail-open` degradation.

## Running & Testing Locally

- **Start the stack:** `docker compose up -d --build` (exposes Nginx on `http://localhost:80`).
- **Run Milestone 3 tests** (`tests/`):
  - `uv run python tests/test_flow.py` — sequential flow check
  - `uv run python tests/test_spike_load.py` — 500 concurrent requests + `p50`/`p95`/`p99`
  - `uv run python tests/test_gateway_failover.py` — stops `api-gateway-api-gateway-2` under load
  - `uv run python tests/test_redis_outage.py` — pauses Redis to test circuit breaker + `fail-open`
  - `uv run python tests/test_kafka_outage.py` — stops Kafka during a `429` flood

## Current Progress

**Status: Completed** *(Milestones 1–3 done; Milestone 4 optional)*

- **Milestone 1 (Complete):**
  - Mock/sample backend service (`server/`)
  - Async reverse-proxy API gateway (`api_gateway/`) using `httpx.AsyncClient` with lifespan connection pooling and upstream error/timeout handling
  - Redis-backed Token Bucket rate limiter (Lua script) returning `429 Too Many Requests` with `Retry-After` and `X-RateLimit-Remaining` headers
- **Milestone 2 (Complete):**
  - Non-blocking Redis Streams usage tracking producer (`analytics` stream, bounded with `maxlen=2500`) for both allowed and `429` requests
  - Async Redis Streams consumer worker (`api_gateway/worker.py`) validating events with Pydantic and persisting to **Postgres** (`gateway.analytics`) via `XREADGROUP` + `XACK` with per-replica consumer names (`socket.gethostname()`)
  - Kafka violation alerting (`rate-limit-violations`): atomic Redis Lua `429` threshold counter, non-blocking `confluent-kafka` `AIOProducer`, and `AIOConsumer` worker
  - Full **Docker Compose** stack with 3 `api-gateway` replicas behind **Nginx** (`upstream` + `zone` + dynamic DNS `resolve`, `X-Forwarded-For` / `uvicorn --proxy-headers`), `server`, `redis`, `kafka`, and `postgres`
- **Milestone 3 (Complete):** Load & chaos testing with pure Python (`httpx` + `asyncio`) scripts in `tests/` + reusable async circuit breaker (`api_gateway/circuit_breaker.py`) with `fail-open` Redis fallback
- **Milestone 4 (Optional):** Minimal `pytest` unit/integration test suite without live Docker containers

## Milestone 3 "Break It" Results (3 Replicas, Local Docker Desktop)

| Scenario | Codes | Latency (`p50` / `p95` / `p99`) | Outcome |
| --- | --- | --- | --- |
| **1. Spike Load** (`500` req, `c=50`) | `429: 473, 200: 27` | `586 / 1966 / 3385 ms` | Correctness PASS (0 errors); end-to-end latency reflects local Docker Desktop at `c=50` |
| **2. Gateway Kill** (`stop api-gateway-2`) | `429: 189, 200: 6, 502: 5` | `215 / 856 / 2188 ms` | Improved from `30` × `10s` `ReadTimeout`s after adding Nginx `proxy_connect_timeout` + `proxy_next_upstream` |
| **3. Redis Outage — Wave 1** (`pause redis`) | `200: 40` | `127 / 630 / 640 ms` | Tripped `redis` circuit breaker cleanly with zero `5xx`/timeouts (`fail-open`) |
| **3. Redis Outage — Wave 2** (breaker `OPEN`) | `200: 40` | `76 / 168 / 261 ms` | Fast `fail-open` (**30× faster `p95`** than initial `5099 ms` timeout) |
| **4. Kafka Outage** (`stop kafka`) | `200: 100` | `174 / 507 / 584 ms` | Non-blocking, 0 errors (ran during Redis breaker's 30s `OPEN` cooldown right after Scenario 3) |

## Learning Resources & References

- API Gateway Learning and Reference: https://python.plainenglish.io/how-i-built-a-mini-internal-api-gateway-using-fastapi-and-pydantic-bd572420b52d
- Rate Limit and Its Types: https://youtu.be/7y0KWxaUn-E
- What is an API Gateway: https://youtu.be/6ULyxuHKxg8
- Docker Learning: https://www.youtube.com/watch?v=_YEUMen_khg&t=5189s
- Nginx Learning: https://youtu.be/7FpSPSlJj-0
- Circuit breaker: https://www.youtube.com/watch?v=tDjWUUf3f3E

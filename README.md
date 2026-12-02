# Distributed API Gateway & Rate Limiter

A learning-focused backend engineering project implementing a stateless **FastAPI** API gateway with distributed rate limiting (**Redis**), real-time usage tracking (**Redis Streams**), async abuse/security event logging (**Kafka**), and fault-injection/load testing (**Locust** / **k6**).

See [docs/PRD.md](docs/PRD.md) for the full architecture, functional/non-functional requirements, and "Break It" validation plan.

## Current Progress

- **Milestone 1 (In Progress):**
  - Mock/sample backend service (`app/`)
  - Async reverse-proxy API gateway (`api-gateway/`) using `httpx.AsyncClient` with lifespan connection pooling and upstream error/timeout handling
  - *Next:* Redis-backed distributed rate limiter (`429 Too Many Requests`, `Retry-After`, `X-RateLimit-Remaining`)
- **Milestone 2 (Planned):** Multi-replica gateway behind a load balancer in Docker Compose, Redis Streams usage tracking, and Kafka violation producer/consumer
- **Milestone 3 (Planned):** Load & chaos testing with Locust / k6 (`p95`/`p99` latency and recovery benchmarks)

## Learning Resources & References

- API Gateway Learning and Reference: https://python.plainenglish.io/how-i-built-a-mini-internal-api-gateway-using-fastapi-and-pydantic-bd572420b52d
- Rate Limit and Its Types: https://youtu.be/7y0KWxaUn-E
- What is an API Gateway: https://youtu.be/6ULyxuHKxg8

## PRD: Distributed API Gateway & Rate Limiter

### 1. Objective & System Overview

Build a multi-node API gateway that intercepts incoming HTTP requests, enforces global rate limits in real time without database polling, and logs abuse/security events asynchronously. To verify production readiness, you will systematically break the system using synthetic traffic spikes and simulated infrastructure failures.

### 2. Core Architecture & Tech Stack

* **Edge / Routing Layer:** Cloudflare (DNS / Workers / Reverse Proxy) or Nginx/Docker network acting as the load balancer distributing traffic across gateway instances.
* **API Gateway Nodes (2+ Replicas):** Stateless Python (FastAPI) or Node.js/Go containers running identical application code.
* **Shared State & Stream Store:** Redis (using Redis Streams + Lua scripts or atomic counters for race-condition-free rate limiting).
* **Asynchronous Event Pipeline:** Apache Kafka (producer on the gateway, consumer worker for security/audit logging) and Celery (optional background remediation tasks).
* **Containerization:** Docker & Docker Compose (to spin up multiple gateway replicas, Redis, and Kafka locally or on your cloud VM).
* **Load & Chaos Testing:** Pure **Python** (`httpx` + `asyncio`) scripts in `tests/`.

---

### 3. Functional Requirements

| ID | Feature | Requirement & Acceptance Criteria |
| --- | --- | --- |
| **FR-1** | **Gateway Routing** | Forward valid incoming requests (e.g., `/api/v1/resource`) to a mock downstream backend service and return its response. |
| **FR-2** | **Distributed Rate Limiting** | Enforce a sliding-window or token-bucket limit (e.g., 10 requests/minute per API key/IP) shared across all gateway replicas via Redis. |
| **FR-3** | **Throttling Response** | Reject excess requests immediately at the gateway with HTTP `429 Too Many Requests` and include `Retry-After` and `X-RateLimit-Remaining` headers. |
| **FR-4** | **Real-Time Usage Tracking** | Publish request metadata to a **Redis Stream** so usage metrics update without blocking the main HTTP response path. |
| **FR-5** | **Abuse Event Publishing** | When a client triggers repeated `429` rejections, publish a security alert event to a **Kafka** topic (`rate-limit-violations`) for an asynchronous consumer to process and log. |

---

### 4. Non-Functional Requirements (SLAs to Measure)

* **Gateway Overhead Latency:** Keep `p95` added latency under **15 ms** and `p99` under **30 ms** during normal traffic.
* **Consistency Under Concurrency:** Under parallel burst traffic across multiple gateway nodes, total allowed requests must not exceed the configured quota due to race conditions.
* **Graceful Degradation (Fail-Open vs. Fail-Closed):** Define and enforce whether the gateway allows traffic (`fail-open`) or blocks traffic (`fail-closed`) if Redis becomes unreachable.

---

### 5. Testing & "Break It" Validation Plan

Because you have no live users yet, execute these four test stages using **Python (`httpx` + `asyncio`)** scripts in `tests/`:

1. **Baseline & Spike Load Test (Concurrency Check)**
* **Action:** Ramp up from 10 to 500+ virtual users hitting multiple gateway replicas simultaneously with the same API key.
* **Verify:** Exactly $N$ requests succeed (`200 OK`) per window and the rest return `429` without race-condition leaks. Check `http_req_duration` (`p95`/`p99`) and `http_req_failed` rates.


2. **Gateway Node Kill Test (High Availability)**
* **Action:** While a steady load test is running, stop one of your Docker gateway containers (`docker stop gateway-2`).
* **Verify:** The load balancer routes traffic to the surviving replica(s), rate-limit counts remain accurate in Redis, and `5xx` error rates stay near zero.


3. **Redis Failure / Latency Injection (State Store Outage)**
* **Action:** Pause or stop the Redis container (`docker pause redis`) or inject network delay during active traffic.
* **Verify:** The gateway does not hang or crash; it trips a timeout/circuit breaker and cleanly executes your chosen `fail-open` or `fail-closed` policy.


4. **Kafka Broker Outage & Recovery (Async Resilience)**
* **Action:** Stop the Kafka consumer or broker while flooding a single client to trigger `429` violations.
* **Verify:** Client HTTP responses remain fast (the gateway does not block waiting on Kafka), and once Kafka restarts, queued/retried violation events drain cleanly.



---

### 6. Recommended Build Milestones

1. **Milestone 1:** Single gateway container + mock backend + Redis rate limiter (verify `200` vs. `429` locally).
2. **Milestone 2:** Scale to 2–3 gateway replicas behind a load balancer in Docker Compose + add Redis Streams usage tracking and Kafka violation producer/consumer.
3. **Milestone 3:** Write your **Python (`httpx` + `asyncio`)** test scripts in `tests/`, run the 4 "Break It" scenarios above, and document the `p95`/`p99` latency and recovery behavior in your project README.
4. **Milestone 4 (Optional):** Add a minimal **`pytest`** suite for fast unit/integration tests (schema validation, header allowlisting, and mocked Redis/Kafka failure cases) without requiring live Docker containers.

For a practical walkthrough on scripting load scenarios, setting latency thresholds, and reading test metrics, check out [Distributed load testing with k6](https://www.youtube.com/watch?v=-yCisR-aFBg). This talk shows how to structure k6 scenarios and interpret performance outputs, which directly applies to stress-testing your API gateway.

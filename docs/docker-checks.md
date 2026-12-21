# Docker Compose Inspection Checks

Quick-reference commands for verifying all services in the `api-gateway` Docker Compose stack.

## Stack Status & Logs

```powershell
# List all running containers in the stack
docker compose ps

# Follow logs for a specific service
docker compose logs -f api-gateway
docker compose logs -f server

# Rebuild and restart only the FastAPI services (leaves DBs running)
docker compose up -d --build server api-gateway
```

## 1. Redis (`api-gateway-redis-1`)

List all keys (rate-limiter counters and analytics stream) and check the `analytics` stream length:

```powershell
docker exec api-gateway-redis-1 redis-cli KEYS "*"
docker exec api-gateway-redis-1 redis-cli XLEN analytics
```

Expected: `analytics` and `rl:<client-ip>:counter` keys exist, and `XLEN analytics` matches the number of processed requests.

## 2. Postgres (`api-gateway-postgres-1`)

List tables in the `gateway` schema (plain `\dt` only shows `public`) and count persisted rows:

```powershell
docker exec api-gateway-postgres-1 psql -U kriz -d gateway_limiter -c "\dt gateway.*" -c "SELECT COUNT(*) FROM gateway.analytics;"
```

Optional — inspect the first 5 rows:

```powershell
docker exec api-gateway-postgres-1 psql -U kriz -d gateway_limiter -c "SELECT * FROM gateway.analytics LIMIT 5;"
```

Expected: `gateway.analytics` exists and its row count matches Redis `XLEN analytics`.

## 3. Kafka (`api-gateway-kafka-1`)

List all topics on the internal broker listener (`kafka:9092`):

```powershell
docker exec api-gateway-kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list
```

Optional — consume messages from `rate-limit-violations` from the beginning:

```powershell
docker exec api-gateway-kafka-1 /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic rate-limit-violations --from-beginning
```

Expected: `__consumer_offsets` and `rate-limit-violations` are listed.

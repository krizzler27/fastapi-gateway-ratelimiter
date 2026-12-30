# Build Stage
FROM python:3.11-slim AS build

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_PROJECT_ENVIRONMENT=/opt/venv

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev --no-install-project

# Shared runtime - Lightweight Intermediate stage
FROM python:3.11-slim AS runtime

COPY --from=build /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY db /app/db

# Server run stage
FROM runtime AS server

COPY server /app/server

EXPOSE 8001

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8001"]

# API Gateway run stage
FROM runtime AS api_gateway

COPY api_gateway /app/api_gateway

EXPOSE 8000

CMD ["uvicorn", "api_gateway.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]

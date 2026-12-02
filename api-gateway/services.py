from fastapi import Request
from httpx import AsyncClient

APP_BASE_URL = "http://localhost:8001"

services = {
    "entry" : f"{APP_BASE_URL}"
}

def get_service_url(service_name: str) -> str:

    if service_name in services:
        return services[service_name]
    else:
        raise ValueError(f"Service {service_name} not registered")

def get_http(request: Request) -> AsyncClient:
    return request.app.state.http

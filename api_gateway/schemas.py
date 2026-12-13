from pydantic import BaseModel, ConfigDict
from typing import Dict, Any

class ServiceRequest(BaseModel):
    service_name: str
    endpoint: str
    params: Dict[str, Any] = {}
    method: str = "GET"

class GatewayResponse(BaseModel):
    status: str
    data: Any

class AnalyticsData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_ip:str
    path: str
    method: str
    status_code: int
    event: str
    latency_ms: float

from pydantic import BaseModel
from typing import Dict, Any

class ServiceRequest(BaseModel):
    service_name: str
    endpoint: str
    params: Dict[str, Any] = {}
    method: str = "GET"

class GatewayResponse(BaseModel):
    status: str
    data: Any
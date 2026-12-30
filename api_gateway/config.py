from pydantic_settings import BaseSettings
from functools import lru_cache
import socket

class Config(BaseSettings):
    REDIS_HOST : str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_STREAM_NAME: str = "analytics"
    DATABASE_URL: str = "postgresql+psycopg://kriz:password@localhost:5432/gateway_limiter"
    APP_BASE_URL: str = "http://localhost:8001"
    KAFKA_RL_VIOLATION_TOPIC: str = "rate-limit-violations"
    BOOTSTRAP_SERVERS:str = "localhost:9092"
    REDIS_CONSUMER_NAME: str = f"consume-requests-{socket.gethostname()}"

@lru_cache()
def get_config() -> Config:
    """Returns singleton cached instance of JobHQConfig."""
    return Config()


# Global singleton instance for direct, clean imports: from backend.core.config import config
config: Config = get_config()

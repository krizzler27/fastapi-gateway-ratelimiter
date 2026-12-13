from pydantic_settings import BaseSettings
from functools import lru_cache

class Config(BaseSettings):
    REDIS_HOST : str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_STREAM_NAME: str = f"analytics"
    DATABASE_URL: str = "./db.db"
    APP_BASE_URL: str = "http://localhost:8001"


@lru_cache()
def get_config() -> Config:
    """Returns singleton cached instance of JobHQConfig."""
    return Config()


# Global singleton instance for direct, clean imports: from backend.core.config import config
config: Config = get_config()

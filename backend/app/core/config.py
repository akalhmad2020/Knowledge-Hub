
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "KnowledgeHub"
    app_env: str = "development"
    debug: bool = True

    api_v1_prefix: str = "/api/v1"

    redis_url: str = "redis://localhost:6379/0"

    log_level: str = "INFO"

    database_url: str = (
        "postgresql+asyncpg://knowledgehub:knowledgehub_dev@localhost:5432/knowledgehub"
    )

    jwt_secret_key: str = "development-secret-key-change-this-in-production"

    jwt_algorithm: str = "HS256"

    jwt_access_token_expire_minutes: int = 30

    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


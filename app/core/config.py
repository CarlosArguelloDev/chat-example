from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "OkChat Backend"
    environment: Literal["local", "dev", "staging", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://okchat:okchat@localhost:5432/okchat"
    migration_database_url: str = "postgresql+psycopg://okchat:okchat@localhost:5432/okchat"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "amqp://okchat:okchat@localhost:5672//"
    celery_result_backend: str = "redis://localhost:6379/1"

    jwt_secret_key: SecretStr = Field(default=SecretStr("change-me"))
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    llm_provider: Literal["development", "openai_compatible"] = "development"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr | None = None
    llm_chat_model: str = "gpt-4.1-mini"
    llm_embedding_model: str = "text-embedding-3-small"
    llm_timeout_seconds: float = 45.0

    rate_limit_per_minute: int = 120
    rag_top_k: int = 6
    rag_similarity_threshold: float = 0.2
    max_context_messages: int = 24
    context_compression_threshold: int = 32
    embedding_dimensions: int = 1536

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()

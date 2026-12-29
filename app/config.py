from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "IntelligentAssist"
    app_env: Literal["development", "demo", "production"] = "development"
    database_url: str = "postgresql+psycopg://assistant:change-me@localhost:5432/intelligentassist"
    jwt_secret: str
    jwt_expire_minutes: int = 60
    rate_limit_per_minute: int = 60
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    auto_create_tables: bool = True
    demo_account_email: str = "demo@example.com"
    demo_api_failure: bool = False
    llm_base_url: str = ""
    llm_api_key: str | None = None
    llm_model: str = "llama3.2"
    llm_timeout_seconds: int = Field(default=20, ge=1, le=120)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        if len(value) < 32 or value == "replace-this-with-at-least-32-random-characters":
            raise ValueError("JWT_SECRET must be at least 32 characters and not the example placeholder")
        return value

    @field_validator("llm_base_url")
    @classmethod
    def validate_llm_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if value:
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username:
                raise ValueError("LLM_BASE_URL must be an HTTP(S) base URL without embedded credentials")
        return value

    @model_validator(mode="after")
    def validate_demo_failure_mode(self):
        if self.demo_api_failure and self.app_env != "demo":
            raise ValueError("DEMO_API_FAILURE can only be enabled when APP_ENV=demo")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

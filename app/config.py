from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "IntelligentAssist"
    database_url: str = "postgresql+psycopg://assistant:change-me@localhost:5432/intelligentassist"
    jwt_secret: str
    jwt_expire_minutes: int = 60
    rate_limit_per_minute: int = 60
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    auto_create_tables: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        if len(value) < 32 or value == "replace-this-with-at-least-32-random-characters":
            raise ValueError("JWT_SECRET must be at least 32 characters and not the example placeholder")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

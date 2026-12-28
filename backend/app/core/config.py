"""Environment-backed settings. Do not log credentials."""

from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    owner_token: SecretStr = SecretStr("")
    session_secret: SecretStr = SecretStr("")
    bootstrap_secret: SecretStr = SecretStr("")
    session_ttl_hours: int = 12
    remember_device_days: int = 30
    cookie_secure: bool | None = None
    app_name: str = "TiroKors"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    @field_validator("database_url")
    @classmethod
    def valid_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use the postgresql+psycopg dialect")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

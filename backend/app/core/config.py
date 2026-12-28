"""Environment-backed settings. Do not log credentials."""

from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import __version__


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
    app_version: str = __version__
    log_level: str = "INFO"

    @field_validator("cookie_secure", mode="before")
    @classmethod
    def empty_bool_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("session_ttl_hours", "remember_device_days", mode="before")
    @classmethod
    def empty_int_to_default(cls, value: object, info) -> object:
        if isinstance(value, str) and not value.strip():
            return 12 if info.field_name == "session_ttl_hours" else 30
        return value

    @field_validator("database_url")
    @classmethod
    def valid_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use the postgresql+psycopg dialect")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

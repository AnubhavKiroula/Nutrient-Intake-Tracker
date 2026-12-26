"""Application settings, loaded from environment variables (and `.env` in development)."""

from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

_SQLALCHEMY_SCHEME = "postgresql+psycopg://"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Environment = "development"
    log_level: LogLevel = "INFO"

    # Required: there is no safe default for where the data lives.
    database_url: str

    # Browser origins allowed to call the API, comma-separated in the environment.
    # NoDecode stops pydantic-settings from expecting a JSON array.
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        """Accept the URL forms hosting providers hand out and select the psycopg 3 driver."""
        for scheme in ("postgres://", "postgresql://"):
            if value.startswith(scheme):
                return _SQLALCHEMY_SCHEME + value.removeprefix(scheme)
        if value.startswith(_SQLALCHEMY_SCHEME):
            return value
        raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql://user:pass@host/db)")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard(cls, value: list[str]) -> list[str]:
        # The API will send credentials (cookies), and browsers refuse "*" with credentials.
        if "*" in value:
            raise ValueError("CORS_ORIGINS must list explicit origins; '*' is not allowed")
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

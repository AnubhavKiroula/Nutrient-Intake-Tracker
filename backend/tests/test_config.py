import pytest
from pydantic import ValidationError

from app.core.config import Settings

DB_URL = "postgresql+psycopg://user:pass@localhost:5432/db"


def make_settings(**overrides: object) -> Settings:
    """Build settings from explicit values only, ignoring the process environment and .env."""
    values: dict[str, object] = {"database_url": DB_URL, **overrides}
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_defaults_are_for_development() -> None:
    settings = make_settings()

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.cors_origins == []
    assert settings.is_production is False


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "given",
    [
        "postgres://user:pass@localhost:5432/db",
        "postgresql://user:pass@localhost:5432/db",
        "postgresql+psycopg://user:pass@localhost:5432/db",
    ],
)
def test_database_url_always_selects_the_psycopg_driver(given: str) -> None:
    assert make_settings(database_url=given).database_url == DB_URL


def test_non_postgres_database_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL URL"):
        make_settings(database_url="sqlite:///./app.db")


def test_cors_origins_are_read_comma_separated_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, https://app.example.com/ ,")

    settings = Settings(_env_file=None)

    assert settings.cors_origins == ["http://localhost:3000", "https://app.example.com"]


def test_wildcard_cors_origin_is_rejected() -> None:
    with pytest.raises(ValidationError, match="explicit origins"):
        make_settings(cors_origins="*")


def test_unknown_environment_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_settings(environment="staging")


def test_is_production() -> None:
    assert make_settings(environment="production").is_production is True

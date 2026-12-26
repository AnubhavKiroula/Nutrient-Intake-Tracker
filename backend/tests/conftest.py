import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.main import create_app

ALLOWED_ORIGIN = "http://localhost:3000"

# Defaults to the test database created by `docker compose up -d db`.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://nutritrack:nutritrack@127.0.0.1:5433/nutritrack_test",
)


@pytest.fixture
def settings() -> Settings:
    # Explicit values only: tests must not depend on the developer's .env file.
    return Settings(
        _env_file=None,
        environment="test",
        database_url=TEST_DATABASE_URL,
        cors_origins=[ALLOWED_ORIGIN],
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def database() -> None:
    """Fail fast, with the fix, when a test needs PostgreSQL and it is not running."""
    engine = create_engine(TEST_DATABASE_URL, connect_args={"connect_timeout": 3})
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        pytest.fail(
            "The test database is not reachable. Start it with `docker compose up -d db` "
            f"or set TEST_DATABASE_URL.\n{str(exc).splitlines()[0]}",
            pytrace=False,
        )
    finally:
        engine.dispose()

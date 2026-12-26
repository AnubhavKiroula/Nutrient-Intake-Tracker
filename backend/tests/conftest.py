from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ALLOWED_ORIGIN = "http://localhost:3000"


@pytest.fixture
def settings() -> Settings:
    # Explicit values only: tests must not depend on the developer's .env file.
    return Settings(
        _env_file=None,
        environment="test",
        database_url="postgresql+psycopg://nutritrack:nutritrack@localhost:5432/nutritrack_test",
        cors_origins=[ALLOWED_ORIGIN],
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client

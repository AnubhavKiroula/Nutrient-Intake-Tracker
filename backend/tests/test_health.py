import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

OK_BODY = {"success": True, "data": {"status": "ok"}, "error": None}


def test_liveness_reports_ok(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == OK_BODY


@pytest.mark.usefixtures("database")
def test_readiness_reports_ok_when_the_database_answers(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == OK_BODY


@pytest.fixture
def client_without_database(settings: Settings) -> TestClient:
    # Port 1 is never a PostgreSQL server, so the connection is refused.
    unreachable = "postgresql+psycopg://nutritrack:nutritrack@127.0.0.1:1/nutritrack"
    return TestClient(create_app(settings.model_copy(update={"database_url": unreachable})))


def test_readiness_is_503_when_the_database_is_unreachable(
    client_without_database: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = client_without_database.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {
            "code": "SERVICE_UNAVAILABLE",
            "message": "The database is not reachable",
            "details": {},
        },
    }
    [warning] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert warning.message.startswith("Readiness check failed:")
    assert warning.exc_info is None


def test_liveness_stays_ok_when_the_database_is_unreachable(
    client_without_database: TestClient,
) -> None:
    assert client_without_database.get("/health/live").status_code == 200

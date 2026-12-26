import logging
import re
from collections.abc import Iterator

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import request_id_var
from app.main import create_app
from tests.conftest import ALLOWED_ORIGIN

router = APIRouter()


def access_log(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Records written by the middleware (the test client logs its own requests too)."""
    return [r for r in caplog.records if r.name == "app.request" and r.levelno == logging.INFO]


@router.get("/sync-request-id")
def sync_request_id() -> dict[str, str | None]:
    return {"request_id": request_id_var.get()}


@router.get("/async-request-id")
async def async_request_id() -> dict[str, str | None]:
    return {"request_id": request_id_var.get()}


@router.get("/boom")
def boom() -> None:
    raise RuntimeError("database password is hunter2")


@router.get("/broken-stream")
def broken_stream() -> StreamingResponse:
    def chunks() -> Iterator[str]:
        yield "first chunk"
        raise RuntimeError("stream failed part-way")

    return StreamingResponse(chunks())


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    app = create_app(settings)
    app.include_router(router)
    return app


def test_a_request_id_is_generated(client: TestClient) -> None:
    response = client.get("/health/live")

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-request-id"])


def test_a_valid_supplied_request_id_is_kept(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "trace-123.abc_DEF"})

    assert response.headers["x-request-id"] == "trace-123.abc_DEF"


@pytest.mark.parametrize("supplied", ["has spaces", "semi;colon", "x" * 65])
def test_an_unsafe_supplied_request_id_is_replaced(client: TestClient, supplied: str) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": supplied})

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-request-id"])


@pytest.mark.parametrize("path", ["/sync-request-id", "/async-request-id"])
def test_the_request_id_is_visible_inside_route_handlers(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_the_request_id_does_not_leak_between_requests(client: TestClient) -> None:
    client.get("/health/live")

    assert request_id_var.get() is None


def test_unhandled_exception_returns_a_generic_500(client: TestClient) -> None:
    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
            "details": {"request_id": response.headers["x-request-id"]},
        },
    }
    assert "hunter2" not in response.text


def test_unhandled_exception_response_still_has_cors_headers(client: TestClient) -> None:
    response = client.get("/boom", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def test_unhandled_exception_is_logged_with_its_traceback(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    client.get("/boom")

    record = next(r for r in caplog.records if r.message == "Unhandled exception")
    assert record.levelno == logging.ERROR
    assert record.exc_info
    assert record.exc_info[0] is RuntimeError


def test_requests_are_logged_without_the_query_string(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.request")

    client.get("/sync-request-id?token=secret-value")

    [record] = access_log(caplog)
    assert record.message == "GET /sync-request-id -> 200"
    assert record.__dict__["path"] == "/sync-request-id"
    assert record.__dict__["status_code"] == 200
    assert record.__dict__["duration_ms"] >= 0
    assert "secret-value" not in str(record.__dict__)


def test_failed_requests_are_logged_with_their_status(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.request")

    client.get("/boom")
    client.get("/no-such-route")

    assert [r.message for r in access_log(caplog)] == [
        "GET /boom -> 500",
        "GET /no-such-route -> 404",
    ]


def test_health_probes_are_not_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="app.request")

    client.get("/health/live")

    assert access_log(caplog) == []


def test_a_failure_after_the_response_started_is_logged_and_re_raised(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    # The status line is already sent, so a 500 envelope can no longer replace it.
    with pytest.raises(RuntimeError, match="stream failed part-way"):
        client.get("/broken-stream")

    assert any(r.message == "Unhandled exception" for r in caplog.records)

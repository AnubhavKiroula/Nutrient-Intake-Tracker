import pytest
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app


class OutOfStockError(AppError):
    status_code = 409
    code = "OUT_OF_STOCK"


class NewItem(BaseModel):
    name: str
    password: str = Field(min_length=8)


router = APIRouter()


@router.get("/out-of-stock")
def out_of_stock() -> None:
    raise OutOfStockError("No oats left", details={"food_id": "food-005"})


@router.get("/plain-app-error")
def plain_app_error() -> None:
    raise AppError("That did not work")


@router.get("/rate-limited")
def rate_limited() -> None:
    raise HTTPException(status_code=429, detail="Slow down", headers={"Retry-After": "30"})


@router.post("/items/{item_id}")
def create_item(item_id: int, item: NewItem) -> None:
    return None


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    app = create_app(settings)
    app.include_router(router)
    return app


def test_app_error_subclass_sets_status_code_and_details(client: TestClient) -> None:
    response = client.get("/out-of-stock")

    assert response.status_code == 409
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {
            "code": "OUT_OF_STOCK",
            "message": "No oats left",
            "details": {"food_id": "food-005"},
        },
    }


def test_plain_app_error_is_a_400(client: TestClient) -> None:
    response = client.get("/plain-app-error")

    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "BAD_REQUEST",
        "message": "That did not work",
        "details": {},
    }


def test_unknown_route_returns_the_error_envelope(client: TestClient) -> None:
    response = client.get("/no-such-route")

    assert response.status_code == 404
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {"code": "NOT_FOUND", "message": "Not Found", "details": {}},
    }


def test_wrong_method_returns_the_error_envelope(client: TestClient) -> None:
    response = client.delete("/health/live")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_http_exception_keeps_its_message_and_headers(client: TestClient) -> None:
    response = client.get("/rate-limited")

    assert response.status_code == 429
    assert response.headers["retry-after"] == "30"
    assert response.json()["error"] == {
        "code": "TOO_MANY_REQUESTS",
        "message": "Slow down",
        "details": {},
    }


def test_validation_error_lists_each_invalid_field(client: TestClient) -> None:
    response = client.post("/items/abc", json={"password": "short"})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert {(field["in"], field["field"]) for field in error["details"]["fields"]} == {
        ("path", "item_id"),
        ("body", "name"),
        ("body", "password"),
    }
    assert all(field["message"] for field in error["details"]["fields"])


def test_validation_error_does_not_echo_submitted_values(client: TestClient) -> None:
    response = client.post("/items/1", json={"name": "Oats", "password": "hunter2"})

    assert response.status_code == 422
    assert "hunter2" not in response.text

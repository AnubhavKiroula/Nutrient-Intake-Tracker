from app.schemas.envelope import PaginationMeta, fail, ok


def test_success_envelope_has_null_error_and_no_meta() -> None:
    assert ok({"id": 1}).model_dump(mode="json") == {
        "success": True,
        "data": {"id": 1},
        "error": None,
    }


def test_paginated_envelope_includes_meta() -> None:
    meta = PaginationMeta(page=2, per_page=20, total=45, total_pages=3)

    assert ok([1, 2], meta=meta).model_dump(mode="json") == {
        "success": True,
        "data": [1, 2],
        "error": None,
        "meta": {"page": 2, "per_page": 20, "total": 45, "total_pages": 3},
    }


def test_error_envelope_has_null_data_and_empty_details_by_default() -> None:
    assert fail("NOT_FOUND", "Food not found").model_dump(mode="json") == {
        "success": False,
        "data": None,
        "error": {"code": "NOT_FOUND", "message": "Food not found", "details": {}},
    }


def test_error_envelope_carries_details() -> None:
    body = fail("VALIDATION_ERROR", "Invalid input", {"fields": [{"field": "email"}]})

    assert body.model_dump(mode="json")["error"]["details"] == {"fields": [{"field": "email"}]}

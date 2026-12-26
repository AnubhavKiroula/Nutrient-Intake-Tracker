"""The response envelope shared by every endpoint.

The frontend's `ApiResponse<T>` type (frontend/types/index.ts) is the other half of
this contract, so the two must change together.
"""

from typing import Any

from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, model_serializer


class PaginationMeta(BaseModel):
    page: int
    per_page: int
    total: int
    total_pages: int


class ErrorBody(BaseModel):
    code: str  # stable and machine-readable, e.g. "NOT_FOUND"
    message: str  # safe to show to the user
    details: dict[str, Any] = Field(default_factory=dict)


class ApiResponse[T](BaseModel):
    success: bool
    data: T | None
    error: ErrorBody | None
    meta: PaginationMeta | None = None

    @model_serializer(mode="wrap")
    def _omit_meta_unless_paginated(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # `data` and `error` are always present (null when unused); `meta` exists only
        # on paginated responses, matching the optional `meta?` on the frontend type.
        payload: dict[str, Any] = handler(self)
        if payload.get("meta") is None:
            payload.pop("meta", None)
        return payload


def ok[T](data: T, meta: PaginationMeta | None = None) -> ApiResponse[T]:
    return ApiResponse(success=True, data=data, error=None, meta=meta)


def fail(code: str, message: str, details: dict[str, Any] | None = None) -> ApiResponse[None]:
    error = ErrorBody(code=code, message=message, details=details or {})
    return ApiResponse(success=False, data=None, error=error)

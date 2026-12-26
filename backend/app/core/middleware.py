"""Per-request context: request ID, access log, and a last-resort error response."""

import logging
import re
import time
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response
from app.core.logging import request_id_var

REQUEST_ID_HEADER = "X-Request-ID"

# A caller-supplied ID is written to logs and echoed in a header, so accept only a
# short, plain token and replace anything else.
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_UNLOGGED_PATH_PREFIX = "/health"  # probes run every few seconds

logger = logging.getLogger("app.request")


class RequestContextMiddleware:
    """Pure ASGI middleware (not BaseHTTPMiddleware, which breaks context variables).

    It sits inside CORSMiddleware, so the 500 response it produces for an unhandled
    exception still carries CORS headers and the browser can read it.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        supplied = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = supplied if _VALID_REQUEST_ID.fullmatch(supplied) else uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception("Unhandled exception")
            if response_started:
                raise  # part of a response is already sent; it cannot be replaced
            response = error_response(
                500,
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                # Lets a user quote something that support can find in the logs.
                {"request_id": request_id},
            )
            await response(scope, receive, send_with_request_id)
        finally:
            path: str = scope["path"]
            if not path.startswith(_UNLOGGED_PATH_PREFIX):
                # The query string is left out on purpose: it can carry tokens.
                logger.info(
                    "%s %s -> %d",
                    scope["method"],
                    path,
                    status_code,
                    extra={
                        "method": scope["method"],
                        "path": path,
                        "status_code": status_code,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    },
                )
            request_id_var.reset(token)

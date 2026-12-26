"""Health probes for container orchestrators and load balancers."""

import logging
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ServiceUnavailableError
from app.db.session import DbSession
from app.schemas.envelope import ApiResponse, ok

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/live")
def live() -> ApiResponse[HealthStatus]:
    """Liveness: the process is running and can serve requests.

    Deliberately checks no dependencies. If this probe fails the container is
    restarted, and restarting the API does not fix an unreachable database.
    """
    return ok(HealthStatus())


@router.get("/ready")
def ready(db: DbSession) -> ApiResponse[HealthStatus]:
    """Readiness: the API can reach the database, so it can do useful work.

    Responds 503 while it cannot, which tells a load balancer to stop routing
    traffic here without restarting the container.
    """
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # One line, not a traceback: probes repeat every few seconds.
        logger.warning("Readiness check failed: %s", str(exc).splitlines()[0])
        raise ServiceUnavailableError("The database is not reachable") from exc
    return ok(HealthStatus())

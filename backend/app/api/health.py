"""Health probes for container orchestrators and load balancers."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.schemas.envelope import ApiResponse, ok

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

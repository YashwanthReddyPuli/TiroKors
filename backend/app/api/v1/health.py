"""Process liveness and storage readiness checks, with no secret disclosure."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import ping_database

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "tirokors-api"}


@router.get("/ready", responses={503: {"description": "Database unavailable"}})
def ready() -> JSONResponse:
    try:
        ping_database()
    except (SQLAlchemyError, ValidationError, ValueError):
        return JSONResponse({"status": "not_ready", "database": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ready", "database": "reachable"})

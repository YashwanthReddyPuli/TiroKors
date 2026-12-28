"""TiroKors discovery API."""

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1.applications import router as applications_router
from app.api.v1.core import router as core_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.health import router as health_router
from app.api.v1.materials import router as materials_router
from app.api.v1.resumes import router as resume_router
from app.communications.live import router as inbox_router
from app.core.owner import require_owner
from app.core.owner import router as owner_router

app = FastAPI(
    title="TiroKors",
    version=__version__,
    description="Local CS and quant internship discovery, resume matching and application tracking for India.",
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default 422 detail includes raw input, which may be a credential.
    if request.url.path.startswith("/api/v1/auth/"):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid authentication request"},
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, exc)


app.include_router(health_router)
app.include_router(health_router, prefix="/api/v1")


@app.get("/api/v1/status", tags=["health"])
def status() -> dict[str, str]:
    return {"service": "tirokors-api", "version": app.version, "stage": "release-candidate"}


app.include_router(owner_router, prefix="/api/v1")
app.include_router(core_router, prefix="/api/v1")

app.include_router(discovery_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(resume_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(applications_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(materials_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(inbox_router, prefix="/api/v1", dependencies=[Depends(require_owner)])

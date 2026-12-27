"""TiroKors discovery API."""

from fastapi import Depends, FastAPI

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
    version="0.1.0",
    description="Development foundation for a self-hosted AI and data internship tracker.",
)

app.include_router(health_router)
app.include_router(health_router, prefix="/api/v1")


@app.get("/api/v1/status", tags=["health"])
def status() -> dict[str, str]:
    return {"service": "tirokors-api", "version": app.version, "stage": "discovery"}


app.include_router(owner_router, prefix="/api/v1")
app.include_router(core_router, prefix="/api/v1")

app.include_router(discovery_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(resume_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(applications_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(materials_router, prefix="/api/v1", dependencies=[Depends(require_owner)])
app.include_router(inbox_router, prefix="/api/v1", dependencies=[Depends(require_owner)])

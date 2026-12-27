"""TiroKors foundation API. No opportunity or personal data routes yet."""

from fastapi import FastAPI

from app.api.v1.discovery import router as discovery_router
from app.api.v1.health import router as health_router

app = FastAPI(
    title="TiroKors",
    version="0.1.0",
    description="Development foundation for a self-hosted AI and data internship tracker.",
)

app.include_router(health_router)
app.include_router(health_router, prefix="/api/v1")
app.include_router(discovery_router, prefix="/api/v1")


@app.get("/api/v1/status", tags=["health"])
def status() -> dict[str, str]:
    return {"service": "tirokors-api", "version": app.version, "stage": "foundation"}

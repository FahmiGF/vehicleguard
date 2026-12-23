"""VehicleGuard AI — FastAPI application entrypoint."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import Base, engine
from .routers import alerts, audit, auth, cameras, dashboard, detections, vehicles
from .vision.pipeline import engine_info

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "Sistem pendukung verifikasi kendaraan hilang berbasis Computer Vision. "
        "Hasil OCR dan skor kemiripan bukan bukti otomatis; verifikasi petugas wajib."
    ),
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.auto_create_schema:
    Base.metadata.create_all(bind=engine)

for router in (
    auth.router,
    vehicles.router,
    cameras.router,
    detections.router,
    alerts.router,
    dashboard.router,
    audit.router,
):
    app.include_router(router)


@app.get("/api/health", tags=["system"])
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.version,
        "demo_mode": settings.demo_mode,
        "engine": engine_info(),
    }


@app.get("/api/config/public", tags=["system"])
def public_config():
    """Non-sensitive configuration for the dashboard shell."""
    return {
        "app_name": settings.app_name,
        "version": settings.version,
        "demo_mode": settings.demo_mode,
        "max_upload_mb": settings.max_upload_mb,
        "notice": (
            "Data pada demonstrasi ini adalah data sintetis. Jangan memasukkan data "
            "pribadi nyata tanpa dasar hukum dan izin yang sah."
        ),
    }


# ---------------------------------------------------------- optional SPA serving
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _FRONTEND_DIST.exists():
    assets = _FRONTEND_DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):  # pragma: no cover - depends on build output
        if full_path.startswith("api/"):
            return FileResponse(_FRONTEND_DIST / "index.html", status_code=404)
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if _FRONTEND_DIST.resolve() in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")

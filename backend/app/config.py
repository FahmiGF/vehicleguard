"""VehicleGuard AI — configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("VG_DATA_DIR", BASE_DIR / "data"))
EVIDENCE_DIR = DATA_DIR / "evidence"
EXPORT_DIR = DATA_DIR / "exports"


def _bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "VehicleGuard AI"
    version: str = "1.0.0"
    database_url: str = os.environ.get(
        "DATABASE_URL", f"sqlite:///{(DATA_DIR / 'vehicleguard.db').as_posix()}"
    )
    jwt_secret: str = os.environ.get("VG_JWT_SECRET", "dev-only-change-me-vehicleguard")
    jwt_ttl_minutes: int = int(os.environ.get("VG_JWT_TTL_MINUTES", "480"))
    plate_encryption_secret: str = os.environ.get(
        "VG_PLATE_SECRET", os.environ.get("VG_JWT_SECRET", "dev-only-change-me-vehicleguard")
    )
    evidence_dir: Path = EVIDENCE_DIR
    export_dir: Path = EXPORT_DIR
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.environ.get(
            "VG_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"
        ).split(",")
        if origin.strip()
    )
    demo_mode: bool = _bool("VG_DEMO_MODE", True)
    auto_create_schema: bool = _bool("VG_AUTO_CREATE_SCHEMA", True)
    max_upload_mb: int = int(os.environ.get("VG_MAX_UPLOAD_MB", "8"))
    login_rate_limit: int = int(os.environ.get("VG_LOGIN_RATE_LIMIT", "8"))
    login_rate_window_seconds: int = int(os.environ.get("VG_LOGIN_RATE_WINDOW", "300"))


settings = Settings()

for directory in (DATA_DIR, settings.evidence_dir, settings.export_dir):
    directory.mkdir(parents=True, exist_ok=True)

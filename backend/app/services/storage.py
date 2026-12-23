"""Evidence storage with validation and path-traversal protection."""
from __future__ import annotations

import uuid
from pathlib import Path

import cv2
import numpy as np

from ..config import settings

_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}


class UploadError(ValueError):
    pass


def read_upload(file, max_mb: int | None = None) -> bytes:
    max_bytes = (max_mb or settings.max_upload_mb) * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise UploadError(f"Ukuran file maksimal {max_mb or settings.max_upload_mb}MB")
    if not data:
        raise UploadError("File kosong")
    if getattr(file, "content_type", "") not in _ALLOWED_MIME:
        raise UploadError("Format harus JPEG, PNG, atau WebP")
    if cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) is None:
        raise UploadError("File bukan gambar yang valid")
    return data


def save_bytes(data: bytes, prefix: str, extension: str = ".jpg") -> str:
    settings.evidence_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{uuid.uuid4().hex}{extension}"
    (settings.evidence_dir / filename).write_bytes(data)
    return filename


def resolve_media(filename: str | None) -> Path:
    if not filename:
        raise FileNotFoundError("Media tidak tersedia")
    safe_name = Path(filename).name
    path = (settings.evidence_dir / safe_name).resolve()
    if settings.evidence_dir.resolve() not in path.parents or not path.is_file():
        raise FileNotFoundError("Media tidak ditemukan")
    return path

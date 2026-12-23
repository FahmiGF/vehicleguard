"""Authorised camera registry routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models import AuthorizedCamera, User
from ..schemas import CameraCreate, CameraUpdate
from ..services.audit import write_audit
from ..services.serializers import camera_to_dict

router = APIRouter(prefix="/api/cameras", tags=["cameras"])


def _can_view_location(user: User) -> bool:
    return user.role in {"admin", "officer"}


@router.get("")
def list_cameras(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cameras = db.query(AuthorizedCamera).order_by(AuthorizedCamera.camera_code).all()
    return [camera_to_dict(camera, reveal_location=_can_view_location(user)) for camera in cameras]


@router.post("", status_code=201)
def create_camera(
    payload: CameraCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    duplicate = (
        db.query(AuthorizedCamera)
        .filter(AuthorizedCamera.camera_code == payload.camera_code.upper())
        .first()
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Kode kamera sudah terdaftar")

    camera = AuthorizedCamera(
        camera_code=payload.camera_code.upper(),
        camera_name=payload.camera_name,
        location_label=payload.location_label,
        owner_id=user.id,
        permission_status=payload.permission_status,
        active_status=payload.active_status,
        lat=payload.lat,
        lon=payload.lon,
        retention_days=payload.retention_days,
    )
    db.add(camera)
    write_audit(
        db,
        user,
        "camera.create",
        "camera",
        camera.id,
        f"{camera.camera_code} ditambahkan",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(camera)
    return camera_to_dict(camera)


@router.patch("/{camera_id}")
def update_camera(
    camera_id: str,
    payload: CameraUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = db.get(AuthorizedCamera, camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Kamera tidak ditemukan")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(camera, field, value)
    write_audit(
        db,
        user,
        "camera.update",
        "camera",
        camera.id,
        f"Field diubah: {', '.join(changes) or '-'}",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(camera)
    return camera_to_dict(camera)

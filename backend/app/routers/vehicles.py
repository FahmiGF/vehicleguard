"""Lost vehicle report routes."""
from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_staff
from ..models import LostVehicle, User
from ..schemas import VehicleCreate, VehicleUpdate
from ..security import encrypt_plate, format_plate, plate_hash, raw_plate
from ..services.audit import write_audit
from ..services.serializers import vehicle_to_dict
from ..services.storage import UploadError, read_upload, resolve_media, save_bytes

router = APIRouter(prefix="/api/vehicles", tags=["vehicles"])


@router.get("")
def list_vehicles(
    q: str = Query(default="", max_length=80),
    status_filter: str = Query(default="", alias="status", max_length=24),
    verification: str = Query(default="", max_length=24),
    vehicle_type: str = Query(default="", max_length=24),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(LostVehicle)
    if q.strip():
        needle = f"%{q.strip()}%"
        filters = [
            LostVehicle.report_id.ilike(needle),
            LostVehicle.brand.ilike(needle),
            LostVehicle.model.ilike(needle),
            LostVehicle.color.ilike(needle),
            LostVehicle.missing_area.ilike(needle),
        ]
        if len(raw_plate(q)) >= 3:
            filters.append(LostVehicle.plate_hash == plate_hash(q))
        query = query.filter(or_(*filters))
    if status_filter:
        query = query.filter(LostVehicle.report_status == status_filter.upper())
    if verification:
        query = query.filter(LostVehicle.verification_status == verification.upper())
    if vehicle_type:
        query = query.filter(LostVehicle.vehicle_type == vehicle_type)

    total = query.count()
    items = (
        query.order_by(LostVehicle.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    reveal = user.role in {"admin", "officer"}
    return {
        "items": [vehicle_to_dict(vehicle, reveal=reveal) for vehicle in items],
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, math.ceil(total / size)),
    }


@router.post("", status_code=201)
def create_vehicle(
    payload: VehicleCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    canonical = raw_plate(payload.plate_number)
    if len(canonical) < 3:
        raise HTTPException(status_code=400, detail="Nomor polisi tidak valid")

    existing_hash = plate_hash(canonical)
    duplicate = (
        db.query(LostVehicle)
        .filter(LostVehicle.plate_hash == existing_hash)
        .filter(LostVehicle.report_status == "MISSING")
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"Kendaraan dengan nomor polisi ini sudah memiliki laporan aktif ({duplicate.report_id})",
        )

    year = datetime.now(timezone.utc).year
    count = db.query(func.count(LostVehicle.id)).scalar() or 0
    report_id = f"RPT-{year}-{count + 1:04d}"
    while db.query(LostVehicle.id).filter(LostVehicle.report_id == report_id).first():
        count += 1
        report_id = f"RPT-{year}-{count + 1:04d}"

    vehicle = LostVehicle(
        report_id=report_id,
        plate_number_encrypted=encrypt_plate(format_plate(canonical)),
        plate_hash=existing_hash,
        vehicle_type=payload.vehicle_type,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        color=payload.color.strip(),
        year=payload.year,
        missing_date=payload.missing_date or datetime.now(timezone.utc),
        missing_area=payload.missing_area.strip(),
        report_status=payload.report_status,
        verification_status=payload.verification_status,
        created_by=user.id,
    )
    db.add(vehicle)
    write_audit(
        db,
        user,
        "vehicle.create",
        "lost_vehicle",
        vehicle.id,
        f"{report_id} dibuat",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle_to_dict(vehicle, reveal=True)


@router.get("/{vehicle_id}")
def get_vehicle(
    vehicle_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    vehicle = db.get(LostVehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Laporan kendaraan tidak ditemukan")
    return vehicle_to_dict(vehicle, reveal=user.role in {"admin", "officer"})


@router.patch("/{vehicle_id}")
def update_vehicle(
    vehicle_id: str,
    payload: VehicleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    vehicle = db.get(LostVehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Laporan kendaraan tidak ditemukan")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(vehicle, field, value)
    vehicle.updated_at = datetime.now(timezone.utc)
    write_audit(
        db,
        user,
        "vehicle.update",
        "lost_vehicle",
        vehicle.id,
        f"Field diubah: {', '.join(changes) or '-'}",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(vehicle)
    return vehicle_to_dict(vehicle, reveal=True)


@router.post("/{vehicle_id}/reveal")
def reveal_plate(
    vehicle_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    vehicle = db.get(LostVehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Laporan kendaraan tidak ditemukan")
    write_audit(
        db,
        user,
        "vehicle.plate_reveal",
        "lost_vehicle",
        vehicle.id,
        "Petugas membuka nomor polisi penuh",
        request.client.host if request.client else None,
    )
    db.commit()
    return vehicle_to_dict(vehicle, reveal=True)


@router.post("/{vehicle_id}/image", status_code=201)
def upload_vehicle_image(
    vehicle_id: str,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    vehicle = db.get(LostVehicle, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Laporan kendaraan tidak ditemukan")
    try:
        data = read_upload(file)
    except UploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    vehicle.image_path = save_bytes(data, f"vehicle_{vehicle.id}", ".jpg")
    vehicle.updated_at = datetime.now(timezone.utc)
    write_audit(db, user, "vehicle.image_upload", "lost_vehicle", vehicle.id, "Foto kendaraan diunggah")
    db.commit()
    return {"success": True, "image_url": f"/api/vehicles/{vehicle.id}/image"}


@router.get("/{vehicle_id}/image")
def get_vehicle_image(
    vehicle_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    vehicle = db.get(LostVehicle, vehicle_id)
    if not vehicle or not vehicle.image_path:
        raise HTTPException(status_code=404, detail="Foto kendaraan tidak tersedia")
    try:
        path = resolve_media(vehicle.image_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, media_type="image/jpeg")

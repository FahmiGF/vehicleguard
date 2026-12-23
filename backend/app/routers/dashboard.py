"""Dashboard aggregates for the VehicleGuard Command Center."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_staff
from ..models import Alert, AuditLog, AuthorizedCamera, DetectionEvent, LostVehicle, User
from ..services.serializers import alert_to_dict, detection_to_dict, iso
from ..vision.pipeline import engine_info

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _count(db: Session, model, *filters) -> int:
    query = db.query(func.count(model.id))
    if filters:
        query = query.filter(*filters)
    return int(query.scalar() or 0)


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    total_reports = _count(db, LostVehicle)
    verified_reports = _count(db, LostVehicle, LostVehicle.verification_status == "VERIFIED")
    found_reports = _count(db, LostVehicle, LostVehicle.report_status == "FOUND")
    pending_review = _count(db, Alert, Alert.alert_status == "POTENTIAL_MATCH")
    under_review = _count(db, Alert, Alert.alert_status == "UNDER_REVIEW")
    escalated = _count(db, Alert, Alert.alert_status == "ESCALATED")
    confirmed = _count(db, Alert, Alert.alert_status == "CONFIRMED")
    resolved = _count(db, Alert, Alert.alert_status.in_(("CONFIRMED", "REJECTED")))
    active_cameras = _count(
        db,
        AuthorizedCamera,
        AuthorizedCamera.active_status.is_(True),
        AuthorizedCamera.permission_status == "APPROVED",
    )
    detections_24h = _count(
        db,
        DetectionEvent,
        DetectionEvent.created_at >= datetime.now(timezone.utc) - timedelta(hours=24),
    )
    return {
        "total_reports": total_reports,
        "verified_reports": verified_reports,
        "found_reports": found_reports,
        "pending_review": pending_review,
        "under_review": under_review,
        "escalated": escalated,
        "confirmed": confirmed,
        "resolved": resolved,
        "active_cameras": active_cameras,
        "detections_24h": detections_24h,
        "engine": engine_info(),
        "generated_at": iso(datetime.now(timezone.utc)),
    }


@router.get("/series")
def series(
    days: int = Query(default=14, ge=3, le=90),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Daily counts for reports, detections, and alerts."""
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    buckets = {
        (start + timedelta(days=offset)).date().isoformat(): {
            "date": (start + timedelta(days=offset)).date().isoformat(),
            "reports": 0,
            "detections": 0,
            "alerts": 0,
        }
        for offset in range(days)
    }

    for entity, key in (
        (LostVehicle, "reports"),
        (DetectionEvent, "detections"),
        (Alert, "alerts"),
    ):
        rows = (
            db.query(entity.created_at)
            .filter(entity.created_at >= start)
            .all()
        )
        for (created_at,) in rows:
            if created_at is None:
                continue
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            bucket = buckets.get(created_at.date().isoformat())
            if bucket:
                bucket[key] += 1

    return {"days": days, "series": list(buckets.values())}


@router.get("/recent-alerts")
def recent_alerts(
    limit: int = Query(default=6, ge=1, le=20),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    alerts = db.query(Alert).order_by(Alert.created_at.desc()).limit(limit).all()
    return [alert_to_dict(alert, reveal_plate=True) for alert in alerts]


@router.get("/recent-activity")
def recent_activity(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    entries = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    users = {user.id: user for user in db.query(User).all()}
    return [
        {
            "id": entry.id,
            "action": entry.action,
            "entity": entry.entity,
            "entity_id": entry.entity_id,
            "detail": entry.detail,
            "actor": (
                {"id": users[entry.user_id].id, "name": users[entry.user_id].name, "role": users[entry.user_id].role}
                if entry.user_id in users
                else None
            ),
            "created_at": iso(entry.created_at),
        }
        for entry in entries
    ]


@router.get("/recent-detections")
def recent_detections(
    limit: int = Query(default=6, ge=1, le=20),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    events = db.query(DetectionEvent).order_by(DetectionEvent.created_at.desc()).limit(limit).all()
    return [detection_to_dict(event, reveal_plate=True) for event in events]


@router.get("/map")
def camera_map(db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """Only authorised staff can see camera coordinates and labels."""
    cameras = (
        db.query(AuthorizedCamera)
        .filter(
            or_(
                AuthorizedCamera.lat.isnot(None),
                AuthorizedCamera.lon.isnot(None),
            )
        )
        .all()
    )
    return [
        {
            "id": camera.id,
            "camera_code": camera.camera_code,
            "camera_name": camera.camera_name,
            "location_label": camera.location_label,
            "lat": camera.lat,
            "lon": camera.lon,
            "permission_status": camera.permission_status,
            "active_status": camera.active_status,
            "retention_days": camera.retention_days,
        }
        for camera in cameras
    ]

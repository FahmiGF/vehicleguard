"""Alert management and human verification workflow.

A machine match NEVER confirms a stolen vehicle. Every alert starts as
``POTENTIAL_MATCH`` and only an authorised officer can move it forward. All
state changes are written to the audit log.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_staff
from ..models import Alert, User
from ..schemas import AlertReviewRequest
from ..services.audit import write_audit
from ..services.serializers import alert_to_dict

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

# Allowed transitions. ``verify`` is the only path to CONFIRMED.
_TRANSITIONS = {
    "start_review": {
        "from": {"POTENTIAL_MATCH", "ESCALATED"},
        "to": "UNDER_REVIEW",
        "label": "Pemeriksaan dimulai",
    },
    "verify": {
        "from": {"UNDER_REVIEW"},
        "to": "CONFIRMED",
        "label": "Kecocokan diverifikasi petugas",
    },
    "reject": {
        "from": {"POTENTIAL_MATCH", "UNDER_REVIEW", "ESCALATED"},
        "to": "REJECTED",
        "label": "Kecocokan ditolak",
    },
    "escalate": {
        "from": {"POTENTIAL_MATCH", "UNDER_REVIEW"},
        "to": "ESCALATED",
        "label": "Dieskalasi ke petugas berwenang",
    },
}

_STATUS_LABELS = {
    "POTENTIAL_MATCH": "Indikasi kecocokan",
    "UNDER_REVIEW": "Sedang diperiksa",
    "CONFIRMED": "Terverifikasi",
    "REJECTED": "Ditolak",
    "ESCALATED": "Dieskalasi",
}


@router.get("")
def list_alerts(
    status_filter: str = Query(default="", alias="status", max_length=24),
    vehicle_id: str = Query(default="", max_length=36),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    query = db.query(Alert)
    if status_filter:
        query = query.filter(Alert.alert_status == status_filter.upper())
    if vehicle_id:
        query = query.filter(Alert.vehicle_id == vehicle_id)

    total = query.count()
    items = (
        query.order_by(Alert.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return {
        "items": [alert_to_dict(alert, reveal_plate=True) for alert in items],
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, math.ceil(total / size)),
        "status_labels": _STATUS_LABELS,
    }


@router.get("/{alert_id}")
def get_alert(
    alert_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert tidak ditemukan")
    write_audit(
        db,
        user,
        "alert.view",
        "alert",
        alert.id,
        "Detail alert dibuka",
        request.client.host if request.client else None,
    )
    db.commit()
    return alert_to_dict(alert, reveal_plate=True)


@router.post("/{alert_id}/review")
def review_alert(
    alert_id: str,
    payload: AlertReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert tidak ditemukan")

    rule = _TRANSITIONS[payload.action]
    if alert.alert_status not in rule["from"]:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Status {alert.alert_status} tidak dapat diubah menjadi "
                f"{rule['to']} melalui aksi {payload.action}"
            ),
        )
    # Escalation/verification are reserved for officers and admins (both are
    # ``require_staff`` today, but the check keeps the intent explicit).
    if payload.action == "verify" and user.role not in {"admin", "officer"}:
        raise HTTPException(status_code=403, detail="Hanya petugas berwenang yang dapat memverifikasi")

    previous = alert.alert_status
    alert.alert_status = rule["to"]
    alert.reviewed_by = user.id
    alert.reviewed_at = datetime.now(timezone.utc)
    alert.updated_at = datetime.now(timezone.utc)
    if payload.notes.strip():
        alert.notes = payload.notes.strip()

    write_audit(
        db,
        user,
        f"alert.{payload.action}",
        "alert",
        alert.id,
        f"{rule['label']} ({previous} -> {alert.alert_status})",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(alert)
    return alert_to_dict(alert, reveal_plate=True)


@router.get("/{alert_id}/history")
def alert_history(
    alert_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    from ..models import AuditLog

    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert tidak ditemukan")
    entries = (
        db.query(AuditLog)
        .filter(AuditLog.entity == "alert", AuditLog.entity_id == alert_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    from ..services.serializers import iso

    return [
        {
            "id": entry.id,
            "action": entry.action,
            "detail": entry.detail,
            "user_id": entry.user_id,
            "created_at": iso(entry.created_at),
        }
        for entry in entries
    ]

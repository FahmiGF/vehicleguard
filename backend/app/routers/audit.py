"""Audit log inspection and CSV export (admin only)."""
from __future__ import annotations

import csv
import io
import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import AuditLog, User
from ..services.audit import write_audit
from ..services.serializers import iso

router = APIRouter(prefix="/api/audit", tags=["audit"])


def _serialize(entry: AuditLog, users: dict[str, User]) -> dict:
    actor = users.get(entry.user_id) if entry.user_id else None
    return {
        "id": entry.id,
        "action": entry.action,
        "entity": entry.entity,
        "entity_id": entry.entity_id,
        "detail": entry.detail,
        "ip_address": entry.ip_address,
        "actor": {"id": actor.id, "name": actor.name, "role": actor.role} if actor else None,
        "created_at": iso(entry.created_at),
    }


@router.get("")
def list_audit(
    q: str = Query(default="", max_length=80),
    action: str = Query(default="", max_length=64),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.startswith(action))
    if q.strip():
        needle = f"%{q.strip()}%"
        query = query.filter(
            AuditLog.detail.ilike(needle) | AuditLog.entity.ilike(needle) | AuditLog.action.ilike(needle)
        )
    total = query.count()
    entries = (
        query.order_by(AuditLog.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    users = {item.id: item for item in db.query(User).all()}
    return {
        "items": [_serialize(entry, users) for entry in entries],
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, math.ceil(total / size)),
    }


@router.get("/export.csv")
def export_audit_csv(
    action: str = Query(default="", max_length=64),
    limit: int = Query(default=5000, ge=1, le=20000),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.startswith(action))
    entries = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    users = {item.id: item for item in db.query(User).all()}

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["timestamp", "action", "entity", "entity_id", "actor", "role", "ip_address", "detail"])
    for entry in entries:
        actor = users.get(entry.user_id) if entry.user_id else None
        writer.writerow(
            [
                iso(entry.created_at),
                entry.action,
                entry.entity,
                entry.entity_id or "",
                actor.name if actor else "",
                actor.role if actor else "",
                entry.ip_address or "",
                (entry.detail or "").replace("\n", " "),
            ]
        )

    write_audit(db, user, "audit.export", "audit_log", detail=f"Export CSV ({len(entries)} baris)")
    db.commit()

    filename = f"vehicleguard-audit-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.csv"
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

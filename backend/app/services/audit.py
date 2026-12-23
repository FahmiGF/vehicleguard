"""Audit logging helpers."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AuditLog, User


def write_audit(
    db: Session,
    user: User | None,
    action: str,
    entity: str = "",
    entity_id: str | None = None,
    detail: str = "",
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        action=action,
        entity=entity,
        entity_id=entity_id,
        detail=detail,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry

"""Database models. All plate identities are stored encrypted + hashed for matching."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(190), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LostVehicle(Base):
    __tablename__ = "lost_vehicles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    plate_number_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    plate_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), nullable=False)
    brand: Mapped[str] = mapped_column(String(64), default="")
    model: Mapped[str] = mapped_column(String(64), default="")
    color: Mapped[str] = mapped_column(String(48), default="")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    missing_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    missing_area: Mapped[str] = mapped_column(String(160), default="")
    image_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    report_status: Mapped[str] = mapped_column(String(24), default="MISSING", index=True)
    verification_status: Mapped[str] = mapped_column(String(24), default="PENDING")
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    alerts: Mapped[list["Alert"]] = relationship(back_populates="vehicle")


class AuthorizedCamera(Base):
    __tablename__ = "authorized_cameras"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    camera_code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    camera_name: Mapped[str] = mapped_column(String(120), nullable=False)
    location_label: Mapped[str] = mapped_column(String(160), default="")
    owner_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    permission_status: Mapped[str] = mapped_column(String(24), default="APPROVED")
    active_status: Mapped[bool] = mapped_column(Boolean, default=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    retention_days: Mapped[int] = mapped_column(Integer, default=30)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    detections: Mapped[list["DetectionEvent"]] = relationship(back_populates="camera")


class DetectionEvent(Base):
    __tablename__ = "detection_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    camera_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("authorized_cameras.id"), nullable=True
    )
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), default="unknown")
    plate_number_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    plate_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    ocr_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    plate_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    ocr_engine: Mapped[str] = mapped_column(String(32), default="none")
    evidence_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    plate_crop_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(24), default="PROCESSED", index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    camera: Mapped[AuthorizedCamera | None] = relationship(back_populates="detections")
    alert: Mapped["Alert | None"] = relationship(back_populates="event", uselist=False)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    event_id: Mapped[str] = mapped_column(String(36), ForeignKey("detection_events.id"), nullable=False)
    vehicle_id: Mapped[str] = mapped_column(String(36), ForeignKey("lost_vehicles.id"), nullable=False)
    alert_status: Mapped[str] = mapped_column(String(24), default="POTENTIAL_MATCH", index=True)
    match_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    match_reason: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    event: Mapped[DetectionEvent] = relationship(back_populates="alert")
    vehicle: Mapped[LostVehicle] = relationship(back_populates="alerts")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity: Mapped[str] = mapped_column(String(48), default="")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

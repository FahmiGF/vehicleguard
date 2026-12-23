"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Role = Literal["admin", "officer", "viewer"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: Role
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class VehicleCreate(BaseModel):
    plate_number: str = Field(min_length=3, max_length=16)
    vehicle_type: Literal["motorcycle", "car", "truck", "bus", "unknown"] = "car"
    brand: str = Field(default="", max_length=64)
    model: str = Field(default="", max_length=64)
    color: str = Field(default="", max_length=48)
    year: int | None = Field(default=None, ge=1970, le=2100)
    missing_area: str = Field(default="", max_length=160)
    missing_date: datetime | None = None
    report_status: Literal["MISSING", "FOUND", "CLOSED"] = "MISSING"
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"] = "PENDING"


class VehicleUpdate(BaseModel):
    brand: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=64)
    color: str | None = Field(default=None, max_length=48)
    year: int | None = Field(default=None, ge=1970, le=2100)
    missing_area: str | None = Field(default=None, max_length=160)
    report_status: Literal["MISSING", "FOUND", "CLOSED"] | None = None
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"] | None = None


class CameraCreate(BaseModel):
    camera_code: str = Field(min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_-]+$")
    camera_name: str = Field(min_length=3, max_length=120)
    location_label: str = Field(default="", max_length=160)
    permission_status: Literal["APPROVED", "PENDING", "REVOKED"] = "APPROVED"
    active_status: bool = True
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    retention_days: int = Field(default=30, ge=1, le=365)


class CameraUpdate(BaseModel):
    camera_name: str | None = Field(default=None, min_length=3, max_length=120)
    location_label: str | None = Field(default=None, max_length=160)
    permission_status: Literal["APPROVED", "PENDING", "REVOKED"] | None = None
    active_status: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=365)


class SimulateDetectionRequest(BaseModel):
    plate_number: str = Field(min_length=3, max_length=16)
    vehicle_type: Literal["motorcycle", "car", "truck", "bus", "unknown"] = "car"
    camera_id: str | None = None
    notes: str = Field(default="", max_length=500)
    ocr_confidence: float = Field(default=0.86, ge=0, le=1)


class DemoDetectionRequest(BaseModel):
    plate_number: str | None = Field(default=None, max_length=16)
    vehicle_type: Literal["motorcycle", "car", "truck", "bus"] = "car"
    camera_id: str | None = None


class AlertReviewRequest(BaseModel):
    action: Literal["start_review", "verify", "reject", "escalate"]
    notes: str = Field(default="", max_length=1000)


class AlertEscalateRequest(BaseModel):
    notes: str = Field(default="", max_length=1000)

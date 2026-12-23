"""Reusable serializers for API responses."""
from __future__ import annotations

from datetime import timezone

from ..models import Alert, AuthorizedCamera, DetectionEvent, LostVehicle, User
from ..security import decrypt_plate, format_plate, mask_plate


def iso(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "created_at": iso(user.created_at),
    }


def vehicle_to_dict(vehicle: LostVehicle, reveal: bool = False) -> dict:
    plate = format_plate(decrypt_plate(vehicle.plate_number_encrypted))
    return {
        "id": vehicle.id,
        "report_id": vehicle.report_id,
        "plate_number": plate if reveal else mask_plate(plate),
        "plate_masked": mask_plate(plate),
        "vehicle_type": vehicle.vehicle_type,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "color": vehicle.color,
        "year": vehicle.year,
        "missing_date": iso(vehicle.missing_date),
        "missing_area": vehicle.missing_area,
        "report_status": vehicle.report_status,
        "verification_status": vehicle.verification_status,
        "has_image": bool(vehicle.image_path),
        "image_url": f"/api/vehicles/{vehicle.id}/image" if vehicle.image_path else None,
        "created_at": iso(vehicle.created_at),
        "updated_at": iso(vehicle.updated_at),
    }


def camera_to_dict(camera: AuthorizedCamera, reveal_location: bool = True) -> dict:
    return {
        "id": camera.id,
        "camera_code": camera.camera_code,
        "camera_name": camera.camera_name,
        "location_label": camera.location_label if reveal_location else "Lokasi dibatasi",
        "permission_status": camera.permission_status,
        "active_status": camera.active_status,
        # Coordinates are location data: authorised staff only.
        "lat": camera.lat if reveal_location else None,
        "lon": camera.lon if reveal_location else None,
        "retention_days": camera.retention_days,
        "created_at": iso(camera.created_at),
    }


def detection_to_dict(
    event: DetectionEvent, reveal_plate: bool = False, include_media: bool = True
) -> dict:
    plate = format_plate(decrypt_plate(event.plate_number_encrypted))
    data = {
        "id": event.id,
        "camera_id": event.camera_id,
        "camera": camera_to_dict(event.camera) if event.camera else None,
        "event_timestamp": iso(event.event_timestamp),
        "vehicle_type": event.vehicle_type,
        "plate_number": plate if reveal_plate else mask_plate(plate),
        "has_plate": bool(plate),
        "ocr_confidence": event.ocr_confidence,
        "plate_confidence": event.plate_confidence,
        "ocr_engine": event.ocr_engine,
        "processing_status": event.processing_status,
        "is_simulated": event.is_simulated,
        "notes": event.notes,
        "created_at": iso(event.created_at),
        "has_alert": event.alert is not None,
    }
    if include_media:
        data["evidence_url"] = f"/api/detections/{event.id}/evidence"
        data["plate_crop_url"] = (
            f"/api/detections/{event.id}/plate-crop" if event.plate_crop_path else None
        )
    return data


def alert_to_dict(alert: Alert, reveal_plate: bool = False) -> dict:
    return {
        "id": alert.id,
        "event_id": alert.event_id,
        "vehicle_id": alert.vehicle_id,
        "alert_status": alert.alert_status,
        "match_confidence": alert.match_confidence,
        "match_reason": alert.match_reason,
        "notes": alert.notes,
        "reviewed_by": alert.reviewed_by,
        "reviewed_at": iso(alert.reviewed_at),
        "created_at": iso(alert.created_at),
        "updated_at": iso(alert.updated_at),
        "event": detection_to_dict(alert.event, reveal_plate=reveal_plate),
        "vehicle": vehicle_to_dict(alert.vehicle, reveal=reveal_plate),
    }

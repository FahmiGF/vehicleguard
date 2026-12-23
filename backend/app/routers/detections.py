"""Detection ingestion, synthetic demo frames, and evidence access."""
from __future__ import annotations

import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_staff
from ..models import Alert, AuthorizedCamera, DetectionEvent, User
from ..schemas import DemoDetectionRequest, SimulateDetectionRequest
from ..security import encrypt_plate, format_plate, plate_hash
from ..services.audit import write_audit
from ..services.matching import find_matches
from ..services.serializers import alert_to_dict, detection_to_dict
from ..services.storage import UploadError, read_upload, resolve_media, save_bytes
from ..vision.pipeline import AnalysisResult, analyze_image, engine_info
from ..vision.synthetic import render_synthetic_frame

router = APIRouter(prefix="/api/detections", tags=["detections"])


def _validate_camera(db: Session, camera_id: str | None) -> AuthorizedCamera | None:
    if not camera_id:
        return None
    camera = db.get(AuthorizedCamera, camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Kamera tidak ditemukan")
    if camera.permission_status != "APPROVED" or not camera.active_status:
        raise HTTPException(status_code=400, detail="Kamera belum disetujui atau tidak aktif")
    return camera


def _persist_event(
    db: Session,
    user: User,
    *,
    result: AnalysisResult,
    evidence_bytes: bytes,
    camera: AuthorizedCamera | None,
    is_simulated: bool,
    notes: str,
    request: Request,
    ocr_confidence_override: float | None = None,
    engine_override: str | None = None,
) -> dict:
    ocr_confidence = (
        ocr_confidence_override if ocr_confidence_override is not None else result.ocr_confidence
    )
    event = DetectionEvent(
        camera_id=camera.id if camera else None,
        event_timestamp=datetime.now(timezone.utc),
        vehicle_type=result.vehicle_type,
        plate_number_encrypted=encrypt_plate(format_plate(result.plate_text)) if result.plate_text else None,
        plate_hash=plate_hash(result.plate_text) if result.plate_text else None,
        ocr_confidence=ocr_confidence,
        plate_confidence=result.plate_confidence,
        ocr_engine=engine_override or result.ocr_engine,
        processing_status=result.status,
        is_simulated=is_simulated,
        notes=notes,
        created_by=user.id,
    )
    event.evidence_path = save_bytes(evidence_bytes, "detection", ".jpg")
    if result.crop_png:
        event.plate_crop_path = save_bytes(result.crop_png, "plate", ".png")

    db.add(event)
    db.flush()

    should_match = (
        bool(result.plate_text)
        and ocr_confidence >= 0.45
        and result.status in {"PROCESSED", "LOW_QUALITY"}
    )
    alert = None
    if should_match:
        candidates = find_matches(db, result.plate_text, ocr_confidence)
        if candidates:
            best = candidates[0]
            alert = Alert(
                event_id=event.id,
                vehicle_id=best.vehicle.id,
                alert_status="POTENTIAL_MATCH",
                match_confidence=best.confidence,
                match_reason=best.reason,
            )
            db.add(alert)
            db.flush()

    write_audit(
        db,
        user,
        "detection.create",
        "detection_event",
        event.id,
        f"plate={format_plate(result.plate_text)} status={result.status} alert={'yes' if alert else 'no'} simulated={is_simulated}",
        request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(event)
    payload = {
        "detection": detection_to_dict(event, reveal_plate=True),
        "alert": alert_to_dict(alert, reveal_plate=True) if alert else None,
    }
    return payload


@router.get("/engine")
def get_engine(user: User = Depends(get_current_user)):
    return engine_info()


@router.get("")
def list_detections(
    status_filter: str = Query(default="", alias="status", max_length=24),
    camera_id: str = Query(default="", max_length=36),
    has_alert: bool | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    query = db.query(DetectionEvent)
    if status_filter:
        query = query.filter(DetectionEvent.processing_status == status_filter.upper())
    if camera_id:
        query = query.filter(DetectionEvent.camera_id == camera_id)
    events = query.order_by(DetectionEvent.created_at.desc()).limit(limit).all()
    if has_alert is not None:
        events = [event for event in events if (event.alert is not None) == has_alert]
    return [detection_to_dict(event, reveal_plate=True) for event in events]


@router.get("/{event_id}")
def get_detection(
    event_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    event = db.get(DetectionEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Detection event tidak ditemukan")
    payload = detection_to_dict(event, reveal_plate=True)
    payload["alert"] = alert_to_dict(event.alert, reveal_plate=True) if event.alert else None
    return payload


@router.post("/analyze", status_code=201)
def analyze_upload(
    request: Request,
    file: UploadFile = File(...),
    camera_id: str = Form(default=""),
    vehicle_type: str = Form(default=""),
    notes: str = Form(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    camera = _validate_camera(db, camera_id or None)
    try:
        data = read_upload(file)
    except UploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = analyze_image(data, vehicle_type_hint=vehicle_type or None)
    if result.status == "INVALID_IMAGE":
        raise HTTPException(status_code=400, detail="Gambar tidak dapat diproses")

    scoped_notes = notes or "Analisis gambar yang diunggah oleh petugas."
    payload = _persist_event(
        db,
        user,
        result=result,
        evidence_bytes=data,
        camera=camera,
        is_simulated=False,
        notes=scoped_notes,
        request=request,
    )
    payload["analysis"] = {
        "pipeline": result.pipeline,
        "ocr_text": result.plate_text,
        "raw_ocr": result.raw_ocr,
        "bbox": result.bbox,
    }
    payload["engine"] = engine_info()
    return payload


@router.post("/demo", status_code=201)
def analyze_demo(
    payload: DemoDetectionRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    camera = _validate_camera(db, payload.camera_id)
    image_bytes, truth = render_synthetic_frame(
        plate=payload.plate_number, vehicle_type=payload.vehicle_type
    )
    result = analyze_image(image_bytes, vehicle_type_hint=payload.vehicle_type, bbox_hint=truth["plate_bbox"])
    stored = _persist_event(
        db,
        user,
        result=result,
        evidence_bytes=image_bytes,
        camera=camera,
        is_simulated=True,
        notes="Frame sintetis dihasilkan untuk demonstrasi pipeline (bukan kendaraan nyata).",
        request=request,
    )
    stored["ground_truth"] = truth
    stored["ocr_correct"] = format_plate(result.plate_text) == format_plate(truth["plate_number"])
    stored["analysis"] = {
        "pipeline": result.pipeline,
        "ocr_text": result.plate_text,
        "raw_ocr": result.raw_ocr,
        "bbox": result.bbox,
        "annotated_url": f"/api/detections/{stored['detection']['id']}/annotated",
        "ground_truth_bbox": truth["plate_bbox"],
    }
    stored["engine"] = engine_info()
    # Persist annotated frame for the UI.
    if result.annotated_jpeg:
        event = db.get(DetectionEvent, stored["detection"]["id"])
        if event:
            event.evidence_path = save_bytes(result.annotated_jpeg, "annotated", ".jpg")
            db.commit()
    return stored


@router.post("/simulate", status_code=201)
def simulate_detection(
    payload: SimulateDetectionRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    """Manual event ingestion for workflow testing. Clearly labelled as simulated."""
    camera = _validate_camera(db, payload.camera_id)
    image_bytes, _truth = render_synthetic_frame(
        plate=payload.plate_number, vehicle_type=payload.vehicle_type
    )
    result = AnalysisResult(
        status="PROCESSED",
        plate_text=payload.plate_number,
        ocr_confidence=payload.ocr_confidence,
        plate_confidence=0.95,
        combined_confidence=payload.ocr_confidence,
        ocr_engine="manual",
        vehicle_type=payload.vehicle_type,
        vehicle_confidence=0.99,
        bbox=_truth["plate_bbox"],
        pipeline=[
            {"step": "ingest", "status": "ok", "detail": "manual simulation"},
            {"step": "quality_gate", "status": "processed", "confidence": payload.ocr_confidence},
        ],
    )
    payload_out = _persist_event(
        db,
        user,
        result=result,
        evidence_bytes=image_bytes,
        camera=camera,
        is_simulated=True,
        notes=payload.notes or "Event simulasi manual untuk pengujian alur verifikasi.",
        request=request,
        ocr_confidence_override=payload.ocr_confidence,
        engine_override="manual",
    )
    return payload_out


@router.get("/{event_id}/evidence")
def get_evidence(
    event_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    event = db.get(DetectionEvent, event_id)
    if not event or not event.evidence_path:
        raise HTTPException(status_code=404, detail="Bukti tidak tersedia")
    try:
        path = resolve_media(event.evidence_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    write_audit(
        db,
        user,
        "evidence.view",
        "detection_event",
        event.id,
        "Bukti gambar diakses",
        request.client.host if request.client else None,
    )
    db.commit()
    return FileResponse(path, media_type="image/jpeg")


@router.get("/{event_id}/plate-crop")
def get_plate_crop(
    event_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    event = db.get(DetectionEvent, event_id)
    if not event or not event.plate_crop_path:
        raise HTTPException(status_code=404, detail="Crop plat tidak tersedia")
    try:
        path = resolve_media(event.plate_crop_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    write_audit(
        db,
        user,
        "evidence.view_plate",
        "detection_event",
        event.id,
        "Crop plat diakses",
        request.client.host if request.client else None,
    )
    db.commit()
    return FileResponse(path, media_type="image/png")


@router.get("/{event_id}/annotated")
def get_annotated(
    event_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
):
    event = db.get(DetectionEvent, event_id)
    if not event or not event.evidence_path:
        raise HTTPException(status_code=404, detail="Anotasi tidak tersedia")
    try:
        path = resolve_media(event.evidence_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, media_type="image/jpeg")

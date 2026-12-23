"""Computer-vision pipeline: vehicle hint -> plate localisation -> OCR."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import cv2
import numpy as np

from .ocr import OCRResult, available_engine, read_plate


@dataclass
class PlateDetection:
    crop: np.ndarray | None
    bbox: dict[str, int] | None
    confidence: float
    method: str


@dataclass
class AnalysisResult:
    status: str
    plate_text: str = ""
    raw_ocr: str = ""
    ocr_confidence: float = 0.0
    plate_confidence: float = 0.0
    combined_confidence: float = 0.0
    ocr_engine: str = "none"
    vehicle_type: str = "unknown"
    vehicle_confidence: float = 0.0
    bbox: dict[str, int] | None = None
    crop_png: bytes | None = None
    annotated_jpeg: bytes | None = None
    pipeline: list[dict] = field(default_factory=list)


def decode_image(data: bytes) -> np.ndarray | None:
    if not data:
        return None
    array = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(array, cv2.IMREAD_COLOR)


def _order_points(points: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).reshape(-1)
    rect[0] = points[np.argmin(sums)]
    rect[2] = points[np.argmax(sums)]
    rect[1] = points[np.argmin(diffs)]
    rect[3] = points[np.argmax(diffs)]
    return rect


def _warp_plate(image: np.ndarray, points: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
    rect = _order_points(points.astype("float32"))
    (top_left, top_right, bottom_right, bottom_left) = rect
    width = int(
        max(np.linalg.norm(bottom_right - bottom_left), np.linalg.norm(top_right - top_left))
    )
    height = int(
        max(np.linalg.norm(top_right - bottom_right), np.linalg.norm(top_left - bottom_left))
    )
    width, height = max(width, 20), max(height, 8)
    destination = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype="float32"
    )
    matrix = cv2.getPerspectiveTransform(rect, destination)
    warped = cv2.warpPerspective(image, matrix, (width, height))
    warped = _fit_plate(warped)

    xs, ys = points[:, 0], points[:, 1]
    bbox = {
        "x": int(max(0, xs.min())),
        "y": int(max(0, ys.min())),
        "w": int(xs.max() - xs.min()),
        "h": int(ys.max() - ys.min()),
    }
    return warped, bbox


def _fit_plate(image: np.ndarray, target_height: int = 110) -> np.ndarray:
    """Resize a plate crop by height while preserving its aspect ratio."""
    height, width = image.shape[:2]
    if height <= 0 or width <= 0:
        return image
    scale = target_height / float(height)
    return cv2.resize(
        image,
        (max(20, int(round(width * scale))), target_height),
        interpolation=cv2.INTER_CUBIC,
    )


def _quad_candidates(
    binary: np.ndarray, gray: np.ndarray
) -> list[tuple[float, np.ndarray, dict]]:
    height, width = gray.shape[:2]
    image_area = float(height * width)
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[tuple[float, np.ndarray, dict]] = []
    for contour in contours:
        x, y, box_w, box_h = cv2.boundingRect(contour)
        if box_h <= 0 or box_w <= 0:
            continue
        # A plate is a wide, reasonably sized rectangle. This rejects vertical
        # lane markers and small texture blobs.
        aspect = box_w / box_h
        if not (2.0 <= aspect <= 7.5):
            continue
        if box_w < width * 0.035 or box_h < height * 0.02:
            continue
        area = float(cv2.contourArea(contour))
        if area < image_area * 0.0006 or area > image_area * 0.35:
            continue

        perimeter = cv2.arcLength(contour, True)
        if perimeter <= 0:
            continue
        approx = cv2.approxPolyDP(contour, 0.03 * perimeter, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            points = approx.reshape(4, 2).astype("float32")
        else:
            points = np.array(
                [[x, y], [x + box_w, y], [x + box_w, y + box_h], [x, y + box_h]],
                dtype="float32",
            )

        rectangularity = area / max(1.0, float(box_w * box_h))
        if rectangularity < 0.55:
            continue

        # Retro-reflective plates are usually brighter than their surroundings.
        region = gray[y : y + box_h, x : x + box_w]
        brightness = float(region.mean()) / 255.0 if region.size else 0.0
        brightness_factor = max(0.0, min(1.0, (brightness - 0.40) / 0.45))

        aspect_factor = 1.0 - min(1.0, abs(aspect - 3.2) / 4.0)
        size_factor = min(1.0, (area / image_area) / 0.03)
        score = (
            min(1.0, rectangularity)
            * aspect_factor
            * (0.45 + 0.55 * brightness_factor)
            * (0.55 + 0.45 * size_factor)
        )
        if score > 0:
            candidates.append((float(min(1.0, max(0.0, score))), points, {"area": area}))
    return candidates


def detect_plate_candidates(
    image: np.ndarray, bbox_hint: dict | None = None, limit: int = 5
) -> list[PlateDetection]:
    """Return the most plate-like regions, best first.

    Multiple candidates matter: the top geometric candidate can be a windshield
    or headlight. OCR is the final arbiter, so ``analyze_image`` tries several.
    """
    if bbox_hint:
        x, y, w, h = bbox_hint["x"], bbox_hint["y"], bbox_hint["w"], bbox_hint["h"]
        x, y = max(0, x), max(0, y)
        crop = image[y : y + h, x : x + w]
        if crop.size:
            return [
                PlateDetection(
                    _fit_plate(crop),
                    {"x": x, "y": y, "w": w, "h": h},
                    0.99,
                    "ground_truth_bbox",
                )
            ]
        return []

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
    filtered = cv2.bilateralFilter(gray, 9, 75, 75)
    edges = cv2.Canny(filtered, 60, 180)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (13, 5))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
    closed = cv2.dilate(closed, None, iterations=1)

    candidates = _quad_candidates(closed, gray)

    # Always add a retro-reflective (bright region) pass. On synthetic and
    # daytime footage this is the most reliable plate cue; over-closing merges
    # the plate with road markings, so only a tiny closing kernel is used.
    _, bright = cv2.threshold(filtered, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bright = cv2.morphologyEx(
        bright, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    )
    candidates.extend(_quad_candidates(bright, gray))

    if not candidates:
        return []

    candidates.sort(key=lambda item: item[0], reverse=True)
    detections: list[PlateDetection] = []
    seen: set[tuple[int, int, int, int]] = set()
    for score, points, _meta in candidates[: limit * 2]:
        crop, bbox = _warp_plate(image, points)
        signature = (bbox["x"] // 12, bbox["y"] // 12, bbox["w"] // 12, bbox["h"] // 12)
        if signature in seen:
            continue
        seen.add(signature)
        detections.append(PlateDetection(crop, bbox, score, "contour"))
        if len(detections) >= limit:
            break
    return detections


def detect_plate(image: np.ndarray, bbox_hint: dict | None = None) -> PlateDetection:
    """Locate the single most plate-like region in a frame."""
    candidates = detect_plate_candidates(image, bbox_hint=bbox_hint, limit=1)
    return candidates[0] if candidates else PlateDetection(None, None, 0.0, "none")


def _yolo_vehicle_type(image: np.ndarray) -> tuple[str, float] | None:
    model_path = os.environ.get("VG_YOLO_MODEL")
    if not model_path or not os.path.exists(model_path):
        return None
    try:  # pragma: no cover - optional dependency/weights
        from ultralytics import YOLO  # type: ignore

        model = YOLO(model_path)
        results = model.predict(image, verbose=False, conf=0.25)
        mapping = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
        best = ("unknown", 0.0)
        for result in results:
            for box in result.boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                if cls in mapping and conf > best[1]:
                    best = (mapping[cls], conf)
        return best
    except Exception:
        return None


def _annotate(image: np.ndarray, bbox: dict | None, text: str, confidence: float) -> bytes:
    output = image.copy()
    if bbox:
        x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
        color = (0, 220, 120) if confidence >= 0.55 else (0, 180, 255)
        cv2.rectangle(output, (x, y), (x + w, y + h), color, 3)
        label = f"{text or 'PLATE?'}  {confidence:.0%}"
        cv2.rectangle(output, (x, max(0, y - 34)), (x + max(220, len(label) * 14), y), color, -1)
        cv2.putText(
            output, label, (x + 8, max(24, y - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (10, 10, 10), 2
        )
    ok, encoded = cv2.imencode(".jpg", output, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    return encoded.tobytes() if ok else b""


def analyze_image(
    image_bytes: bytes,
    vehicle_type_hint: str | None = None,
    bbox_hint: dict | None = None,
) -> AnalysisResult:
    image = decode_image(image_bytes)
    if image is None:
        return AnalysisResult(status="INVALID_IMAGE")

    detections = detect_plate_candidates(image, bbox_hint=bbox_hint, limit=5)
    pipeline = [
        {"step": "decode", "status": "ok", "detail": f"{image.shape[1]}x{image.shape[0]}"},
        {
            "step": "plate_localisation",
            "status": "ok" if detections else "failed",
            "detail": detections[0].method if detections else "none",
            "confidence": round(detections[0].confidence, 3) if detections else 0.0,
            "candidates": len(detections),
        },
    ]

    if not detections:
        return AnalysisResult(
            status="NO_PLATE",
            vehicle_type=vehicle_type_hint or "unknown",
            pipeline=pipeline,
        )

    # Try each candidate; OCR decides which region really is a plate.
    best: tuple[float, PlateDetection, OCRResult] | None = None
    attempts: list[dict] = []
    for candidate in detections:
        ocr_result = read_plate(candidate.crop)
        combined = 0.55 * candidate.confidence + 0.45 * ocr_result.confidence
        attempts.append(
            {
                "bbox": candidate.bbox,
                "plate_confidence": round(candidate.confidence, 3),
                "text": ocr_result.text,
                "ocr_confidence": round(ocr_result.confidence, 3),
            }
        )
        if ocr_result.text and (best is None or combined > best[0]):
            best = (combined, candidate, ocr_result)

    if best is None:
        detection = detections[0]
        ocr = read_plate(detection.crop)
        combined = round(0.55 * detection.confidence + 0.45 * ocr.confidence, 4)
    else:
        combined_raw, detection, ocr = best
        combined = round(combined_raw, 4)

    pipeline.append(
        {
            "step": "ocr",
            "status": "ok" if ocr.text else "failed",
            "detail": ocr.engine,
            "confidence": round(ocr.confidence, 3),
            "attempts": attempts,
        }
    )

    vehicle_type, vehicle_conf = (vehicle_type_hint, 0.98) if vehicle_type_hint else ("unknown", 0.3)
    yolo = _yolo_vehicle_type(image)
    if yolo:
        vehicle_type, vehicle_conf = yolo

    combined = round(0.55 * detection.confidence + 0.45 * ocr.confidence, 4)
    if not ocr.text:
        status = "NO_PLATE_TEXT"
    elif combined < 0.35:
        status = "LOW_QUALITY"
    else:
        status = "PROCESSED"
    pipeline.append(
        {"step": "quality_gate", "status": status.lower(), "confidence": combined}
    )

    crop_ok, crop_encoded = cv2.imencode(".png", detection.crop)
    annotated = _annotate(image, detection.bbox, ocr.text, combined)

    return AnalysisResult(
        status=status,
        plate_text=ocr.text,
        raw_ocr=ocr.raw_text,
        ocr_confidence=round(ocr.confidence, 4),
        plate_confidence=round(detection.confidence, 4),
        combined_confidence=combined,
        ocr_engine=ocr.engine,
        vehicle_type=vehicle_type,
        vehicle_confidence=round(vehicle_conf, 4),
        bbox=detection.bbox,
        crop_png=crop_encoded.tobytes() if crop_ok else None,
        annotated_jpeg=annotated,
        pipeline=pipeline,
    )


def engine_info() -> dict:
    model_path = os.environ.get("VG_YOLO_MODEL")
    return {
        "ocr_engine": available_engine(),
        "plate_localisation": "opencv-contour",
        "vehicle_detection": "yolo" if model_path and os.path.exists(model_path) else "hint/heuristic",
        "yolo_configured": bool(model_path and os.path.exists(model_path)),
    }

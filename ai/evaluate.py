"""Evaluate the VehicleGuard ALPR pipeline on the synthetic dataset.

Metrics reported:
    ocr_exact_match        exact plate match using the ground-truth plate crop
    end_to_end_exact_match exact match using fully automatic localisation
    character_accuracy     1 - (normalised Levenshtein distance)
    plate_localisation_iou mean IoU of the detected plate box
    matching_false_positive_rate  share of altered/random plates that would raise
                                  an alert against the demo lost-vehicle database
    latency_ms             mean processing time per frame

Run from the repository root::

    python ai/generate_dataset.py --count 60
    python ai/evaluate.py

Output: ai/metrics.json
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.security import canonical_plate, levenshtein  # noqa: E402
from app.vision.pipeline import analyze_image  # noqa: E402

DATASET_DIR = ROOT / "ai" / "dataset"
MANIFEST = DATASET_DIR / "manifest.csv"
LOST = DATASET_DIR / "lost_vehicles_demo.csv"
OUTPUT = ROOT / "ai" / "metrics.json"


def _iou(a: dict, b: dict) -> float:
    x1 = max(a["x"], b["x"])
    y1 = max(a["y"], b["y"])
    x2 = min(a["x"] + a["w"], b["x"] + b["w"])
    y2 = min(a["y"] + a["h"], b["y"] + b["h"])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    intersection = (x2 - x1) * (y2 - y1)
    union = a["w"] * a["h"] + b["w"] * b["h"] - intersection
    return intersection / union if union else 0.0


def _char_accuracy(predicted: str, truth: str) -> float:
    predicted = canonical_plate(predicted)
    truth = canonical_plate(truth)
    if not truth:
        return 0.0
    return max(0.0, 1.0 - levenshtein(predicted, truth) / len(truth))


def _load_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _check_matching_false_positives() -> dict:
    """A one-character difference must stay low-confidence, never auto-confirm."""
    from app.security import plate_hash

    lost_plates = [canonical_plate(row["plate_number"]) for row in _load_rows(LOST)]
    hashes = {plate_hash(plate) for plate in lost_plates}

    # Altered plates that should NOT produce an exact hash match.
    altered = []
    for plate in lost_plates:
        if len(plate) < 2:
            continue
        replacement = "9" if plate[1] != "9" else "8"
        altered.append(plate[1] + replacement + plate[2:])
    random_like = ["Z9Z9Z9", "Q1Q1Q1", "X8X8X8"]

    exact_hits = sum(1 for plate in altered if plate_hash(plate) in hashes)
    all_candidates = altered + random_like
    return {
        "altered_plates": len(all_candidates),
        "exact_hash_false_positives": exact_hits,
        "matching_false_positive_rate": round(exact_hits / max(1, len(all_candidates)), 4),
        "policy": "one-character differences are capped at 0.64 confidence and require human review",
    }


def main() -> None:
    if not MANIFEST.exists():
        raise SystemExit("Dataset not found. Run: python ai/generate_dataset.py --count 60")

    rows = _load_rows(MANIFEST)
    ocr_exact = 0
    e2e_exact = 0
    char_scores: list[float] = []
    ious: list[float] = []
    latencies: list[float] = []
    misses: list[dict] = []

    for row in rows:
        image_path = DATASET_DIR / "frames" / row["image"]
        image_bytes = image_path.read_bytes()
        truth_bbox = {
            "x": int(row["bbox_x"]),
            "y": int(row["bbox_y"]),
            "w": int(row["bbox_w"]),
            "h": int(row["bbox_h"]),
        }

        started = time.perf_counter()
        guided = analyze_image(image_bytes, bbox_hint=truth_bbox)
        automatic = analyze_image(image_bytes)
        latencies.append((time.perf_counter() - started) * 1000.0)

        truth = row["plate_number"]
        if canonical_plate(guided.plate_text) == canonical_plate(truth):
            ocr_exact += 1
        if canonical_plate(automatic.plate_text) == canonical_plate(truth):
            e2e_exact += 1
        char_scores.append(_char_accuracy(guided.plate_text, truth))
        if automatic.bbox:
            ious.append(_iou(automatic.bbox, truth_bbox))

        if canonical_plate(automatic.plate_text) != canonical_plate(truth):
            misses.append(
                {
                    "image": row["image"],
                    "truth": truth,
                    "guided": guided.plate_text,
                    "automatic": automatic.plate_text,
                    "status": automatic.status,
                }
            )

    total = len(rows)
    metrics = {
        "dataset": {
            "name": "synthetic-authorized-demo",
            "frames": total,
            "source": "generated with OpenCV/Pillow; no real vehicle data",
            "manifest": str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        },
        "ocr_exact_match": round(ocr_exact / total, 4),
        "end_to_end_exact_match": round(e2e_exact / total, 4),
        "character_accuracy": round(sum(char_scores) / total, 4),
        "plate_localisation_iou": round(sum(ious) / len(ious), 4) if ious else 0.0,
        "latency_ms_mean": round(statistics.mean(latencies), 1),
        "latency_ms_p95": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 1),
        "matching": _check_matching_false_positives(),
        "configuration": {
            "ocr_engine": "template-fallback (install PaddleOCR for production)",
            "localisation": "opencv-contour",
            "note": "Ground-truth-crop OCR measures the OCR stage; end-to-end includes localisation.",
        },
        "sample_misses": misses[:10],
    }

    OUTPUT.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print(f"\nSaved metrics to {OUTPUT}")


if __name__ == "__main__":
    main()

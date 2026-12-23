"""Optional MLflow experiment tracking for VehicleGuard AI.

Usage:
    python ai/track_mlflow.py

Requires MLflow (``pip install mlflow``). Reads ai/metrics.json and logs params,
metrics, and the metrics artifact. If MLflow is unavailable the script prints a
clear message instead of failing the build.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / "ai" / "metrics.json"


def main() -> None:
    if not METRICS.exists():
        raise SystemExit("ai/metrics.json tidak ditemukan. Jalankan ai/evaluate.py terlebih dahulu.")

    metrics = json.loads(METRICS.read_text(encoding="utf-8"))

    try:
        import mlflow
    except ImportError:
        print("MLflow belum terpasang. Jalankan: pip install mlflow")
        print("Metrik tetap tersedia di ai/metrics.json:")
        print(json.dumps(metrics, indent=2, ensure_ascii=False))
        return

    mlflow.set_experiment("vehicleguard-alpr")
    with mlflow.start_run(run_name="synthetic-baseline"):
        mlflow.log_params(
            {
                "dataset_frames": metrics["dataset"]["frames"],
                "dataset_name": metrics["dataset"]["name"],
                "ocr_engine": metrics["configuration"]["ocr_engine"],
                "localisation": metrics["configuration"]["localisation"],
            }
        )
        mlflow.log_metrics(
            {
                "ocr_exact_match": metrics["ocr_exact_match"],
                "end_to_end_exact_match": metrics["end_to_end_exact_match"],
                "character_accuracy": metrics["character_accuracy"],
                "plate_localisation_iou": metrics["plate_localisation_iou"],
                "latency_ms_mean": metrics["latency_ms_mean"],
                "latency_ms_p95": metrics["latency_ms_p95"],
                "matching_false_positive_rate": metrics["matching"]["matching_false_positive_rate"],
            }
        )
        mlflow.log_artifact(str(METRICS), artifact_path="evaluation")
        print("Run MLflow selesai. Buka `mlflow ui` untuk melihat perbandingan eksperimen.")


if __name__ == "__main__":
    main()

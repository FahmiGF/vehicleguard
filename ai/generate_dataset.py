"""Generate a synthetic, licence-free ALPR evaluation dataset.

Run from the repository root::

    python ai/generate_dataset.py --count 60

Outputs:
    ai/dataset/frames/*.jpg       synthetic camera frames
    ai/dataset/manifest.csv       ground truth per frame
    ai/dataset/lost_vehicles_demo.csv  illustrative lost-vehicle database

Everything is computer-generated. No real vehicle, plate, or camera is used.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.vision.synthetic import random_plate, render_synthetic_frame  # noqa: E402

DATASET_DIR = ROOT / "ai" / "dataset"
FRAMES_DIR = DATASET_DIR / "frames"

LOST_VEHICLES = [
    ("RPT-2026-0001", "L 1234 ABC", "motorcycle", "Honda", "Vario", "Hitam", "Surabaya", "MISSING"),
    ("RPT-2026-0002", "W 5678 XYZ", "motorcycle", "Yamaha", "NMAX", "Merah", "Sidoarjo", "MISSING"),
    ("RPT-2026-0003", "S 9012 DEF", "car", "Toyota", "Avanza", "Putih", "Gresik", "MISSING"),
    ("RPT-2026-0004", "AG 2345 HIJ", "motorcycle", "Honda", "Beat", "Biru", "Malang", "FOUND"),
    ("RPT-2026-0005", "B 7788 KLP", "car", "Daihatsu", "Xenia", "Silver", "Jakarta", "MISSING"),
    ("RPT-2026-0006", "D 4412 MNO", "car", "Suzuki", "Ertiga", "Hitam", "Bandung", "MISSING"),
    ("RPT-2026-0007", "N 6621 PQR", "motorcycle", "Honda", "Scoopy", "Putih", "Malang", "MISSING"),
    ("RPT-2026-0008", "L 9034 STU", "car", "Mitsubishi", "Xpander", "Abu-abu", "Surabaya", "MISSING"),
    ("RPT-2026-0009", "F 1187 VWX", "car", "Honda", "Brio", "Merah", "Bekasi", "MISSING"),
    ("RPT-2026-0010", "K 5520 YZA", "motorcycle", "Yamaha", "Mio", "Hitam", "Semarang", "MISSING"),
    ("RPT-2026-0011", "P 3399 BCD", "truck", "Isuzu", "Elf", "Kuning", "Jember", "MISSING"),
    ("RPT-2026-0012", "M 7712 EFG", "car", "Toyota", "Innova", "Hitam", "Madura", "MISSING"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic ALPR dataset")
    parser.add_argument("--count", type=int, default=60, help="Number of frames to generate")
    parser.add_argument("--seed", type=int, default=2026, help="Deterministic RNG seed")
    args = parser.parse_args()

    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    manifest_path = DATASET_DIR / "manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "image",
                "plate_number",
                "vehicle_type",
                "bbox_x",
                "bbox_y",
                "bbox_w",
                "bbox_h",
                "condition",
            ]
        )
        for index in range(args.count):
            # Mix known lost-vehicle plates with random plates and both vehicle
            # classes so evaluation is not tuned to one template.
            if index % 3 == 0:
                plate = LOST_VEHICLES[index % len(LOST_VEHICLES)][1]
            else:
                plate = random_plate(rng)
            vehicle_type = "motorcycle" if index % 2 else "car"
            condition = ["clear", "sensor-noise", "low-light", "motion-blur"][index % 4]
            seed = args.seed + index
            image_bytes, truth = render_synthetic_frame(
                plate=plate, vehicle_type=vehicle_type, seed=seed
            )
            filename = f"frame_{index:04d}.jpg"
            (FRAMES_DIR / filename).write_bytes(image_bytes)
            bbox = truth["plate_bbox"]
            writer.writerow(
                [
                    filename,
                    truth["plate_number"],
                    truth["vehicle_type"],
                    bbox["x"],
                    bbox["y"],
                    bbox["w"],
                    bbox["h"],
                    condition,
                ]
            )

    with (DATASET_DIR / "lost_vehicles_demo.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "report_id",
                "plate_number",
                "vehicle_type",
                "brand",
                "model",
                "color",
                "missing_area",
                "status",
            ]
        )
        writer.writerows(LOST_VEHICLES)

    print(f"Generated {args.count} frames in {FRAMES_DIR}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()

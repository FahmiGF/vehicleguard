"""Seed VehicleGuard AI with clearly-labelled synthetic demo data.

Usage (from ``vehicleguard/backend``)::

    python seed.py            # idempotent: creates demo data if missing
    python seed.py --reset    # drop and recreate all tables first

Every plate, camera, and image here is fictional and generated locally. No real
lost-vehicle report or personal data is used.
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta, timezone

from app.database import Base, SessionLocal, engine
from app.models import Alert, AuditLog, AuthorizedCamera, DetectionEvent, LostVehicle, User
from app.security import encrypt_plate, format_plate, hash_password, plate_hash
from app.services.matching import find_matches
from app.services.storage import save_bytes
from app.vision.synthetic import render_synthetic_frame

DEMO_PASSWORD = "VehicleGuard#2026"

USERS = [
    {
        "name": "Admin VehicleGuard",
        "email": "admin@vehicleguard.id",
        "role": "admin",
        "password": DEMO_PASSWORD,
    },
    {
        "name": "Petugas Verifikasi",
        "email": "officer@vehicleguard.id",
        "role": "officer",
        "password": DEMO_PASSWORD,
    },
    {
        "name": "Analis Monitoring",
        "email": "viewer@vehicleguard.id",
        "role": "viewer",
        "password": DEMO_PASSWORD,
    },
]

CAMERAS = [
    ("CAM-001", "Kamera Uji Kampus A", "Simulasi - Gerbang Kampus A", -7.2575, 112.7521, "APPROVED"),
    ("CAM-002", "Kamera Uji Kampus B", "Simulasi - Area Parkir B", -7.2601, 112.7583, "APPROVED"),
    ("CAM-003", "Kamera Mitra Simpang 1", "Simulasi - Simpang Jalan 1", -7.2452, 112.7378, "APPROVED"),
    ("CAM-004", "Kamera Mitra Simpang 2", "Simulasi - Simpang Jalan 2", -7.2793, 112.7942, "APPROVED"),
    ("CAM-005", "Kamera Uji Perumahan", "Simulasi - Perumahan C", -7.2891, 112.7155, "PENDING"),
    ("CAM-006", "Kamera Uji Lab", "Simulasi - Laboratorium AI", -7.2817, 112.7950, "APPROVED"),
]

# Illustrative plates only — mirrors the masterplan example plus extra synthetic ones.
VEHICLES = [
    ("L 1234 ABC", "motorcycle", "Honda", "Vario", "Hitam", 2021, "Surabaya", -14, "MISSING", "VERIFIED"),
    ("W 5678 XYZ", "motorcycle", "Yamaha", "NMAX", "Merah", 2022, "Sidoarjo", -12, "MISSING", "VERIFIED"),
    ("S 9012 DEF", "car", "Toyota", "Avanza", "Putih", 2020, "Gresik", -10, "MISSING", "VERIFIED"),
    ("AG 2345 HIJ", "motorcycle", "Honda", "Beat", "Biru", 2019, "Malang", -9, "FOUND", "VERIFIED"),
    ("B 7788 KLP", "car", "Daihatsu", "Xenia", "Silver", 2021, "Jakarta", -8, "MISSING", "PENDING"),
    ("D 4412 MNO", "car", "Suzuki", "Ertiga", "Hitam", 2018, "Bandung", -7, "MISSING", "VERIFIED"),
    ("N 6621 PQR", "motorcycle", "Honda", "Scoopy", "Putih", 2020, "Malang", -6, "MISSING", "PENDING"),
    ("L 9034 STU", "car", "Mitsubishi", "Xpander", "Abu-abu", 2022, "Surabaya", -5, "MISSING", "VERIFIED"),
    ("F 1187 VWX", "car", "Honda", "Brio", "Merah", 2019, "Bekasi", -4, "MISSING", "PENDING"),
    ("K 5520 YZA", "motorcycle", "Yamaha", "Mio", "Hitam", 2017, "Semarang", -3, "MISSING", "VERIFIED"),
    ("P 3399 BCD", "truck", "Isuzu", "Elf", "Kuning", 2016, "Jember", -2, "MISSING", "PENDING"),
    ("M 7712 EFG", "car", "Toyota", "Innova", "Hitam", 2021, "Madura", -1, "MISSING", "VERIFIED"),
]

# Detections: (plate, vehicle_type, camera_code, days_ago, ocr_confidence, maybe_alert, alert_status)
DETECTIONS = [
    ("L 1234 ABC", "motorcycle", "CAM-001", 6, 0.93, True, "POTENTIAL_MATCH"),
    ("W 5678 XYZ", "motorcycle", "CAM-002", 5, 0.88, True, "UNDER_REVIEW"),
    ("S 9012 DEF", "car", "CAM-003", 4, 0.91, True, "CONFIRMED"),
    ("B 7788 KLP", "car", "CAM-004", 3, 0.83, True, "POTENTIAL_MATCH"),
    ("D 4412 MNO", "car", "CAM-001", 2, 0.90, True, "REJECTED"),
    ("N 6621 PQR", "motorcycle", "CAM-002", 2, 0.79, True, "ESCALATED"),
    ("L 9034 STU", "car", "CAM-003", 1, 0.87, True, "POTENTIAL_MATCH"),
    ("K 5520 YZB", "motorcycle", "CAM-006", 1, 0.52, True, "POTENTIAL_MATCH"),  # 1-char difference
    ("L 9087 ZZZ", "car", "CAM-001", 1, 0.86, False, None),
    ("B 1002 QQQ", "motorcycle", "CAM-004", 0, 0.81, False, None),
    ("M 7712 EFG", "car", "CAM-006", 0, 0.94, True, "POTENTIAL_MATCH"),
    ("D 8899 XYZ", "car", "CAM-003", 0, 0.77, False, None),
]

NOTES = {
    "POTENTIAL_MATCH": "Indikasi awal dari pipeline. Menunggu pemeriksaan petugas.",
    "UNDER_REVIEW": "Petugas sedang membandingkan bukti gambar dan data laporan.",
    "CONFIRMED": "Kecocokan telah diverifikasi melalui prosedur pemeriksaan internal.",
    "REJECTED": "Hasil pemeriksaan: bukan kendaraan yang dilaporkan hilang.",
    "ESCALATED": "Dieskalasi ke petugas berwenang untuk tindak lanjut.",
}


def reset_tables() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    rng = random.Random(42)
    try:
        if db.query(User).count() > 0:
            print("Data demo sudah ada. Gunakan --reset untuk membangun ulang.")
            return

        users = {}
        for entry in USERS:
            user = User(
                name=entry["name"],
                email=entry["email"],
                role=entry["role"],
                password_hash=hash_password(entry["password"]),
            )
            db.add(user)
            db.flush()
            users[entry["role"]] = user
        admin = users["admin"]
        officer = users["officer"]
        print("Users: " + ", ".join(user.email for user in users.values()))

        cameras = {}
        for code, name, label, lat, lon, permission in CAMERAS:
            camera = AuthorizedCamera(
                camera_code=code,
                camera_name=name,
                location_label=label,
                owner_id=admin.id,
                permission_status=permission,
                active_status=permission == "APPROVED",
                lat=lat,
                lon=lon,
                retention_days=rng.choice([14, 30, 60]),
            )
            db.add(camera)
            db.flush()
            cameras[code] = camera
        print(f"Cameras: {len(cameras)}")

        vehicles = []
        now = datetime.now(timezone.utc)
        for index, (plate, vtype, brand, model, color, year, area, days_ago, status, verification) in enumerate(
            VEHICLES, start=1
        ):
            plate_text = format_plate(plate)
            vehicle = LostVehicle(
                report_id=f"RPT-2026-{index:04d}",
                plate_number_encrypted=encrypt_plate(plate_text),
                plate_hash=plate_hash(plate_text),
                vehicle_type=vtype,
                brand=brand,
                model=model,
                color=color,
                year=year,
                missing_date=now - timedelta(days=abs(days_ago) + 3),
                missing_area=area,
                report_status=status,
                verification_status=verification,
                created_by=admin.id,
                created_at=now - timedelta(days=abs(days_ago) + 2),
                updated_at=now - timedelta(days=abs(days_ago) + 2),
            )
            db.add(vehicle)
            db.flush()
            vehicles.append(vehicle)
            db.add(
                AuditLog(
                    user_id=admin.id,
                    action="vehicle.create",
                    entity="lost_vehicle",
                    entity_id=vehicle.id,
                    detail=f"Seed: {vehicle.report_id} dibuat",
                    created_at=vehicle.created_at,
                )
            )
        print(f"Lost vehicles: {len(vehicles)}")

        created_alerts = 0
        for plate, vtype, camera_code, days_ago, confidence, make_alert, alert_status in DETECTIONS:
            camera = cameras[camera_code]
            event_time = now - timedelta(days=days_ago, hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
            image_bytes, _truth = render_synthetic_frame(
                plate=plate, vehicle_type=vtype, seed=rng.randint(1, 10**6)
            )
            event = DetectionEvent(
                camera_id=camera.id,
                event_timestamp=event_time,
                vehicle_type=vtype,
                plate_number_encrypted=encrypt_plate(format_plate(plate)),
                plate_hash=plate_hash(plate),
                ocr_confidence=confidence,
                plate_confidence=round(rng.uniform(0.72, 0.98), 3),
                ocr_engine="seed-synthetic",
                processing_status="PROCESSED",
                is_simulated=True,
                notes="Frame sintetis untuk demonstrasi. Bukan kendaraan nyata.",
                created_by=officer.id,
                created_at=event_time,
            )
            event.evidence_path = save_bytes(image_bytes, "seed_detection", ".jpg")
            db.add(event)
            db.flush()

            if make_alert:
                candidates = find_matches(db, plate, confidence)
                if candidates:
                    best = candidates[0]
                    alert = Alert(
                        event_id=event.id,
                        vehicle_id=best.vehicle.id,
                        alert_status=alert_status,
                        match_confidence=best.confidence,
                        match_reason=best.reason,
                        notes=NOTES.get(alert_status, ""),
                    )
                    if alert_status in {"UNDER_REVIEW", "CONFIRMED", "REJECTED", "ESCALATED"}:
                        alert.reviewed_by = officer.id
                        alert.reviewed_at = event_time + timedelta(hours=2)
                    alert.created_at = event_time
                    alert.updated_at = event_time + timedelta(hours=2)
                    db.add(alert)
                    db.flush()
                    created_alerts += 1
                    db.add(
                        AuditLog(
                            user_id=officer.id,
                            action="alert.seed",
                            entity="alert",
                            entity_id=alert.id,
                            detail=f"Seed: status {alert_status}",
                            created_at=event_time,
                        )
                    )

            db.add(
                AuditLog(
                    user_id=officer.id,
                    action="detection.create",
                    entity="detection_event",
                    entity_id=event.id,
                    detail=f"Seed: plate={format_plate(plate)} confidence={confidence}",
                    created_at=event_time,
                )
            )

        print(f"Detections: {len(DETECTIONS)}, alerts: {created_alerts}")

        db.add(
            AuditLog(
                user_id=admin.id,
                action="system.seed",
                entity="system",
                detail="Database demo sintetis dimuat",
            )
        )
        db.commit()

        print("\nAkun demo (password sama untuk semua):")
        for entry in USERS:
            print(f"  {entry['role']:<8} {entry['email']:<28} {entry['password']}")
        print("\nSelesai. Jalankan: uvicorn app.main:app --reload --port 8000")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed VehicleGuard AI demo data")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate all tables")
    args = parser.parse_args()
    if args.reset:
        reset_tables()
        print("Tabel dibuat ulang.")
    seed()

"""Pytest fixtures. Must set environment before importing the app."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="vehicleguard-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["VG_DATA_DIR"] = str(_TMP)
os.environ["VG_AUTO_CREATE_SCHEMA"] = "1"
os.environ["VG_JWT_SECRET"] = "test-only-jwt-secret"
os.environ["VG_PLATE_SECRET"] = "test-only-plate-secret"
os.environ["VG_DEMO_MODE"] = "1"
os.environ["VG_LOGIN_RATE_LIMIT"] = "100"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuthorizedCamera, LostVehicle, User  # noqa: E402
from app.security import encrypt_plate, format_plate, hash_password, plate_hash  # noqa: E402

PASSWORD = "TestPass#2026"


@pytest.fixture(scope="session", autouse=True)
def seeded_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        users = [
            User(name="Test Admin", email="admin@test.id", role="admin", password_hash=hash_password(PASSWORD)),
            User(name="Test Officer", email="officer@test.id", role="officer", password_hash=hash_password(PASSWORD)),
            User(name="Test Viewer", email="viewer@test.id", role="viewer", password_hash=hash_password(PASSWORD)),
        ]
        db.add_all(users)
        db.flush()

        cameras = [
            AuthorizedCamera(
                camera_code="CAM-T1",
                camera_name="Kamera Test 1",
                location_label="Lokasi Test 1",
                owner_id=users[0].id,
                permission_status="APPROVED",
                active_status=True,
                lat=-7.25,
                lon=112.75,
            ),
            AuthorizedCamera(
                camera_code="CAM-T2",
                camera_name="Kamera Test 2",
                location_label="Lokasi Test 2",
                owner_id=users[0].id,
                permission_status="PENDING",
                active_status=False,
                lat=-7.26,
                lon=112.76,
            ),
        ]
        db.add_all(cameras)
        db.flush()

        vehicles = [
            ("RPT-TEST-0001", "L 1234 ABC", "motorcycle", "Honda", "Vario", "Hitam", "Surabaya", "MISSING", "VERIFIED"),
            ("RPT-TEST-0002", "W 5678 XYZ", "motorcycle", "Yamaha", "NMAX", "Merah", "Sidoarjo", "MISSING", "PENDING"),
            ("RPT-TEST-0003", "S 9012 DEF", "car", "Toyota", "Avanza", "Putih", "Gresik", "FOUND", "VERIFIED"),
        ]
        for report_id, plate, vtype, brand, model, color, area, status, verification in vehicles:
            db.add(
                LostVehicle(
                    report_id=report_id,
                    plate_number_encrypted=encrypt_plate(format_plate(plate)),
                    plate_hash=plate_hash(plate),
                    vehicle_type=vtype,
                    brand=brand,
                    model=model,
                    color=color,
                    missing_area=area,
                    report_status=status,
                    verification_status=verification,
                    created_by=users[0].id,
                )
            )
        db.commit()
        yield
    finally:
        db.close()


@pytest.fixture()
def client():
    from app.routers.auth import _attempts

    _attempts.clear()
    with TestClient(app) as test_client:
        yield test_client


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def admin_headers(client):
    return _login(client, "admin@test.id")


@pytest.fixture()
def officer_headers(client):
    return _login(client, "officer@test.id")


@pytest.fixture()
def viewer_headers(client):
    return _login(client, "viewer@test.id")


@pytest.fixture()
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

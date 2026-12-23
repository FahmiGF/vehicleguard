"""Authentication and role-based access control tests."""
from __future__ import annotations


def test_login_success_returns_token_and_user(client):
    response = client.post(
        "/api/auth/login", json={"email": "officer@test.id", "password": "TestPass#2026"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "officer"
    assert body["access_token"].count(".") == 2


def test_login_failure_is_generic(client):
    response = client.post(
        "/api/auth/login", json={"email": "officer@test.id", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert "salah" in response.json()["detail"].lower()


def test_unauthenticated_request_is_rejected(client):
    assert client.get("/api/vehicles").status_code == 401


def test_me_requires_valid_token(client):
    response = client.post(
        "/api/auth/login", json={"email": "admin@test.id", "password": "TestPass#2026"}
    )
    token = response.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "admin@test.id"


def test_viewer_cannot_create_vehicle(client, viewer_headers):
    response = client.post(
        "/api/vehicles",
        headers=viewer_headers,
        json={"plate_number": "B 1234 VIEW", "vehicle_type": "car"},
    )
    assert response.status_code == 403


def test_viewer_cannot_access_audit_log(client, viewer_headers):
    assert client.get("/api/audit", headers=viewer_headers).status_code == 403


def test_viewer_cannot_access_detection_events(client, viewer_headers):
    assert client.get("/api/detections", headers=viewer_headers).status_code == 403


def test_only_admin_can_create_camera(client, officer_headers):
    response = client.post(
        "/api/cameras",
        headers=officer_headers,
        json={
            "camera_code": "CAM-OFFICER",
            "camera_name": "Kamera Officer",
            "location_label": "Test",
            "permission_status": "APPROVED",
        },
    )
    assert response.status_code == 403


def test_viewer_camera_location_is_redacted(client, viewer_headers):
    response = client.get("/api/cameras", headers=viewer_headers)
    assert response.status_code == 200
    for camera in response.json():
        assert camera["lat"] is None
        assert camera["lon"] is None
        assert camera["location_label"] == "Lokasi dibatasi"


def test_officer_camera_location_is_visible(client, officer_headers):
    response = client.get("/api/cameras", headers=officer_headers)
    assert response.status_code == 200
    with_coordinates = [camera for camera in response.json() if camera["lat"] is not None]
    assert with_coordinates

"""Vehicle, detection, evidence, and audit tests."""
from __future__ import annotations


def test_duplicate_active_report_is_rejected(client, officer_headers):
    response = client.post(
        "/api/vehicles",
        headers=officer_headers,
        json={"plate_number": "L 1234 ABC", "vehicle_type": "motorcycle"},
    )
    assert response.status_code == 409


def test_officer_can_create_vehicle_and_plate_is_encrypted(client, officer_headers, db_session):
    response = client.post(
        "/api/vehicles",
        headers=officer_headers,
        json={
            "plate_number": "B 4321 NEW",
            "vehicle_type": "car",
            "brand": "Honda",
            "model": "City",
            "color": "Putih",
            "missing_area": "Jakarta",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["report_id"].startswith("RPT-")
    assert body["plate_number"] == "B 4321 NEW"
    assert body["has_image"] is False

    from app.models import LostVehicle

    vehicle = db_session.get(LostVehicle, body["id"])
    assert vehicle is not None
    assert "B 4321 NEW" not in vehicle.plate_number_encrypted
    assert vehicle.plate_hash


def test_viewer_sees_masked_plate_and_cannot_reveal(client, officer_headers, viewer_headers):
    created = client.post(
        "/api/vehicles",
        headers=officer_headers,
        json={"plate_number": "D 9988 MSK", "vehicle_type": "car"},
    ).json()

    detail = client.get(f"/api/vehicles/{created['id']}", headers=viewer_headers)
    assert detail.status_code == 200
    assert "9988" not in detail.json()["plate_number"]

    reveal = client.post(f"/api/vehicles/{created['id']}/reveal", headers=viewer_headers)
    assert reveal.status_code == 403

    reveal_officer = client.post(f"/api/vehicles/{created['id']}/reveal", headers=officer_headers)
    assert reveal_officer.status_code == 200
    assert reveal_officer.json()["plate_number"] == "D 9988 MSK"


def test_vehicle_update_marks_found(client, officer_headers):
    created = client.post(
        "/api/vehicles",
        headers=officer_headers,
        json={"plate_number": "F 1122 FIND", "vehicle_type": "car"},
    ).json()
    updated = client.patch(
        f"/api/vehicles/{created['id']}",
        headers=officer_headers,
        json={"report_status": "FOUND", "verification_status": "VERIFIED"},
    )
    assert updated.status_code == 200
    assert updated.json()["report_status"] == "FOUND"
    assert updated.json()["verification_status"] == "VERIFIED"


def test_inactive_camera_cannot_receive_detection(client, officer_headers):
    cameras = client.get("/api/cameras", headers=officer_headers).json()
    pending = next(camera for camera in cameras if camera["camera_code"] == "CAM-T2")
    response = client.post(
        "/api/detections/simulate",
        headers=officer_headers,
        json={"plate_number": "L 1234 ABC", "camera_id": pending["id"]},
    )
    assert response.status_code == 400


def test_invalid_upload_is_rejected(client, officer_headers):
    response = client.post(
        "/api/detections/analyze",
        headers=officer_headers,
        files={"file": ("notes.txt", b"this is not an image", "text/plain")},
    )
    assert response.status_code == 400


def test_evidence_access_is_audited(client, officer_headers, admin_headers):
    cameras = client.get("/api/cameras", headers=officer_headers).json()
    camera = next(item for item in cameras if item["camera_code"] == "CAM-T1")
    created = client.post(
        "/api/detections/simulate",
        headers=officer_headers,
        json={"plate_number": "W 5678 XYZ", "camera_id": camera["id"], "ocr_confidence": 0.9},
    )
    assert created.status_code == 201
    event_id = created.json()["detection"]["id"]

    evidence = client.get(f"/api/detections/{event_id}/evidence", headers=officer_headers)
    assert evidence.status_code == 200
    assert evidence.headers["content-type"].startswith("image/")

    audit = client.get("/api/audit?action=evidence.view", headers=admin_headers)
    assert audit.status_code == 200
    assert any(entry["entity_id"] == event_id for entry in audit.json()["items"])


def test_viewer_cannot_access_evidence(client, officer_headers, viewer_headers):
    cameras = client.get("/api/cameras", headers=officer_headers).json()
    camera = next(item for item in cameras if item["camera_code"] == "CAM-T1")
    created = client.post(
        "/api/detections/simulate",
        headers=officer_headers,
        json={"plate_number": "L 1234 ABC", "camera_id": camera["id"], "ocr_confidence": 0.9},
    )
    event_id = created.json()["detection"]["id"]
    response = client.get(f"/api/detections/{event_id}/evidence", headers=viewer_headers)
    assert response.status_code == 403


def test_audit_csv_export(client, admin_headers):
    response = client.get("/api/audit/export.csv", headers=admin_headers)
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "timestamp,action,entity" in response.text

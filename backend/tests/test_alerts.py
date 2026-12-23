"""Alert workflow tests: mandatory human review and valid state transitions."""
from __future__ import annotations


def _camera_id(client, headers) -> str:
    cameras = client.get("/api/cameras", headers=headers).json()
    return next(camera["id"] for camera in cameras if camera["camera_code"] == "CAM-T1")


def _create_alert(client, headers) -> dict:
    response = client.post(
        "/api/detections/simulate",
        headers=headers,
        json={
            "plate_number": "L 1234 ABC",
            "vehicle_type": "motorcycle",
            "camera_id": _camera_id(client, headers),
            "ocr_confidence": 0.92,
            "notes": "Uji alur alert",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["alert"] is not None
    assert body["alert"]["alert_status"] == "POTENTIAL_MATCH"
    return body["alert"]


def test_verify_before_review_is_rejected(client, officer_headers):
    alert = _create_alert(client, officer_headers)
    response = client.post(
        f"/api/alerts/{alert['id']}/review",
        headers=officer_headers,
        json={"action": "verify", "notes": "langsung verifikasi"},
    )
    assert response.status_code == 409


def test_full_review_workflow(client, officer_headers):
    alert = _create_alert(client, officer_headers)

    started = client.post(
        f"/api/alerts/{alert['id']}/review",
        headers=officer_headers,
        json={"action": "start_review", "notes": "memeriksa bukti"},
    )
    assert started.status_code == 200
    assert started.json()["alert_status"] == "UNDER_REVIEW"
    assert started.json()["reviewed_by"] is not None

    verified = client.post(
        f"/api/alerts/{alert['id']}/review",
        headers=officer_headers,
        json={"action": "verify", "notes": "cocok setelah pemeriksaan"},
    )
    assert verified.status_code == 200
    assert verified.json()["alert_status"] == "CONFIRMED"

    again = client.post(
        f"/api/alerts/{alert['id']}/review",
        headers=officer_headers,
        json={"action": "verify"},
    )
    assert again.status_code == 409

    history = client.get(f"/api/alerts/{alert['id']}/history", headers=officer_headers)
    assert history.status_code == 200
    actions = {entry["action"] for entry in history.json()}
    assert "alert.start_review" in actions
    assert "alert.verify" in actions


def test_reject_and_escalate_paths(client, officer_headers):
    first = _create_alert(client, officer_headers)
    rejected = client.post(
        f"/api/alerts/{first['id']}/review",
        headers=officer_headers,
        json={"action": "reject", "notes": "bukan kendaraan yang sama"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["alert_status"] == "REJECTED"

    second = _create_alert(client, officer_headers)
    escalated = client.post(
        f"/api/alerts/{second['id']}/review",
        headers=officer_headers,
        json={"action": "escalate", "notes": "perlu petugas berwenang"},
    )
    assert escalated.status_code == 200
    assert escalated.json()["alert_status"] == "ESCALATED"


def test_low_confidence_detection_does_not_create_alert(client, officer_headers):
    response = client.post(
        "/api/detections/simulate",
        headers=officer_headers,
        json={
            "plate_number": "L 1234 ABC",
            "vehicle_type": "motorcycle",
            "camera_id": _camera_id(client, officer_headers),
            "ocr_confidence": 0.20,
        },
    )
    assert response.status_code == 201
    assert response.json()["alert"] is None


def test_viewer_cannot_review_alert(client, officer_headers, viewer_headers):
    alert = _create_alert(client, officer_headers)
    response = client.post(
        f"/api/alerts/{alert['id']}/review",
        headers=viewer_headers,
        json={"action": "start_review"},
    )
    assert response.status_code == 403


def test_alert_list_filters_by_status(client, officer_headers):
    response = client.get("/api/alerts?status=CONFIRMED", headers=officer_headers)
    assert response.status_code == 200
    assert all(item["alert_status"] == "CONFIRMED" for item in response.json()["items"])

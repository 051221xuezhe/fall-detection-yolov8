from datetime import datetime

from app.db import SessionLocal, now
from app.models import Alarm, Camera


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_login_rejects_bad_password(client):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_cameras_require_login(client):
    assert client.get("/api/cameras").status_code == 401


def test_camera_list(client, admin_headers):
    response = client.get("/api/cameras", headers=admin_headers)
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    assert payload[0]["zones"]
    assert payload[0]["status"] in ("running", "offline", "error")


def test_settings_roundtrip(client, admin_headers):
    response = client.get("/api/settings", headers=admin_headers)
    assert response.status_code == 200
    original = response.json()["values"]["score_confirm"]
    updated = client.put(
        "/api/settings",
        headers=admin_headers,
        json={"values": {"score_confirm": 0.8}},
    )
    assert updated.status_code == 200
    assert updated.json()["values"]["score_confirm"] == 0.8
    client.put("/api/settings", headers=admin_headers, json={"values": {"score_confirm": original}})


def test_nurse_cannot_change_settings(client, nurse_headers):
    response = client.put("/api/settings", headers=nurse_headers, json={"values": {"score_confirm": 0.7}})
    assert response.status_code == 403


def test_alarm_lifecycle(client, admin_headers):
    with SessionLocal() as db:
        camera = db.query(Camera).first()
        alarm = Alarm(
            alarm_no=f"FTEST{datetime.now():%H%M%S%f}",
            camera_id=camera.id,
            track_id=7,
            zone="测试区域",
            level=2,
            status="PENDING",
            score=0.81,
            detected_at=now(),
            confirmed_at=now(),
            pushed_at=now(),
            snapshot_path="",
            bbox_json="[1,2,3,4]",
            features_json='{"aspect": 2.1, "theta": 63.5}',
        )
        db.add(alarm)
        db.commit()
        alarm_id = alarm.id

    listed = client.get("/api/alarms?status=ACTIVE", headers=admin_headers)
    assert listed.status_code == 200
    assert any(item["id"] == alarm_id for item in listed.json()["items"])

    ack = client.post(f"/api/alarms/{alarm_id}/ack", headers=admin_headers, json={"note": "test"})
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACCEPTED"

    arrived = client.post(f"/api/alarms/{alarm_id}/arrive", headers=admin_headers, json={"note": "test"})
    assert arrived.status_code == 200
    assert arrived.json()["status"] == "ARRIVED"

    closed = client.post(
        f"/api/alarms/{alarm_id}/close",
        headers=admin_headers,
        json={"result": "已扶起", "remark": "test", "is_false": False},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "CLOSED"
    assert closed.json()["closed_at"]


def test_stats_endpoints(client, admin_headers):
    for path in ("/api/stats/summary", "/api/stats/trend", "/api/stats/hours", "/api/stats/levels", "/api/stats/zones"):
        response = client.get(path, headers=admin_headers)
        assert response.status_code == 200, path


def test_evidence_requires_token(client, admin_headers):
    assert client.get("/api/evidence/2020-01-01/missing.jpg").status_code in (401, 422)
    response = client.get("/api/evidence/2020-01-01/missing.jpg", headers=admin_headers)
    assert response.status_code == 404

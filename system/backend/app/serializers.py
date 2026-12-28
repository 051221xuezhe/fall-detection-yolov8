from __future__ import annotations

import json

from .models import Alarm, Camera


def alarm_dict(alarm: Alarm) -> dict:
    try:
        bbox = json.loads(alarm.bbox_json or "[]")
    except json.JSONDecodeError:
        bbox = []
    try:
        features = json.loads(alarm.features_json or "{}")
    except json.JSONDecodeError:
        features = {}
    return {
        "id": alarm.id,
        "alarm_no": alarm.alarm_no,
        "camera_id": alarm.camera_id,
        "camera_name": alarm.camera.name if alarm.camera else "",
        "elder_id": alarm.elder_id,
        "elder_name": alarm.elder.name if alarm.elder else None,
        "track_id": alarm.track_id,
        "zone": alarm.zone,
        "level": alarm.level,
        "status": alarm.status,
        "score": round(alarm.score, 3),
        "detected_at": alarm.detected_at.isoformat(),
        "accepted_at": alarm.accepted_at.isoformat() if alarm.accepted_at else None,
        "arrived_at": alarm.arrived_at.isoformat() if alarm.arrived_at else None,
        "closed_at": alarm.closed_at.isoformat() if alarm.closed_at else None,
        "snapshot_url": f"/api/evidence/{alarm.snapshot_path}" if alarm.snapshot_path else None,
        "clip_url": f"/api/evidence/{alarm.clip_path}" if alarm.clip_path else None,
        "bbox": bbox,
        "features": features,
        "handler_name": alarm.handler.display_name if alarm.handler else None,
        "handle_result": alarm.handle_result,
        "is_false": alarm.is_false,
        "remark": alarm.remark,
    }


def camera_dict(camera: Camera, manager=None) -> dict:
    worker = manager.get(camera.id) if manager else None
    running = bool(worker and worker.is_alive())
    last_error = (worker.last_error if worker else None) or camera.last_error
    return {
        "id": camera.id,
        "name": camera.name,
        "location": camera.location,
        "source": camera.source,
        "enabled": camera.enabled,
        "status": "running" if running else ("error" if last_error else "offline"),
        "zones": camera.zones,
        "running": running,
        "fps": round(worker.fps, 1) if worker else 0.0,
        "last_frame_age": worker.frame_age if worker else None,
        "last_error": last_error,
        "elders": [elder.name for elder in camera.elders],
    }

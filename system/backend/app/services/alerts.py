from __future__ import annotations

import json
from datetime import timedelta

import cv2
from sqlalchemy import func, select

from ..config import EVIDENCE_DIR, settings
from ..db import SessionLocal, now
from ..models import Alarm, AlarmLog, Camera
from ..serializers import alarm_dict
from .fall_logic import FallEvent
from .runtime import get_config
from .tracker import Track
from .ws_manager import WSManager


class AlertService:
    def __init__(self, ws: WSManager) -> None:
        self.ws = ws

    def handle_fall(
        self,
        camera_id: int,
        camera_name: str,
        track: Track,
        event: FallEvent,
        frame,
    ) -> None:
        cfg = get_config()
        timestamp = now()
        db = SessionLocal()
        try:
            camera = db.get(Camera, camera_id)
            if camera is None:
                return
            since = timestamp - timedelta(seconds=cfg["dedupe_seconds"])
            duplicate = db.scalar(
                select(Alarm)
                .where(
                    Alarm.camera_id == camera_id,
                    Alarm.detected_at >= since,
                    Alarm.status.notin_(("CLOSED", "FALSE_ALARM")),
                )
                .order_by(Alarm.detected_at.desc())
                .limit(1)
            )
            if duplicate is not None:
                return

            active_count = db.scalar(
                select(func.count(Alarm.id)).where(
                    Alarm.camera_id == camera_id,
                    Alarm.status.in_(("PENDING", "ACCEPTED", "ARRIVED")),
                )
            ) or 0
            if active_count >= int(cfg["max_pending_per_camera"]):
                return

            hour = timestamp.hour
            night = hour >= int(cfg["night_start"]) or hour < int(cfg["night_end"])
            level = 1 if (night or event.zone_risk >= 0.9 or event.score >= 0.95) else 2

            elder = None
            if camera.elders:
                elder = sorted(camera.elders, key=lambda item: item.care_level)[0]

            alarm_no = f"F{timestamp:%Y%m%d%H%M%S}{camera_id:02d}{track.id:02d}"
            day = timestamp.strftime("%Y-%m-%d")
            folder = EVIDENCE_DIR / day
            folder.mkdir(parents=True, exist_ok=True)
            filename = f"{alarm_no}.jpg"
            cv2.imwrite(
                str(folder / filename),
                frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), 88],
            )

            alarm = Alarm(
                alarm_no=alarm_no,
                camera_id=camera_id,
                elder_id=elder.id if elder else None,
                track_id=track.id,
                zone=event.zone_name,
                level=level,
                status="PENDING",
                score=event.score,
                detected_at=timestamp,
                confirmed_at=timestamp,
                pushed_at=timestamp,
                snapshot_path=f"{day}/{filename}",
                bbox_json=json.dumps(event.features.get("bbox", []), ensure_ascii=False),
                features_json=json.dumps(event.features, ensure_ascii=False),
            )
            db.add(alarm)
            db.flush()
            db.add(
                AlarmLog(
                    alarm_id=alarm.id,
                    action="DETECTED",
                    note=f"score={event.score:.2f}, zone={event.zone_name}",
                )
            )
            db.commit()
            db.refresh(alarm)
            payload = alarm_dict(alarm)
            self.ws.broadcast_threadsafe({"type": "alarm", "data": payload})
        finally:
            db.close()

    def latest_pending(self, limit: int = 10) -> list[dict]:
        db = SessionLocal()
        try:
            rows = db.scalars(
                select(Alarm)
                .where(Alarm.status.in_(("PENDING", "ACCEPTED", "ARRIVED")))
                .order_by(Alarm.detected_at.desc())
                .limit(limit)
            ).all()
            return [alarm_dict(row) for row in rows]
        finally:
            db.close()

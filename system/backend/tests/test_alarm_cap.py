from datetime import datetime, timedelta

import numpy as np

from app.db import SessionLocal, now
from app.models import Alarm, AlarmLog, Camera
from app.services.alerts import AlertService
from app.services.fall_logic import FallEvent
from app.services.tracker import Track
from app.services.ws_manager import WSManager


def test_alarm_storm_cap(client):
    with SessionLocal() as db:
        camera = db.query(Camera).first()
        for index in range(5):
            db.add(
                Alarm(
                    alarm_no=f"FCAP{datetime.now():%H%M%S}{index}",
                    camera_id=camera.id,
                    track_id=index,
                    zone="地面活动区",
                    level=1,
                    status="PENDING",
                    score=0.9,
                    detected_at=now() - timedelta(minutes=5),
                    snapshot_path="",
                    bbox_json="[]",
                    features_json="{}",
                )
            )
        db.commit()
        active_before = (
            db.query(Alarm)
            .filter(
                Alarm.camera_id == camera.id,
                Alarm.status.in_(("PENDING", "ACCEPTED", "ARRIVED")),
            )
            .count()
        )
        assert active_before >= 5

        service = AlertService(WSManager())
        service.handle_fall(
            camera_id=camera.id,
            camera_name=camera.name,
            track=Track(id=99, bbox=(10, 10, 80, 180), last_t=0.0, conf=0.9),
            event=FallEvent(
                track_id=99,
                score=0.98,
                zone_name="地面活动区",
                zone_risk=0.95,
                features={"bbox": [10, 10, 80, 180]},
            ),
            frame=np.zeros((120, 120, 3), dtype=np.uint8),
        )
        active_after = (
            db.query(Alarm)
            .filter(
                Alarm.camera_id == camera.id,
                Alarm.status.in_(("PENDING", "ACCEPTED", "ARRIVED")),
            )
            .count()
        )
    assert active_after == active_before

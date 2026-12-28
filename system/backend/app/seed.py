from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import DEFAULT_RUNTIME_CONFIG
from .models import Camera, Elder, ModelVersion, Setting, User
from .security import hash_password

DEFAULT_ZONES = [
    {
        "name": "床位区",
        "risk": 0.2,
        "points": [[30, 300], [310, 300], [310, 525], [30, 525]],
    },
    {
        "name": "地面活动区",
        "risk": 0.95,
        "points": [[310, 355], [955, 355], [955, 530], [310, 530]],
    },
]


def seed_if_empty(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return

    db.add_all(
        [
            User(
                username="admin",
                password_hash=hash_password("admin123"),
                display_name="系统管理员",
                role="admin",
            ),
            User(
                username="nurse",
                password_hash=hash_password("nurse123"),
                display_name="夜班护理员",
                role="nurse",
            ),
        ]
    )

    camera = Camera(
        name="301 房间",
        location="3 号楼 · 301",
        source="demo",
        enabled=True,
        status="starting",
        zones_json=json.dumps(DEFAULT_ZONES, ensure_ascii=False),
    )
    corridor = Camera(
        name="二楼东走廊",
        location="2 号楼 · 东侧",
        source="demo",
        enabled=False,
        status="offline",
        zones_json=json.dumps(
            [{"name": "走廊", "risk": 0.9, "points": [[0, 250], [960, 250], [960, 540], [0, 540]]}],
            ensure_ascii=False,
        ),
    )
    db.add_all([camera, corridor])
    db.flush()

    db.add_all(
        [
            Elder(
                name="张桂兰",
                bed="301-1",
                care_level=1,
                camera_id=camera.id,
                emergency_contact="张建国 138****2210",
                notes="行动不便，夜间需重点巡视",
            ),
            Elder(
                name="李国强",
                bed="301-2",
                care_level=2,
                camera_id=camera.id,
                emergency_contact="李敏 139****8806",
                notes="高血压，可自主活动",
            ),
        ]
    )

    for key, value in DEFAULT_RUNTIME_CONFIG.items():
        db.add(Setting(key=key, value=str(value)))

    db.add(
        ModelVersion(
            name="YOLOv8n · fall/non-fall v1",
            path="weights/fall_v1.pt",
            note="2 类跌倒/非跌倒模型，真实数据训练；测试集指标见 training/runs/.../REPORT.md",
            active=True,
        )
    )
    db.commit()

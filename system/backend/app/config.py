from __future__ import annotations

import os
from pathlib import Path

SYSTEM_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("FALL_DATA_DIR", SYSTEM_DIR / "data"))
EVIDENCE_DIR = DATA_DIR / "evidence"


class Settings:
    app_name = "颐安 · 养老院跌倒检测与护理预警系统"
    version = "1.0.0"

    database_url = os.getenv(
        "DATABASE_URL", f"sqlite:///{(DATA_DIR / 'fall_guard.db').as_posix()}"
    )
    secret_key = os.getenv("SECRET_KEY", "fall-guard-dev-secret-change-in-production")
    token_ttl_seconds = int(os.getenv("TOKEN_TTL_SECONDS", "43200"))

    demo_mode = os.getenv("DEMO_MODE", "1") == "1"
    start_workers = os.getenv("FALL_START_WORKERS", "1") == "1"
    _trained = SYSTEM_DIR / "backend" / "weights" / "fall_v1.pt"
    yolo_model = os.getenv("YOLO_MODEL", "weights/fall_v1.pt" if _trained.exists() else "yolov8n.pt")
    yolo_conf = float(os.getenv("YOLO_CONF", "0.35"))
    yolo_imgsz = int(os.getenv("YOLO_IMGSZ", "640"))
    yolo_device = os.getenv("YOLO_DEVICE", "cpu")

    target_fps = float(os.getenv("TARGET_FPS", "8"))
    jpeg_quality = int(os.getenv("JPEG_QUALITY", "82"))
    frontend_dist = SYSTEM_DIR / "frontend" / "dist"

    cors_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_RUNTIME_CONFIG = {
    "score_confirm": 0.72,
    "score_suspect": 0.52,
    "drop_speed": 1.05,
    "drop_ratio": 0.26,
    "lying_seconds": 0.9,
    "angle_gate": 45.0,
    "angle_lying": 52.0,
    "cooldown_seconds": 15.0,
    "dedupe_seconds": 60.0,
    "max_pending_per_camera": 5.0,
    "target_fps": float(os.getenv("TARGET_FPS", "8")),
    "night_start": 22,
    "night_end": 6,
}

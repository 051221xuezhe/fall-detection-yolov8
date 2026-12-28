from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Camera, User
from ..schemas import SettingsOut, SettingsPayload
from ..security import get_current_user, require_admin
from ..services.runtime import load_config, update_config
from ..state import camera_manager

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _payload(db: Session) -> SettingsOut:
    return SettingsOut(
        values={key: float(value) for key, value in load_config(db).items()},
        cameras=db.scalar(select(func.count(Camera.id))) or 0,
        running=len(camera_manager.running_ids()),
        model=settings.yolo_model,
        demo_mode=settings.demo_mode,
        version=settings.version,
    )


@router.get("", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _payload(db)


@router.put("", response_model=SettingsOut)
def put_settings(
    payload: SettingsPayload,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    update_config(db, payload.values)
    return _payload(db)

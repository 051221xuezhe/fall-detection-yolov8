from __future__ import annotations

import asyncio
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Alarm, Camera, User
from ..schemas import CameraCreate, CameraUpdate
from ..security import get_current_user, get_query_user, require_admin
from ..serializers import camera_dict
from ..state import camera_manager

router = APIRouter(prefix="/api/cameras", tags=["cameras"])

_offline_cache: dict[int, bytes] = {}


def offline_jpeg(camera_id: int) -> bytes:
    if camera_id in _offline_cache:
        return _offline_cache[camera_id]
    image = Image.new("RGB", (960, 540), (18, 22, 30))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 960, 64), fill=(10, 14, 20))
    draw.text((20, 22), f"CAM {camera_id:02d}  |  NO SIGNAL", fill=(180, 190, 205))
    draw.text((360, 260), "CAMERA OFFLINE", fill=(190, 80, 80))
    draw.text((330, 292), "check the RTSP source or start detection", fill=(140, 150, 165))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    data = buffer.getvalue()
    _offline_cache[camera_id] = data
    return data


@router.get("")
def list_cameras(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cameras = db.scalars(select(Camera).order_by(Camera.id)).all()
    return [camera_dict(camera, camera_manager) for camera in cameras]


@router.post("")
def create_camera(
    payload: CameraCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = Camera(
        name=payload.name.strip(),
        location=payload.location.strip(),
        source=payload.source.strip() or "demo",
        enabled=payload.enabled,
        status="starting" if payload.enabled else "offline",
        zones_json=json.dumps(
            [zone.model_dump() for zone in payload.zones] if payload.zones else [],
            ensure_ascii=False,
        ),
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    if camera.enabled:
        camera_manager.restart(camera.id)
    return camera_dict(camera, camera_manager)


@router.put("/{camera_id}")
def update_camera(
    camera_id: int,
    payload: CameraUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")
    if payload.name is not None:
        camera.name = payload.name.strip()
    if payload.location is not None:
        camera.location = payload.location.strip()
    if payload.source is not None:
        camera.source = payload.source.strip() or "demo"
    if payload.enabled is not None:
        camera.enabled = payload.enabled
    if payload.zones is not None:
        camera.zones_json = json.dumps([zone.model_dump() for zone in payload.zones], ensure_ascii=False)
    db.commit()
    camera_manager.restart(camera.id)
    db.refresh(camera)
    return camera_dict(camera, camera_manager)


@router.delete("/{camera_id}")
def delete_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")
    alarm_count = db.scalar(select(Alarm.id).where(Alarm.camera_id == camera_id).limit(1))
    if alarm_count:
        camera.enabled = False
        db.commit()
        camera_manager.stop_camera(camera_id)
        return {"ok": True, "message": "该摄像头已有告警记录，已停用而未删除"}
    camera_manager.stop_camera(camera_id)
    db.delete(camera)
    db.commit()
    return {"ok": True}


@router.post("/{camera_id}/start")
def start_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")
    camera.enabled = True
    db.commit()
    camera_manager.restart(camera.id)
    db.refresh(camera)
    return camera_dict(camera, camera_manager)


@router.post("/{camera_id}/stop")
def stop_camera(
    camera_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")
    camera.enabled = False
    camera.status = "offline"
    db.commit()
    camera_manager.stop_camera(camera_id)
    db.refresh(camera)
    return camera_dict(camera, camera_manager)


@router.get("/{camera_id}/snapshot")
def snapshot(
    camera_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_query_user),
):
    if db.get(Camera, camera_id) is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")
    data = camera_manager.latest_jpeg(camera_id)
    return Response(content=data or offline_jpeg(camera_id), media_type="image/jpeg")


@router.get("/{camera_id}/stream")
async def stream(
    camera_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_query_user),
):
    if db.get(Camera, camera_id) is None:
        raise HTTPException(status_code=404, detail="摄像头不存在")

    async def generate():
        while True:
            data = camera_manager.latest_jpeg(camera_id) or offline_jpeg(camera_id)
            yield (
                b"--frame\r\nContent-Type: image/jpeg\r\n"
                + f"Content-Length: {len(data)}\r\n\r\n".encode()
                + data
                + b"\r\n"
            )
            await asyncio.sleep(0.1)

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )

from __future__ import annotations

import threading

from ..db import SessionLocal
from ..models import Camera
from .alerts import AlertService
from .detector import YoloDetector
from .pipeline import CameraWorker


class CameraManager:
    def __init__(self, alerts: AlertService) -> None:
        self.alerts = alerts
        self._workers: dict[int, CameraWorker] = {}
        self._lock = threading.RLock()
        self._yolo: YoloDetector | None = None
        self._yolo_error: str | None = None

    def get(self, camera_id: int) -> CameraWorker | None:
        with self._lock:
            return self._workers.get(camera_id)

    def running_ids(self) -> list[int]:
        with self._lock:
            return [camera_id for camera_id, worker in self._workers.items() if worker.is_alive()]

    def latest_jpeg(self, camera_id: int) -> bytes:
        worker = self.get(camera_id)
        return worker.latest_jpeg() if worker else b""

    def _get_detector(self) -> YoloDetector:
        if self._yolo is not None:
            return self._yolo
        if self._yolo_error:
            raise RuntimeError(self._yolo_error)
        try:
            self._yolo = YoloDetector()
        except Exception as exc:
            self._yolo_error = f"YOLOv8 模型加载失败：{exc}"
            raise RuntimeError(self._yolo_error) from exc
        return self._yolo

    def start_camera(self, camera: Camera) -> None:
        self.stop_camera(camera.id)
        if not camera.enabled:
            return
        detector = None
        if camera.source != "demo":
            detector = self._get_detector()
        worker = CameraWorker(
            camera_id=camera.id,
            camera_name=camera.name,
            source=camera.source,
            zones=camera.zones,
            alert_cb=self.alerts.handle_fall,
            detector=detector,
        )
        with self._lock:
            self._workers[camera.id] = worker
        worker.start()

    def stop_camera(self, camera_id: int) -> None:
        with self._lock:
            worker = self._workers.pop(camera_id, None)
        if worker is not None:
            worker.stop()
            worker.join(timeout=2.0)

    def stop_all(self) -> None:
        for camera_id in list(self._workers):
            self.stop_camera(camera_id)

    def restart(self, camera_id: int) -> None:
        with SessionLocal() as db:
            camera = db.get(Camera, camera_id)
            if camera is None:
                self.stop_camera(camera_id)
                return
            try:
                self.start_camera(camera)
                camera.status = "running" if camera.enabled else "offline"
                camera.last_error = None
            except Exception as exc:
                camera.status = "error"
                camera.last_error = str(exc)
            db.commit()

    def start_all(self, db) -> None:
        cameras = db.query(Camera).filter(Camera.enabled.is_(True)).all()
        for camera in cameras:
            try:
                self.start_camera(camera)
                camera.status = "running"
                camera.last_error = None
            except Exception as exc:
                camera.status = "error"
                camera.last_error = str(exc)
        db.commit()

from __future__ import annotations

import threading

import numpy as np

from ..config import settings
from .tracker import Detection, iou


class YoloDetector:
    """YOLOv8 detector. Works with the COCO person model as well as a custom
    posture model (`fall / stand / sit / lie / bend`)."""

    def __init__(self, model_path: str | None = None) -> None:
        from ultralytics import YOLO

        self.model_path = model_path or settings.yolo_model
        self.model = YOLO(self.model_path)
        self.lock = threading.Lock()

        raw_names = self.model.names
        if isinstance(raw_names, dict):
            self.names = {int(key): str(value) for key, value in raw_names.items()}
        else:
            self.names = {index: str(value) for index, value in enumerate(raw_names)}
        values = set(self.names.values())
        if "person" in values and len(values) > 10:
            self.classes = [index for index, name in self.names.items() if name == "person"]
        else:
            self.classes = None

    def detect(self, frame: np.ndarray, t: float) -> list[Detection]:
        with self.lock:
            results = self.model.predict(
                frame,
                conf=settings.yolo_conf,
                imgsz=settings.yolo_imgsz,
                device=settings.yolo_device,
                classes=self.classes,
                verbose=False,
            )
        detections: list[Detection] = []
        if not results:
            return detections
        boxes = results[0].boxes
        if boxes is None:
            return detections
        xyxy = boxes.xyxy.cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        classes = boxes.cls.cpu().numpy() if boxes.cls is not None else np.zeros(len(conf))
        for coords, score, class_id in zip(xyxy, conf, classes):
            x1, y1, x2, y2 = (float(v) for v in coords[:4])
            if x2 - x1 < 12 or y2 - y1 < 24:
                continue
            cls_name = self.names.get(int(class_id), "person")
            detections.append(
                Detection(bbox=(x1, y1, x2, y2), conf=float(score), cls=cls_name)
            )
        return _dedupe(detections)


def _dedupe(detections: list[Detection], threshold: float = 0.55) -> list[Detection]:
    """Remove overlapping duplicate boxes, preferring the `fall` class.

    A 2-class fall/non-fall model can output both classes for the same person.
    Keeping both would create two tracks and duplicate alarms.
    """
    ordered = sorted(
        detections,
        key=lambda item: (item.cls in ("fall", "fallen"), item.conf),
        reverse=True,
    )
    kept: list[Detection] = []
    for detection in ordered:
        if all(iou(detection.bbox, other.bbox) < threshold for other in kept):
            kept.append(detection)
    return kept

from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from ..config import settings
from .demo_scene import DemoScene
from .fall_logic import FallStateMachine
from .runtime import get_config
from .tracker import IoUTracker
from .zones import zone_for

COLORS = {
    "NORMAL": (86, 200, 126),
    "CANDIDATE": (60, 200, 240),
    "SUSPECT": (50, 160, 250),
    "CONFIRMED": (70, 70, 235),
    "REJECTED": (150, 150, 150),
}


class CameraWorker(threading.Thread):
    def __init__(
        self,
        camera_id: int,
        camera_name: str,
        source: str,
        zones: list[dict],
        alert_cb,
        detector=None,
    ) -> None:
        super().__init__(daemon=True, name=f"camera-{camera_id}")
        self.camera_id = camera_id
        self.camera_name = camera_name
        self.source = source
        self.zones = zones or []
        self.alert_cb = alert_cb
        self.detector = detector

        self.stop_event = threading.Event()
        self.tracker = IoUTracker()
        self.logic = FallStateMachine()
        self._lock = threading.Lock()
        self._latest_jpeg = b""
        self._latest_at = 0.0
        self.fps = 0.0
        self.last_error: str | None = None
        self.status = "starting"
        self._frame_count = 0
        self._fps_started = time.perf_counter()

    @property
    def frame_age(self) -> float | None:
        if not self._latest_at:
            return None
        return round(time.time() - self._latest_at, 2)

    def latest_jpeg(self) -> bytes:
        with self._lock:
            return self._latest_jpeg

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        try:
            self.status = "running"
            if self.source == "demo":
                self._run_demo()
            else:
                self._run_stream()
        except Exception as exc:  # keep the worker failure visible in the UI
            self.last_error = f"{type(exc).__name__}: {exc}"
            self.status = "error"
        finally:
            self.status = "stopped"

    def _run_demo(self) -> None:
        scene = DemoScene()
        started = time.perf_counter()
        next_at = started
        while not self.stop_event.is_set():
            t = time.perf_counter() - started
            frame, detections = scene.step(t)
            self._process(frame, detections, t)
            interval = 1.0 / max(1.0, get_config()["target_fps"])
            next_at += interval
            delay = next_at - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                next_at = time.perf_counter()

    def _run_stream(self) -> None:
        source = int(self.source) if self.source.isdigit() else self.source
        capture = cv2.VideoCapture(source)
        if not capture.isOpened():
            raise RuntimeError(f"无法打开视频源：{self.source}")
        started = time.perf_counter()
        next_at = started
        is_file = not str(self.source).lower().startswith(("rtsp", "http", "0"))
        while not self.stop_event.is_set():
            ok, frame = capture.read()
            if not ok:
                if is_file:
                    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                time.sleep(1.0)
                capture.release()
                capture = cv2.VideoCapture(source)
                if not capture.isOpened():
                    time.sleep(1.0)
                continue
            t = time.perf_counter() - started
            detections = self.detector.detect(frame, t) if self.detector else []
            self._process(frame, detections, t)
            interval = 1.0 / max(1.0, get_config()["target_fps"])
            next_at += interval
            delay = next_at - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                next_at = time.perf_counter()
        capture.release()

    def _process(self, frame: np.ndarray, detections: list, t: float) -> None:
        height, width = frame.shape[:2]
        tracks = self.tracker.update(detections, t, width, height)

        events = []
        for track in tracks:
            zone = zone_for(track.bbox, self.zones, width, height)
            event = self.logic.update(track, t, width, height, zone)
            if event is not None:
                events.append((track, event))

        annotated = self._annotate(frame, tracks)
        for track, event in events:
            self.alert_cb(self.camera_id, self.camera_name, track, event, annotated.copy())

        ok, buffer = cv2.imencode(
            ".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), settings.jpeg_quality]
        )
        if ok:
            with self._lock:
                self._latest_jpeg = buffer.tobytes()
                self._latest_at = time.time()

        self._frame_count += 1
        elapsed = time.perf_counter() - self._fps_started
        if elapsed >= 1.0:
            self.fps = self._frame_count / elapsed
            self._frame_count = 0
            self._fps_started = time.perf_counter()

    def _annotate(self, frame: np.ndarray, tracks: list) -> np.ndarray:
        output = frame.copy()
        overlay = output.copy()
        for index, zone in enumerate(self.zones):
            points = np.array(zone.get("points") or [], dtype=np.int32)
            if len(points) < 3:
                continue
            risk = float(zone.get("risk", 0.5))
            color = (70, 90, 220) if risk >= 0.85 else (80, 180, 120)
            cv2.fillPoly(overlay, [points], color)
            cv2.polylines(output, [points], True, color, 1, cv2.LINE_AA)
            cv2.putText(
                output,
                f"Z{index + 1} risk {risk:.1f}",
                tuple(points[0] + np.array([6, 18])),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                color,
                1,
                cv2.LINE_AA,
            )
        cv2.addWeighted(overlay, 0.09, output, 0.91, 0, output)

        for track in tracks:
            x1, y1, x2, y2 = [int(v) for v in track.bbox]
            color = COLORS.get(track.state, (200, 200, 200))
            thickness = 3 if track.state == "CONFIRMED" else 2
            cv2.rectangle(output, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
            label = f"ID {track.id}  {track.conf:.2f}"
            cv2.rectangle(output, (x1, max(0, y1 - 24)), (x1 + 150, y1), color, -1)
            cv2.putText(
                output,
                label,
                (x1 + 6, max(14, y1 - 7)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.46,
                (20, 24, 32),
                1,
                cv2.LINE_AA,
            )
            if track.state != "NORMAL":
                cv2.putText(
                    output,
                    f"{track.state}  S={track.score:.2f}",
                    (x1, min(output.shape[0] - 8, y2 + 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    color,
                    2,
                    cv2.LINE_AA,
                )

        cv2.rectangle(output, (0, 0), (output.shape[1], 64), (18, 22, 30), -1)
        cv2.putText(
            output,
            f"AI FALL DETECTION  |  CAM {self.camera_id:02d}",
            (18, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            (235, 240, 248),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            output,
            f"{'DEMO SOURCE' if self.source == 'demo' else self.source[:48]}  |  {self.fps:4.1f} FPS  |  tracks {len(tracks)}",
            (18, 52),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (150, 165, 185),
            1,
            cv2.LINE_AA,
        )
        return output

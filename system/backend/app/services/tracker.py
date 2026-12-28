from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Detection:
    bbox: tuple[float, float, float, float]
    conf: float
    cls: str = "person"
    keypoints: dict[str, tuple[float, float]] | None = None


@dataclass
class Snapshot:
    t: float
    bbox: tuple[float, float, float, float]
    conf: float
    theta: float
    aspect: float
    cx: float
    cy: float
    w: float
    h: float


@dataclass
class Track:
    id: int
    bbox: tuple[float, float, float, float]
    last_t: float
    conf: float
    history: deque[Snapshot] = field(default_factory=lambda: deque(maxlen=180))
    state: str = "NORMAL"
    candidate_since: float | None = None
    lying_since: float | None = None
    standing_since: float | None = None
    last_event: float = -1e9
    peak_speed: float = 0.0
    score: float = 0.0
    zone_name: str = "公共区域"
    zone_risk: float = 0.8

    def push(self, snapshot: Snapshot) -> None:
        self.history.append(snapshot)
        self.bbox = snapshot.bbox
        self.conf = snapshot.conf
        self.last_t = snapshot.t


def iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)
    inter = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def torso_angle(det: Detection, width: float, height: float) -> float:
    points = det.keypoints or {}
    names = ("left_shoulder", "right_shoulder", "left_hip", "right_hip")
    if all(name in points for name in names):
        sx = (points["left_shoulder"][0] + points["right_shoulder"][0]) / 2
        sy = (points["left_shoulder"][1] + points["right_shoulder"][1]) / 2
        hx = (points["left_hip"][0] + points["right_hip"][0]) / 2
        hy = (points["left_hip"][1] + points["right_hip"][1]) / 2
        dx = abs(sx - hx)
        dy = abs(sy - hy)
        return math.degrees(math.atan2(dx, dy + 1e-6))
    x1, y1, x2, y2 = det.bbox
    box_w = max(1.0, x2 - x1)
    box_h = max(1.0, y2 - y1)
    return math.degrees(math.atan2(box_w, box_h))


class IoUTracker:
    """A compact IoU tracker. It keeps the interface needed by the fall logic,
    so ByteTrack can be dropped in later without touching the state machine."""

    def __init__(self, iou_threshold: float = 0.25, max_age: float = 1.5) -> None:
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.tracks: dict[int, Track] = {}
        self._next_id = 1

    def update(
        self,
        detections: list[Detection],
        t: float,
        frame_width: int,
        frame_height: int,
    ) -> list[Track]:
        pairs: list[tuple[float, int, int]] = []
        track_ids = list(self.tracks)
        for det_index, det in enumerate(detections):
            for track_id in track_ids:
                score = iou(det.bbox, self.tracks[track_id].bbox)
                if score >= self.iou_threshold:
                    pairs.append((score, det_index, track_id))
        pairs.sort(reverse=True)

        used_dets: set[int] = set()
        used_tracks: set[int] = set()
        for _, det_index, track_id in pairs:
            if det_index in used_dets or track_id in used_tracks:
                continue
            used_dets.add(det_index)
            used_tracks.add(track_id)
            self.tracks[track_id].push(self._snapshot(detections[det_index], t))

        for det_index, det in enumerate(detections):
            if det_index in used_dets:
                continue
            track = Track(
                id=self._next_id,
                bbox=det.bbox,
                last_t=t,
                conf=det.conf,
            )
            track.push(self._snapshot(det, t))
            self.tracks[track.id] = track
            self._next_id += 1
            used_tracks.add(track.id)

        for track_id in list(self.tracks):
            if t - self.tracks[track_id].last_t > self.max_age:
                del self.tracks[track_id]

        return [self.tracks[track_id] for track_id in sorted(self.tracks) if track_id in used_tracks]

    def _snapshot(self, det: Detection, t: float) -> Snapshot:
        x1, y1, x2, y2 = det.bbox
        box_w = max(1.0, x2 - x1)
        box_h = max(1.0, y2 - y1)
        return Snapshot(
            t=t,
            bbox=det.bbox,
            conf=det.conf,
            theta=torso_angle(det, box_w, box_h),
            aspect=box_w / box_h,
            cx=(x1 + x2) / 2,
            cy=(y1 + y2) / 2,
            w=box_w,
            h=box_h,
        )

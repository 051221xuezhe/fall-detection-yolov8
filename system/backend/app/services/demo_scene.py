from __future__ import annotations

import math
import time

import cv2
import numpy as np

from .tracker import Detection

W, H = 960, 540
FLOOR = 390
PERIOD = 40.0


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _draw_person(
    frame: np.ndarray,
    cx: float,
    cy: float,
    angle: float,
    scale: float = 1.0,
    color: tuple[int, int, int] = (196, 150, 96),
) -> tuple[float, float, float, float]:
    length = 96 * scale
    width = 44 * scale
    theta = math.radians(angle)
    direction = np.array([math.sin(theta), -math.cos(theta)])
    perp = np.array([math.cos(theta), math.sin(theta)])
    center = np.array([cx, cy])

    torso = cv2.boxPoints(((cx, cy), (width, length), angle)).astype(np.int32)
    cv2.fillPoly(frame, [torso], color)

    head_center = center + direction * (length / 2 + 17 * scale)
    head_radius = int(15 * scale)
    cv2.circle(frame, tuple(head_center.astype(int)), head_radius, (152, 190, 228), -1, cv2.LINE_AA)
    cv2.ellipse(
        frame,
        tuple(head_center.astype(int)),
        (head_radius, head_radius),
        0,
        180,
        360,
        (58, 62, 70),
        -1,
        cv2.LINE_AA,
    )

    hip = center - direction * (length / 2 - 4 * scale)
    points = [torso]
    for side in (-1, 1):
        knee = hip + perp * side * 10 * scale - direction * 26 * scale
        foot = knee - direction * 22 * scale + perp * side * 3 * scale
        cv2.line(frame, tuple(hip.astype(int)), tuple(knee.astype(int)), (72, 86, 118), max(6, int(10 * scale)), cv2.LINE_AA)
        cv2.line(frame, tuple(knee.astype(int)), tuple(foot.astype(int)), (72, 86, 118), max(5, int(9 * scale)), cv2.LINE_AA)
        points.append(np.array([knee, foot]))

    shoulder = center + direction * (length * 0.26)
    for side in (-1, 1):
        elbow = shoulder + perp * side * 28 * scale - direction * 6 * scale
        hand = elbow + perp * side * 12 * scale - direction * 18 * scale
        cv2.line(frame, tuple(shoulder.astype(int)), tuple(elbow.astype(int)), color, max(5, int(8 * scale)), cv2.LINE_AA)
        cv2.line(frame, tuple(elbow.astype(int)), tuple(hand.astype(int)), (152, 190, 228), max(4, int(7 * scale)), cv2.LINE_AA)
        points.append(np.array([elbow, hand]))

    all_points = np.vstack([torso] + [p.reshape(-1, 2) for p in points[1:]])
    head_box = np.array(
        [
            [head_center[0] - head_radius, head_center[1] - head_radius],
            [head_center[0] + head_radius, head_center[1] + head_radius],
        ]
    )
    all_points = np.vstack([all_points, head_box])
    x1, y1 = all_points.min(axis=0) - 6
    x2, y2 = all_points.max(axis=0) + 6
    return float(x1), float(y1), float(x2), float(y2)


class DemoScene:
    """A deterministic synthetic room used when no camera/model is available.
    It makes the full pipeline demonstrable on any laptop without a GPU."""

    def __init__(self, width: int = W, height: int = H) -> None:
        self.width = width
        self.height = height
        self._background = self._make_background()

    def _make_background(self) -> np.ndarray:
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        for y in range(self.height):
            if y < FLOOR:
                ratio = y / FLOOR
                color = (
                    int(30 + 14 * ratio),
                    int(34 + 16 * ratio),
                    int(44 + 18 * ratio),
                )
            else:
                ratio = (y - FLOOR) / (self.height - FLOOR)
                color = (
                    int(49 + 10 * ratio),
                    int(58 + 8 * ratio),
                    int(70 + 6 * ratio),
                )
            cv2.line(frame, (0, y), (self.width, y), color, 1)
        for x in range(0, self.width, 80):
            cv2.line(frame, (x, FLOOR), (x - 130, self.height), (38, 46, 58), 1, cv2.LINE_AA)
        cv2.line(frame, (0, FLOOR), (self.width, FLOOR), (78, 88, 102), 3, cv2.LINE_AA)

        # bed
        cv2.rectangle(frame, (28, 330), (312, 518), (52, 64, 84), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (28, 318), (312, 340), (86, 100, 124), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (40, 344), (300, 500), (176, 190, 208), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (52, 352), (170, 404), (208, 216, 228), -1, cv2.LINE_AA)
        cv2.line(frame, (40, 430), (300, 430), (158, 174, 194), 2, cv2.LINE_AA)
        cv2.rectangle(frame, (36, 500), (304, 514), (70, 84, 106), -1, cv2.LINE_AA)

        # nightstand and lamp
        cv2.rectangle(frame, (326, 372), (392, 482), (76, 88, 108), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (326, 360), (392, 376), (110, 122, 140), -1, cv2.LINE_AA)
        cv2.circle(frame, (360, 334), 18, (120, 190, 220), -1, cv2.LINE_AA)
        cv2.line(frame, (360, 352), (360, 372), (110, 122, 140), 3)

        # window with night sky
        cv2.rectangle(frame, (700, 70), (860, 230), (86, 96, 112), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (710, 80), (850, 220), (58, 40, 26), -1, cv2.LINE_AA)
        cv2.circle(frame, (800, 120), 20, (190, 200, 214), -1, cv2.LINE_AA)
        cv2.line(frame, (780, 80), (780, 220), (86, 96, 112), 4)
        cv2.line(frame, (710, 150), (850, 150), (86, 96, 112), 4)

        # door
        cv2.rectangle(frame, (888, 120), (954, 388), (66, 78, 96), -1, cv2.LINE_AA)
        cv2.rectangle(frame, (896, 128), (946, 380), (44, 54, 70), -1, cv2.LINE_AA)
        cv2.circle(frame, (906, 300), 3, (160, 170, 184), -1)

        cv2.putText(frame, "301  DEMO VIEW", (24, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (150, 162, 180), 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            "SYNTHETIC SCENE - NOT A REAL CAMERA",
            (24, 58),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (110, 122, 140),
            1,
            cv2.LINE_AA,
        )
        return frame

    def step(self, t: float) -> tuple[np.ndarray, list[Detection]]:
        frame = self._background.copy()
        phase = t % PERIOD
        detections: list[Detection] = []

        # A resident resting in bed is always present: the rule engine must not
        # alarm on a lying posture inside the bed ROI.
        bed_bbox = _draw_person(frame, 172, 410, 88, 0.70, (150, 158, 176))
        detections.append(Detection(bbox=bed_bbox, conf=0.86, cls="person"))

        cycle = int(t // PERIOD)
        fall_duration = 0.55 + 0.04 * math.sin(cycle * 1.7)
        fall_start = 6.2
        fall_end = fall_start + fall_duration
        rise_start = 20.0
        rise_end = rise_start + 0.7

        visible = True
        cx, cy, angle = 600.0, 286.0, 0.0
        if phase < 3.0:
            cx = 360 + (600 - 360) * (phase / 3.0)
        elif phase < fall_start:
            cx = 600
        elif phase < fall_end:
            q = _ease((phase - fall_start) / fall_duration)
            cx = 600 + 30 * q
            cy = 286 + 154 * q
            angle = 88 * q
        elif phase < rise_start:
            cx = 630 + math.sin((phase - fall_end) * 1.2) * 2
            cy = 440
            angle = 88
        elif phase < rise_end:
            q = _ease((phase - rise_start) / 0.7)
            cx = 630 - 30 * q
            cy = 440 - 154 * q
            angle = 88 * (1 - q)
        elif phase < 24.5:
            cx = 600 - (600 - 330) * ((phase - rise_end) / (24.5 - rise_end))
        else:
            visible = False

        if visible:
            shadow_y = int(min(500, cy + 78))
            cv2.ellipse(frame, (int(cx), shadow_y), (46, 10), 0, 0, 360, (36, 44, 56), -1, cv2.LINE_AA)
            bbox = _draw_person(frame, cx, cy, angle, 1.0)
            detections.append(Detection(bbox=bbox, conf=0.93, cls="person"))

        cv2.putText(
            frame,
            time.strftime("%Y-%m-%d %H:%M:%S"),
            (self.width - 250, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (150, 162, 180),
            1,
            cv2.LINE_AA,
        )
        cv2.circle(frame, (self.width - 24, 32), 5, (80, 200, 120), -1, cv2.LINE_AA)
        return frame, detections

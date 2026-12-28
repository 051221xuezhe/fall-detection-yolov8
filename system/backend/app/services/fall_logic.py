from __future__ import annotations

from dataclasses import dataclass

from .runtime import get_config
from .tracker import Track


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class FallEvent:
    track_id: int
    score: float
    zone_name: str
    zone_risk: float
    features: dict


class FallStateMachine:
    """Short-term trajectory rule engine.

    NORMAL -> CANDIDATE -> SUSPECT -> CONFIRMED
    A person who stands up again is moved back to NORMAL/REJECTED.
    """

    def update(
        self,
        track: Track,
        t: float,
        frame_width: int,
        frame_height: int,
        zone: dict,
    ) -> FallEvent | None:
        cfg = get_config()
        track.zone_name = zone["name"]
        track.zone_risk = zone["risk"]

        recent = [s for s in track.history if t - s.t <= 2.5]
        if len(recent) < 3:
            return None
        current = recent[-1]
        height_ref = max(s.h for s in recent) or 1.0
        baseline_cy = min(s.cy for s in recent)
        drop = (current.cy - baseline_cy) / height_ref

        speed = 0.0
        for previous, nxt in zip(recent, recent[1:]):
            dt = max(1e-3, nxt.t - previous.t)
            speed = max(speed, (nxt.cy - previous.cy) / dt / height_ref)

        aspect = current.aspect
        theta = current.theta
        is_lying = aspect >= 1.1 and theta >= cfg["angle_lying"]
        if speed > track.peak_speed:
            track.peak_speed = speed

        if is_lying:
            if track.lying_since is None:
                track.lying_since = t
        else:
            track.lying_since = None
        lying_seconds = 0.0 if track.lying_since is None else t - track.lying_since

        a = _clamp((aspect - 0.8) / 0.6)
        v = _clamp(max(speed, track.peak_speed) / 2.2)
        d = _clamp(lying_seconds / 1.0)
        z = _clamp(zone["risk"])
        score = 0.30 * a + 0.25 * v + 0.25 * d + 0.20 * z
        if theta < cfg["angle_gate"]:
            score = 0.0
        track.score = round(score, 3)

        features = {
            "aspect": round(aspect, 3),
            "theta": round(theta, 1),
            "drop": round(drop, 3),
            "speed": round(speed, 3),
            "lying_seconds": round(lying_seconds, 2),
            "score": track.score,
            "zone": zone["name"],
            "risk": round(zone["risk"], 2),
            "bbox": [round(v, 1) for v in current.bbox],
        }

        if track.state == "CONFIRMED":
            if not is_lying and theta < 45:
                if track.standing_since is None:
                    track.standing_since = t
                if t - track.standing_since >= 1.5:
                    track.state = "NORMAL"
                    track.standing_since = None
                    track.score = 0.0
            else:
                track.standing_since = None
            return None

        if not is_lying and theta < 45:
            track.state = "NORMAL"
            track.candidate_since = None
            track.standing_since = None
            track.peak_speed = 0.0
            return None

        if track.state == "NORMAL" and (speed >= cfg["drop_speed"] or drop >= cfg["drop_ratio"]):
            track.state = "CANDIDATE"
            track.candidate_since = t

        if is_lying and track.state in ("CANDIDATE", "SUSPECT"):
            track.state = "SUSPECT"

        if track.state != "SUSPECT":
            return None
        if lying_seconds < cfg["lying_seconds"]:
            return None
        if zone["risk"] <= 0.35:
            track.state = "REJECTED"
            return None
        if score < cfg["score_confirm"]:
            return None
        if t - track.last_event < cfg["cooldown_seconds"]:
            return None

        track.state = "CONFIRMED"
        track.last_event = t
        track.standing_since = None
        return FallEvent(
            track_id=track.id,
            score=round(score, 3),
            zone_name=zone["name"],
            zone_risk=zone["risk"],
            features=features,
        )

from app.services.fall_logic import FallStateMachine
from app.services.tracker import Snapshot, Track


def make_track(track_id: int = 1) -> Track:
    return Track(id=track_id, bbox=(565.0, 190.0, 635.0, 380.0), last_t=0.0, conf=0.9)


def add(track: Track, t: float, bbox, theta: float) -> None:
    x1, y1, x2, y2 = bbox
    width = max(1.0, x2 - x1)
    height = max(1.0, y2 - y1)
    track.history.append(
        Snapshot(
            t=t,
            bbox=bbox,
            conf=0.9,
            theta=theta,
            aspect=width / height,
            cx=(x1 + x2) / 2,
            cy=(y1 + y2) / 2,
            w=width,
            h=height,
        )
    )
    track.bbox = bbox
    track.last_t = t


def run_fall(logic: FallStateMachine, track: Track, zone_risk: float = 0.95):
    event = None
    zone = {"name": "地面活动区", "risk": zone_risk}
    for step in range(31):
        t = step * 0.1
        add(track, t, (565.0, 190.0, 635.0, 380.0), 21.0)
        logic.update(track, t, 960, 540, zone)
    for step in range(12):
        t = 3.1 + step * 0.05
        q = step / 11
        x1 = 565 - 45 * q
        x2 = 635 + 105 * q
        y1 = 190 + 210 * q
        y2 = 380 + 90 * q
        add(track, t, (x1, y1, x2, y2), 21 + 55 * q)
        result = logic.update(track, t, 960, 540, zone)
        if result is not None:
            event = result
    for step in range(60):
        t = 3.7 + step * 0.05
        add(track, t, (520.0, 400.0, 760.0, 470.0), 76.0)
        result = logic.update(track, t, 960, 540, zone)
        if result is not None:
            event = result
    return event


def test_fast_fall_confirms():
    track = make_track()
    event = run_fall(FallStateMachine(), track)
    assert event is not None
    assert event.score >= 0.72
    assert track.state == "CONFIRMED"


def test_slow_sit_does_not_alarm():
    logic = FallStateMachine()
    track = make_track()
    zone = {"name": "座椅区", "risk": 0.4}
    event = None
    for step in range(60):
        t = step * 0.1
        q = min(1.0, step / 20)
        bbox = (565.0, 190.0 + 45 * q, 635.0, 380.0 - 55 * q)
        add(track, t, bbox, 21 + 14 * q)
        result = logic.update(track, t, 960, 540, zone)
        if result:
            event = result
    for step in range(40):
        t = 6.0 + step * 0.1
        add(track, t, (565.0, 235.0, 635.0, 325.0), 35.0)
        result = logic.update(track, t, 960, 540, zone)
        if result:
            event = result
    assert event is None
    assert track.state in ("NORMAL", "CANDIDATE")


def test_bed_zone_suppresses_alarm():
    track = make_track()
    event = run_fall(FallStateMachine(), track, zone_risk=0.2)
    assert event is None
    assert track.state == "REJECTED"


def test_event_is_emitted_once_per_fall():
    logic = FallStateMachine()
    track = make_track()
    zone = {"name": "地面活动区", "risk": 0.95}
    events = []
    for step in range(31):
        t = step * 0.1
        add(track, t, (565.0, 190.0, 635.0, 380.0), 21.0)
        logic.update(track, t, 960, 540, zone)
    for step in range(120):
        t = 3.1 + step * 0.05
        if step < 12:
            q = step / 11
            bbox = (565 - 45 * q, 190 + 210 * q, 635 + 105 * q, 380 + 90 * q)
            theta = 21 + 55 * q
        else:
            bbox = (520.0, 400.0, 760.0, 470.0)
            theta = 76.0
        add(track, t, bbox, theta)
        result = logic.update(track, t, 960, 540, zone)
        if result:
            events.append(result)
    assert len(events) == 1

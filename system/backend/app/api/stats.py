from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Alarm, Camera, User
from ..security import get_current_user
from ..serializers import alarm_dict
from ..state import camera_manager

router = APIRouter(prefix="/api/stats", tags=["stats"])

ACTIVE = ("PENDING", "ACCEPTED", "ARRIVED")


def _seconds(later: datetime | None, earlier: datetime | None) -> float | None:
    if later is None or earlier is None:
        return None
    return max(0.0, (later - earlier).total_seconds())


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today_start = datetime.combine(date.today(), time.min)
    rows = db.scalars(select(Alarm).where(Alarm.detected_at >= today_start)).all()
    pending = db.scalar(select(func.count(Alarm.id)).where(Alarm.status.in_(ACTIVE))) or 0
    responses = [
        value
        for value in (_seconds(row.accepted_at, row.detected_at) for row in rows)
        if value is not None
    ]
    arrivals = [
        value
        for value in (_seconds(row.arrived_at, row.detected_at) for row in rows)
        if value is not None
    ]
    closed = [row for row in rows if row.status in ("CLOSED", "FALSE_ALARM")]
    false_count = sum(1 for row in rows if row.is_false)
    return {
        "today_total": len(rows),
        "pending": pending,
        "avg_response_seconds": round(sum(responses) / len(responses), 1) if responses else None,
        "avg_arrival_seconds": round(sum(arrivals) / len(arrivals), 1) if arrivals else None,
        "false_rate": round(false_count / len(closed) * 100, 1) if closed else 0.0,
        "closed_today": len(closed),
        "cameras": db.scalar(select(func.count(Camera.id))) or 0,
        "running_cameras": len(camera_manager.running_ids()),
    }


@router.get("/trend")
def trend(days: int = 7, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    days = max(1, min(days, 30))
    today = date.today()
    start_day = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_day, time.min)
    rows = db.scalars(select(Alarm).where(Alarm.detected_at >= start_dt)).all()
    buckets = Counter(row.detected_at.date() for row in rows)
    labels = []
    values = []
    for offset in range(days):
        day = start_day + timedelta(days=offset)
        labels.append(day.strftime("%m-%d"))
        values.append(buckets.get(day, 0))
    return {"labels": labels, "values": values}


@router.get("/hours")
def hours(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    start_dt = datetime.combine(date.today() - timedelta(days=6), time.min)
    rows = db.scalars(select(Alarm).where(Alarm.detected_at >= start_dt)).all()
    counts = [0] * 24
    for row in rows:
        counts[row.detected_at.hour] += 1
    return {"labels": [f"{hour:02d}" for hour in range(24)], "values": counts}


@router.get("/levels")
def levels(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(
        select(Alarm.level, func.count(Alarm.id)).group_by(Alarm.level)
    ).all()
    mapping = {int(level): int(count) for level, count in rows}
    return {
        "labels": ["一级告警", "二级告警", "三级提示"],
        "values": [mapping.get(1, 0), mapping.get(2, 0), mapping.get(3, 0)],
    }


@router.get("/zones")
def zones(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(
        select(Alarm.zone, func.count(Alarm.id)).group_by(Alarm.zone).order_by(func.count(Alarm.id).desc())
    ).all()
    return {
        "labels": [row[0] or "未知" for row in rows],
        "values": [row[1] for row in rows],
    }


@router.get("/recent")
def recent(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(
        select(Alarm)
        .options(
            selectinload(Alarm.camera),
            selectinload(Alarm.elder),
            selectinload(Alarm.handler),
        )
        .order_by(Alarm.detected_at.desc())
        .limit(6)
    ).all()
    return [alarm_dict(row) for row in rows]

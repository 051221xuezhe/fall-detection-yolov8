from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db, now
from ..models import Alarm, AlarmLog, User
from ..schemas import AckRequest, AlarmPage, CloseRequest
from ..security import get_current_user
from ..serializers import alarm_dict

router = APIRouter(prefix="/api/alarms", tags=["alarms"])

ACTIVE_STATUSES = ("PENDING", "ACCEPTED", "ARRIVED")


def _parse_time(value: str | None, end: bool = False):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"时间格式不正确：{value}") from exc
    if end and len(value) <= 10:
        parsed = parsed.replace(hour=23, minute=59, second=59)
    return parsed


@router.get("", response_model=AlarmPage)
def list_alarms(
    status: str | None = None,
    level: int | None = None,
    camera_id: int | None = None,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conditions = []
    if status == "ACTIVE":
        conditions.append(Alarm.status.in_(ACTIVE_STATUSES))
    elif status == "DONE":
        conditions.append(Alarm.status.in_(("CLOSED", "FALSE_ALARM")))
    elif status and status != "ALL":
        conditions.append(Alarm.status == status)
    if level in (1, 2, 3):
        conditions.append(Alarm.level == level)
    if camera_id:
        conditions.append(Alarm.camera_id == camera_id)
    start_dt = _parse_time(start)
    end_dt = _parse_time(end, end=True)
    if start_dt:
        conditions.append(Alarm.detected_at >= start_dt)
    if end_dt:
        conditions.append(Alarm.detected_at <= end_dt)

    base = select(Alarm)
    if conditions:
        base = base.where(*conditions)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    pending = db.scalar(
        select(func.count(Alarm.id)).where(Alarm.status.in_(ACTIVE_STATUSES))
    ) or 0
    rows = db.scalars(
        base.options(
            selectinload(Alarm.camera),
            selectinload(Alarm.elder),
            selectinload(Alarm.handler),
        )
        .order_by(Alarm.detected_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AlarmPage(
        items=[alarm_dict(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pending=pending,
    )


@router.get("/{alarm_id}")
def get_alarm(
    alarm_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    alarm = db.scalar(
        select(Alarm)
        .where(Alarm.id == alarm_id)
        .options(
            selectinload(Alarm.camera),
            selectinload(Alarm.elder),
            selectinload(Alarm.handler),
        )
    )
    if alarm is None:
        raise HTTPException(status_code=404, detail="告警不存在")
    logs = db.scalars(
        select(AlarmLog).where(AlarmLog.alarm_id == alarm_id).order_by(AlarmLog.created_at)
    ).all()
    data = alarm_dict(alarm)
    data["logs"] = [
        {
            "action": log.action,
            "note": log.note,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
    return data


def _load(db: Session, alarm_id: int) -> Alarm:
    alarm = db.scalar(
        select(Alarm)
        .where(Alarm.id == alarm_id)
        .options(
            selectinload(Alarm.camera),
            selectinload(Alarm.elder),
            selectinload(Alarm.handler),
        )
    )
    if alarm is None:
        raise HTTPException(status_code=404, detail="告警不存在")
    return alarm


@router.post("/{alarm_id}/ack")
def acknowledge(
    alarm_id: int,
    payload: AckRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    alarm = _load(db, alarm_id)
    if alarm.status in ("CLOSED", "FALSE_ALARM"):
        raise HTTPException(status_code=400, detail="该告警已结束")
    if alarm.status == "PENDING":
        alarm.status = "ACCEPTED"
        alarm.accepted_at = now()
        alarm.handler_id = user.id
        db.add(AlarmLog(alarm_id=alarm.id, action="ACCEPTED", operator_id=user.id, note=payload.note))
        db.commit()
    db.refresh(alarm)
    return alarm_dict(alarm)


@router.post("/{alarm_id}/arrive")
def arrive(
    alarm_id: int,
    payload: AckRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    alarm = _load(db, alarm_id)
    if alarm.status in ("CLOSED", "FALSE_ALARM"):
        raise HTTPException(status_code=400, detail="该告警已结束")
    if alarm.accepted_at is None:
        alarm.accepted_at = now()
    alarm.status = "ARRIVED"
    alarm.arrived_at = now()
    alarm.handler_id = user.id
    db.add(AlarmLog(alarm_id=alarm.id, action="ARRIVED", operator_id=user.id, note=payload.note))
    db.commit()
    db.refresh(alarm)
    return alarm_dict(alarm)


@router.post("/{alarm_id}/close")
def close_alarm(
    alarm_id: int,
    payload: CloseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    alarm = _load(db, alarm_id)
    if alarm.status in ("CLOSED", "FALSE_ALARM"):
        return alarm_dict(alarm)
    alarm.status = "FALSE_ALARM" if payload.is_false else "CLOSED"
    alarm.is_false = payload.is_false
    alarm.handle_result = payload.result
    alarm.remark = payload.remark
    alarm.closed_at = now()
    alarm.handler_id = user.id
    if alarm.accepted_at is None:
        alarm.accepted_at = alarm.closed_at
    db.add(
        AlarmLog(
            alarm_id=alarm.id,
            action="FALSE_ALARM" if payload.is_false else "CLOSED",
            operator_id=user.id,
            note=f"{payload.result} {payload.remark}".strip(),
        )
    )
    db.commit()
    db.refresh(alarm)
    return alarm_dict(alarm)


@router.post("/{alarm_id}/false")
def mark_false(
    alarm_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return close_alarm(
        alarm_id,
        CloseRequest(result="误报", remark="护理员标记为误报", is_false=True),
        db,
        user,
    )

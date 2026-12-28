from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Elder, User
from ..schemas import ElderCreate, ElderOut
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/elders", tags=["elders"])


@router.get("", response_model=list[ElderOut])
def list_elders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Elder).order_by(Elder.bed)).all()


@router.post("", response_model=ElderOut)
def create_elder(
    payload: ElderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    elder = Elder(
        name=payload.name,
        bed=payload.bed,
        care_level=payload.care_level,
        camera_id=payload.camera_id,
        emergency_contact=payload.emergency_contact,
        notes=payload.notes,
    )
    db.add(elder)
    db.commit()
    db.refresh(elder)
    return elder


@router.put("/{elder_id}", response_model=ElderOut)
def update_elder(
    elder_id: int,
    payload: ElderCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    elder = db.get(Elder, elder_id)
    if elder is None:
        raise HTTPException(status_code=404, detail="老人档案不存在")
    for field in ("name", "bed", "care_level", "camera_id", "emergency_contact", "notes"):
        setattr(elder, field, getattr(payload, field))
    db.commit()
    db.refresh(elder)
    return elder

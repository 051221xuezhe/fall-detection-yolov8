from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..config import EVIDENCE_DIR
from ..db import get_db
from ..models import User
from ..security import decode_token

router = APIRouter(prefix="/api/evidence", tags=["evidence"])
_bearer = HTTPBearer(auto_error=False)


def _evidence_user(
    token: str | None = Query(None),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    raw = token or (credentials.credentials if credentials else None)
    if not raw:
        raise HTTPException(status_code=401, detail="请先登录")
    payload = decode_token(raw)
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


@router.get("/{day}/{filename}")
def get_evidence(day: str, filename: str, user: User = Depends(_evidence_user)):
    base = EVIDENCE_DIR.resolve()
    target = (EVIDENCE_DIR / day / filename).resolve()
    if base not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="证据文件不存在")
    return FileResponse(target, media_type="image/jpeg")

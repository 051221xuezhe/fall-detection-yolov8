from __future__ import annotations

import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import DEFAULT_RUNTIME_CONFIG
from ..models import Setting

_lock = threading.RLock()
_config: dict[str, float] = dict(DEFAULT_RUNTIME_CONFIG)


def load_config(db: Session) -> dict[str, float]:
    global _config
    rows = db.scalars(select(Setting)).all()
    values = dict(DEFAULT_RUNTIME_CONFIG)
    for row in rows:
        if row.key in values:
            try:
                values[row.key] = float(row.value)
            except ValueError:
                continue
    with _lock:
        _config = values
    return dict(values)


def get_config() -> dict[str, float]:
    with _lock:
        return dict(_config)


def update_config(db: Session, values: dict[str, float]) -> dict[str, float]:
    global _config
    allowed = set(DEFAULT_RUNTIME_CONFIG)
    cleaned = {k: float(v) for k, v in values.items() if k in allowed}
    for key, value in cleaned.items():
        row = db.get(Setting, key)
        if row is None:
            db.add(Setting(key=key, value=str(value)))
        else:
            row.value = str(value)
    db.commit()
    with _lock:
        _config.update(cleaned)
        return dict(_config)

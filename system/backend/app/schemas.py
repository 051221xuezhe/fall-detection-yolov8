from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    role: str


class LoginResponse(BaseModel):
    token: str
    user: UserOut


class Zone(BaseModel):
    name: str = "区域"
    risk: float = 0.8
    points: list[list[float]] = Field(default_factory=list)


class CameraCreate(BaseModel):
    name: str
    location: str = ""
    source: str = "demo"
    enabled: bool = True
    zones: list[Zone] | None = None


class CameraUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    source: str | None = None
    enabled: bool | None = None
    zones: list[Zone] | None = None


class CameraOut(BaseModel):
    id: int
    name: str
    location: str
    source: str
    enabled: bool
    status: str
    zones: list[dict[str, Any]]
    running: bool = False
    fps: float = 0.0
    last_frame_age: float | None = None
    last_error: str | None = None
    elders: list[str] = Field(default_factory=list)


class ElderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    bed: str
    care_level: int
    camera_id: int | None
    emergency_contact: str
    notes: str


class ElderCreate(BaseModel):
    name: str
    bed: str = ""
    care_level: int = 2
    camera_id: int | None = None
    emergency_contact: str = ""
    notes: str = ""


class AlarmOut(BaseModel):
    id: int
    alarm_no: str
    camera_id: int
    camera_name: str = ""
    elder_id: int | None = None
    elder_name: str | None = None
    track_id: int
    zone: str
    level: int
    status: str
    score: float
    detected_at: datetime
    accepted_at: datetime | None = None
    arrived_at: datetime | None = None
    closed_at: datetime | None = None
    snapshot_url: str | None = None
    clip_url: str | None = None
    bbox: list[float] = Field(default_factory=list)
    features: dict[str, Any] = Field(default_factory=dict)
    handler_name: str | None = None
    handle_result: str | None = None
    is_false: bool = False
    remark: str | None = None


class AlarmPage(BaseModel):
    items: list[AlarmOut]
    total: int
    page: int
    page_size: int
    pending: int


class CloseRequest(BaseModel):
    result: str = "已处置"
    remark: str = ""
    is_false: bool = False


class AckRequest(BaseModel):
    note: str = ""


class SettingsPayload(BaseModel):
    values: dict[str, float]


class SettingsOut(BaseModel):
    values: dict[str, float]
    cameras: int
    running: int
    model: str
    demo_mode: bool
    version: str

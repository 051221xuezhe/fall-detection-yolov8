from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import alarms, auth, cameras, elders, evidence, settings as settings_api, stats, ws
from .config import settings
from .db import SessionLocal, init_db
from .services.runtime import load_config
from .state import camera_manager, ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        load_config(db)
    ws_manager.loop = asyncio.get_running_loop()
    if settings.start_workers:
        with SessionLocal() as db:
            camera_manager.start_all(db)
    yield
    camera_manager.stop_all()


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="基于 YOLOv8 的养老院跌倒检测与护理预警系统 · 可运行原型",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(cameras.router)
app.include_router(alarms.router)
app.include_router(stats.router)
app.include_router(elders.router)
app.include_router(settings_api.router)
app.include_router(ws.router)
app.include_router(evidence.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": settings.version,
        "demo_mode": settings.demo_mode,
        "running_cameras": len(camera_manager.running_ids()),
    }


if settings.frontend_dist.exists():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="web")
else:

    @app.get("/")
    def root():
        return {
            "name": settings.app_name,
            "docs": "/docs",
            "message": "前端尚未构建，请运行 cd frontend && npm run dev，或 npm run build 后重启后端。",
        }

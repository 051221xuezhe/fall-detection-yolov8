from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from ..security import decode_token
from ..state import alert_service, ws_manager

router = APIRouter(tags=["realtime"])


@router.websocket("/ws/alarms")
async def alarm_socket(websocket: WebSocket, token: str = Query(...)):
    try:
        decode_token(token)
    except Exception:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(websocket)
    try:
        pending = alert_service.latest_pending()
        await websocket.send_json({"type": "pending", "data": pending})
        await websocket.send_json({"type": "hello", "data": {"message": "connected"}})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)

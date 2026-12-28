from __future__ import annotations

from .services.alerts import AlertService
from .services.manager import CameraManager
from .services.ws_manager import WSManager

ws_manager = WSManager()
alert_service = AlertService(ws_manager)
camera_manager = CameraManager(alert_service)

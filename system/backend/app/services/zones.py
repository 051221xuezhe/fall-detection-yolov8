from __future__ import annotations


def point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    inside = False
    if len(polygon) < 3:
        return False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, yi = polygon[i][0], polygon[i][1]
        xj, yj = polygon[j][0], polygon[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def zone_for(
    bbox: tuple[float, float, float, float],
    zones: list[dict],
    frame_width: int,
    frame_height: int,
) -> dict:
    """Use the bottom-centre point of the person box as the ground contact point."""
    x1, y1, x2, y2 = bbox
    px = (x1 + x2) / 2
    py = y2 - 2
    best: dict | None = None
    for zone in zones or []:
        points = zone.get("points") or []
        if point_in_polygon(px, py, points):
            if best is None or float(zone.get("risk", 0.5)) > float(best.get("risk", 0.5)):
                best = zone
    if best is not None:
        return {
            "name": str(best.get("name", "区域")),
            "risk": max(0.0, min(1.0, float(best.get("risk", 0.8)))),
        }
    return {"name": "公共区域", "risk": 0.8}

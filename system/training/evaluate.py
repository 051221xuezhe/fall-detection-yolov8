from __future__ import annotations

import argparse
import json
from pathlib import Path

from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a trained YOLOv8 fall model.")
    parser.add_argument("--weights", required=True)
    parser.add_argument("--data", default="data.yaml")
    parser.add_argument("--split", default="test", choices=["val", "test"])
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.7)
    parser.add_argument("--output", default="metrics_test.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    metrics = YOLO(args.weights).val(
        data=args.data,
        split=args.split,
        imgsz=args.imgsz,
        device=args.device,
        conf=args.conf,
        iou=args.iou,
        verbose=True,
    )
    payload = {
        "weights": args.weights,
        "split": args.split,
        "conf": args.conf,
        "iou": args.iou,
        "results": {key: float(value) for key, value in metrics.results_dict.items()},
        "speed_ms": {key: float(value) for key, value in metrics.speed.items()},
        "per_class": {
            metrics.names[index]: {
                "map50_95": float(metrics.box.maps[index]),
            }
            for index in range(len(metrics.names))
        },
    }
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"\nsaved to {args.output}")


if __name__ == "__main__":
    main()

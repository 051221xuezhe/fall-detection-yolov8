from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a trained model to ONNX for the backend.")
    parser.add_argument("--weights", default="runs/fall/yolov8n_640/weights/best.pt")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--opset", type=int, default=12)
    parser.add_argument("--output", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    model = YOLO(args.weights)
    exported = model.export(format="onnx", imgsz=args.imgsz, opset=args.opset, simplify=True)
    source = Path(str(exported))
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        source.replace(target)
        print(f"onnx saved to {target}")
    else:
        print(f"onnx saved to {source}")


if __name__ == "__main__":
    main()

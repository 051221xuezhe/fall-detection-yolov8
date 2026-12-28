from __future__ import annotations

import argparse
import random
from pathlib import Path

import cv2
from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a trained model on random test images and save annotated results.")
    parser.add_argument("--weights", required=True)
    parser.add_argument("--images", required=True)
    parser.add_argument("--out", default="../data/predictions")
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paths = sorted(Path(args.images).glob("*.jpg"))
    random.Random(args.seed).shuffle(paths)
    paths = paths[: args.limit]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model = YOLO(args.weights)
    for index, path in enumerate(paths):
        result = model.predict(str(path), conf=args.conf, verbose=False)[0]
        plotted = result.plot()
        target = out / f"pred_{index:02d}_{path.name}"
        cv2.imwrite(str(target), plotted)
        boxes = result.boxes
        labels = []
        if boxes is not None:
            for class_id, confidence in zip(boxes.cls.tolist(), boxes.conf.tolist()):
                labels.append(f"{model.names[int(class_id)]}:{confidence:.2f}")
        print(f"{target.name} -> {', '.join(labels) if labels else 'no detection'}")
    print(f"saved to {out}")


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ultralytics import YOLO


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train YOLOv8 on the 5-class fall dataset.")
    parser.add_argument("--model", default="yolov8n.pt", help="base weights, e.g. yolov8n.pt / yolov8s.pt")
    parser.add_argument("--data", default="data.yaml", help="dataset yaml")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0", help="0 / cpu / 0,1")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--patience", type=int, default=30)
    parser.add_argument("--project", default="runs/fall")
    parser.add_argument("--name", default="yolov8n_640")
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def metrics_to_dict(metrics) -> dict:
    payload = {
        "results": {key: float(value) for key, value in metrics.results_dict.items()},
        "speed_ms": {key: float(value) for key, value in metrics.speed.items()},
        "names": {int(key): value for key, value in metrics.names.items()},
    }
    try:
        payload["per_class_map"] = {
            metrics.names[index]: float(value)
            for index, value in enumerate(metrics.box.maps)
        }
    except Exception:
        payload["per_class_map"] = {}
    return payload


def main() -> None:
    args = parse_args()
    model = YOLO(args.model)
    model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        workers=args.workers,
        patience=args.patience,
        seed=args.seed,
        project=args.project,
        name=args.name,
        exist_ok=True,
        cos_lr=True,
        close_mosaic=10,
        cache=False,
    )

    save_dir = Path(model.trainer.save_dir)
    best = save_dir / "weights" / "best.pt"
    print(f"\n[best] {best}")
    if not best.exists():
        raise SystemExit("best.pt not found; check the training log")

    metrics = YOLO(str(best)).val(
        data=args.data,
        split="test",
        imgsz=args.imgsz,
        device=args.device,
        project=str(save_dir.parent),
        name=f"{save_dir.name}_test",
        exist_ok=True,
    )
    payload = metrics_to_dict(metrics)
    output = save_dir / "metrics.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n===== test metrics =====")
    for key, value in payload["results"].items():
        print(f"{key}: {value:.4f}")
    print(f"metrics saved to {output}")


if __name__ == "__main__":
    main()

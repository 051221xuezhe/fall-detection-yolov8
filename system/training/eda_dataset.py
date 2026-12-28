from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Dataset distribution report for YOLO detect data.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", default="dataset_report.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    report = {"splits": {}, "classes": {}, "image_sizes": Counter(), "boxes_per_image": Counter()}
    class_names = {}
    yaml = root / "data.yaml"
    if yaml.exists():
        inside_names = False
        for line in yaml.read_text(encoding="utf-8").splitlines():
            if line.strip() == "names:":
                inside_names = True
                continue
            if inside_names and ":" in line:
                key, value = line.split(":", 1)
                class_names[key.strip()] = value.strip()

    total_class = Counter()
    for split in SPLITS:
        image_dir = root / "images" / split
        label_dir = root / "labels" / split
        images = [p for p in image_dir.glob("*") if p.suffix.lower() in IMAGE_SUFFIXES] if image_dir.exists() else []
        labels = list(label_dir.glob("*.txt")) if label_dir.exists() else []
        counts = Counter()
        empty = 0
        missing = 0
        multi = 0
        for image in images:
            with Image.open(image) as handle:
                report["image_sizes"][f"{handle.width}x{handle.height}"] += 1
            label = label_dir / f"{image.stem}.txt"
            if not label.exists():
                missing += 1
                continue
            rows = [line.split() for line in label.read_text(encoding="utf-8").splitlines() if line.strip()]
            if not rows:
                empty += 1
                continue
            if len(rows) > 1:
                multi += 1
            report["boxes_per_image"][str(len(rows))] += 1
            for row in rows:
                class_id = int(row[0])
                counts[class_id] += 1
                total_class[class_id] += 1
        report["splits"][split] = {
            "images": len(images),
            "labels": len(labels),
            "missing_labels": missing,
            "empty_labels": empty,
            "multi_box_images": multi,
            "class_boxes": dict(sorted(counts.items())),
        }

    report["classes"] = {
        class_names.get(str(class_id), str(class_id)): total_class[class_id]
        for class_id in sorted(total_class)
    }
    report["image_sizes"] = dict(report["image_sizes"].most_common())
    report["boxes_per_image"] = dict(report["boxes_per_image"].most_common())
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'split':6s} {'images':>7s} {'labels':>7s} {'missing':>8s} {'empty':>6s} {'multi':>6s}  classes")
    for split in SPLITS:
        row = report["splits"][split]
        print(
            f"{split:6s} {row['images']:7d} {row['labels']:7d} {row['missing_labels']:8d} "
            f"{row['empty_labels']:6d} {row['multi_box_images']:6d}  {row['class_boxes']}"
        )
    print("classes:", report["classes"])
    print("sizes:", report["image_sizes"])
    print(f"saved to {args.output}")


if __name__ == "__main__":
    main()

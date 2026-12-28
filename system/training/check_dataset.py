from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check a YOLO dataset for missing labels and invalid boxes.")
    parser.add_argument("--root", required=True, help="dataset root containing images/{split} and labels/{split}")
    parser.add_argument("--classes", type=int, default=5)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    problems = 0
    for split in SPLITS:
        image_dir = root / "images" / split
        label_dir = root / "labels" / split
        images = sorted(
            path for path in image_dir.glob("*") if path.suffix.lower() in IMAGE_SUFFIXES
        ) if image_dir.exists() else []
        labels = sorted(label_dir.glob("*.txt")) if label_dir.exists() else []
        counts = Counter()
        missing = 0
        empty = 0
        invalid = 0
        for image in images:
            label = label_dir / f"{image.stem}.txt"
            if not label.exists():
                missing += 1
                continue
            lines = [line.split() for line in label.read_text(encoding="utf-8").splitlines() if line.strip()]
            if not lines:
                empty += 1
                continue
            for parts in lines:
                if len(parts) != 5:
                    invalid += 1
                    continue
                try:
                    class_id = int(parts[0])
                    coords = [float(value) for value in parts[1:]]
                except ValueError:
                    invalid += 1
                    continue
                if not 0 <= class_id < args.classes:
                    invalid += 1
                    continue
                if any(value < 0 or value > 1 for value in coords):
                    invalid += 1
                    continue
                counts[class_id] += 1
        problems += missing + empty + invalid
        print(
            f"{split:5s} images={len(images):5d} labels={len(labels):5d} "
            f"missing={missing:3d} empty={empty:3d} invalid={invalid:3d} class_boxes={dict(counts)}"
        )
    print("OK" if problems == 0 else f"FOUND {problems} problem(s)")
    raise SystemExit(0 if problems == 0 else 1)


if __name__ == "__main__":
    main()

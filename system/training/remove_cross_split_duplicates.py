from __future__ import annotations

import argparse
import shutil
from collections import defaultdict
from pathlib import Path

from PIL import Image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
SPLITS = ("train", "val", "test")
PRIORITY = {"test": 0, "val": 1, "train": 2}


def dhash(path: Path, size: int = 8) -> str:
    with Image.open(path) as image:
        image = image.convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
        pixels = list(image.getdata())
    bits = 0
    for row in range(size):
        for col in range(size):
            left = pixels[row * (size + 1) + col]
            right = pixels[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:016x}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Move cross-split perceptual duplicates out of train/val/test.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    root = Path(args.root)

    buckets: dict[str, list[tuple[str, Path]]] = defaultdict(list)
    for split in SPLITS:
        image_dir = root / "images" / split
        if not image_dir.exists():
            continue
        for path in image_dir.iterdir():
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            try:
                buckets[dhash(path)].append((split, path))
            except Exception:
                continue

    move_plan: list[tuple[str, Path]] = []
    affected_groups = 0
    for paths in buckets.values():
        splits = {split for split, _ in paths}
        if len(splits) < 2:
            continue
        affected_groups += 1
        keep_split = min(splits, key=lambda name: PRIORITY[name])
        for split, path in paths:
            if split != keep_split:
                move_plan.append((split, path))

    print(f"duplicate groups across splits: {affected_groups}")
    print(f"files to remove from train/val/test: {len(move_plan)}")
    print("by split:", {split: sum(1 for item in move_plan if item[0] == split) for split in SPLITS})
    if not args.execute:
        return

    for split, image in move_plan:
        target_dir = root / "duplicates" / split / "images"
        label = root / "labels" / split / f"{image.stem}.txt"
        target_label_dir = root / "duplicates" / split / "labels"
        target_dir.mkdir(parents=True, exist_ok=True)
        target_label_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(image), str(target_dir / image.name))
        if label.exists():
            shutil.move(str(label), str(target_label_dir / label.name))
    print("done")


if __name__ == "__main__":
    main()

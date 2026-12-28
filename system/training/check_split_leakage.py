from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from PIL import Image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")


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
    parser = argparse.ArgumentParser(description="Detect exact and perceptual duplicates across splits.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", default="leakage_report.json")
    args = parser.parse_args()
    root = Path(args.root)

    md5_map: dict[str, set[str]] = defaultdict(set)
    hash_map: dict[str, set[str]] = defaultdict(set)
    md5_examples: dict[str, list[str]] = defaultdict(list)
    hash_examples: dict[str, list[str]] = defaultdict(list)

    for split in SPLITS:
        image_dir = root / "images" / split
        if not image_dir.exists():
            continue
        for path in image_dir.iterdir():
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            md5_map[digest].add(split)
            if len(md5_examples[digest]) < 3:
                md5_examples[digest].append(f"{split}/{path.name}")
            try:
                phash = dhash(path)
            except Exception:
                continue
            hash_map[phash].add(split)
            if len(hash_examples[phash]) < 3:
                hash_examples[phash].append(f"{split}/{path.name}")

    exact_cross = {key: values for key, values in md5_map.items() if len(values) > 1}
    perceptual_cross = {key: values for key, values in hash_map.items() if len(values) > 1}
    report = {
        "exact_duplicate_groups": len(exact_cross),
        "perceptual_duplicate_groups": len(perceptual_cross),
        "exact_examples": [md5_examples[key] for key in list(exact_cross)[:20]],
        "perceptual_examples": [hash_examples[key] for key in list(perceptual_cross)[:20]],
    }
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if not key.endswith("examples")}, ensure_ascii=False, indent=2))
    print(f"examples saved to {args.output}")


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Split a flat YOLO dataset by video/person group to avoid near-duplicate leakage."
    )
    parser.add_argument("--images", required=True, help="flat or recursive image directory")
    parser.add_argument("--labels", required=True, help="label directory with the same file names")
    parser.add_argument("--out", required=True, help="output dataset root")
    parser.add_argument("--group-regex", default=r"^(.*?)[_-]", help="capture group from the file stem")
    parser.add_argument("--ratios", nargs=3, type=float, default=[0.7, 0.2, 0.1])
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def group_of(stem: str, pattern: re.Pattern) -> str:
    match = pattern.search(stem)
    return match.group(1) if match and match.group(1) else stem


def main() -> None:
    args = parse_args()
    image_root = Path(args.images)
    label_root = Path(args.labels)
    out = Path(args.out)
    pattern = re.compile(args.group_regex)

    images = sorted(
        path for path in image_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not images:
        raise SystemExit(f"no images found under {image_root}")

    grouped: dict[str, list[Path]] = defaultdict(list)
    for image in images:
        grouped[group_of(image.stem, pattern)].append(image)

    groups = sorted(grouped)
    random.Random(args.seed).shuffle(groups)
    total = len(groups)
    ratios = args.ratios
    n_train = max(1, round(total * ratios[0]))
    n_val = max(1, round(total * ratios[1]))
    if n_train + n_val >= total:
        n_train = max(1, total - 2)
        n_val = 1
    n_test = max(1, total - n_train - n_val)

    assignment: dict[str, str] = {}
    for index, group in enumerate(groups):
        if index < n_train:
            assignment[group] = "train"
        elif index < n_train + n_val:
            assignment[group] = "val"
        else:
            assignment[group] = "test"

    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    class_counts = Counter()
    missing_labels: list[str] = []
    copied = Counter()
    for group, paths in grouped.items():
        split = assignment[group]
        for image in paths:
            label = label_root / f"{image.stem}.txt"
            shutil.copy2(image, out / "images" / split / image.name)
            if label.exists():
                shutil.copy2(label, out / "labels" / split / label.name)
                for line in label.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if parts:
                        class_counts[parts[0]] += 1
            else:
                missing_labels.append(image.name)
            copied[split] += 1

    manifest = {
        "seed": args.seed,
        "ratios": ratios,
        "groups": {group: assignment[group] for group in groups},
        "counts": dict(copied),
        "class_counts": dict(sorted(class_counts.items(), key=lambda item: int(item[0]))),
        "missing_labels": missing_labels,
    }
    (out / "split_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"groups: {total} -> train {n_train}, val {n_val}, test {n_test}")
    print(f"images: {dict(copied)}")
    print(f"class boxes: {manifest['class_counts']}")
    if missing_labels:
        print(f"[warn] {len(missing_labels)} images have no label, e.g. {missing_labels[:5]}")
    print(f"manifest: {out / 'split_manifest.json'}")


if __name__ == "__main__":
    main()

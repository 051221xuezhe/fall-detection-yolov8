from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
SPLITS = ("train", "val", "test")


def group_key(filename: str) -> str:
    """Group frames of the same source sequence, e.g.
    relabel_1_backward_falls-frame008_jpg.rf.hash.jpg -> relabel_1_backward_falls
    """
    name = filename.split(".rf.")[0]
    match = re.match(r"^(.*?)[-_]frame\d+", name)
    return match.group(1) if match else name


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Re-split a YOLO dataset by source sequence to remove leakage.")
    parser.add_argument("--root", required=True)
    parser.add_argument("--ratios", nargs=3, type=float, default=[0.75, 0.10, 0.15])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--execute", action="store_true", help="actually move files; otherwise dry-run")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root)
    images_root = root / "images"
    labels_root = root / "labels"
    if not images_root.exists():
        raise SystemExit(f"missing {images_root}")

    official: dict[str, str] = {}
    groups: dict[str, list[Path]] = defaultdict(list)
    for split in SPLITS:
        for image in (images_root / split).glob("*"):
            if image.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            official[image.name] = split
            groups[group_key(image.name)].append(image)
    if not groups:
        raise SystemExit("no images found")

    total = sum(len(paths) for paths in groups.values())
    targets = {
        "train": int(total * args.ratios[0]),
        "val": int(total * args.ratios[1]),
        "test": total - int(total * args.ratios[0]) - int(total * args.ratios[1]),
    }
    assigned: dict[str, str] = {}
    current = Counter()
    # Largest groups first, then fill the split with the most remaining capacity.
    ordered = sorted(groups.items(), key=lambda item: len(item[1]), reverse=True)
    rng = random.Random(args.seed)
    rng.shuffle(ordered)
    ordered.sort(key=lambda item: len(item[1]), reverse=True)
    for group, paths in ordered:
        capacities = {split: targets[split] - current[split] for split in SPLITS}
        split = max(SPLITS, key=lambda name: capacities[name])
        assigned[group] = split
        current[split] += len(paths)

    group_counts = Counter(assigned.values())
    image_counts = Counter()
    class_counts: dict[str, Counter] = {split: Counter() for split in SPLITS}
    for split in SPLITS:
        (images_root / split).mkdir(parents=True, exist_ok=True)
        (labels_root / split).mkdir(parents=True, exist_ok=True)

    moved = 0
    for group, paths in groups.items():
        split = assigned[group]
        for image in paths:
            image_counts[split] += 1
            label = labels_root / official[image.name] / f"{image.stem}.txt"
            if label.exists():
                for line in label.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if parts:
                        class_counts[split][int(parts[0])] += 1
            if args.execute:
                target_image = images_root / split / image.name
                target_label = labels_root / split / f"{image.stem}.txt"
                if image != target_image:
                    shutil.move(str(image), str(target_image))
                    moved += 1
                if label.exists() and label != target_label:
                    shutil.move(str(label), str(target_label))

    payload = {
        "seed": args.seed,
        "ratios": args.ratios,
        "official": official,
        "group_split": assigned,
        "group_counts": dict(group_counts),
        "image_counts": dict(image_counts),
        "class_boxes": {split: dict(sorted(counter.items())) for split, counter in class_counts.items()},
        "moved": moved,
    }
    (root / "group_split.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("targets", targets)
    print("groups", dict(group_counts))
    print("images", dict(image_counts), "total", sum(image_counts.values()), "moved", moved)
    print("classes", payload["class_boxes"])
    if not args.execute:
        print("dry-run only; add --execute to move files")


if __name__ == "__main__":
    main()

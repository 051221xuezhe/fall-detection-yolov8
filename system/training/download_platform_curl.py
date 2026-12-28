from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

SPLIT_MAP = {"train": "train", "val": "val", "valid": "val", "validation": "val", "test": "test"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare a curl-based download for Ultralytics NDJSON exports.")
    parser.add_argument("--ndjson", required=True)
    parser.add_argument("--out", required=True, help="dataset directory, relative to project root")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--verify", action="store_true", help="verify downloaded files instead of preparing")
    return parser.parse_args()


def load_metadata(path: Path) -> tuple[dict, list[dict]]:
    metadata, images = {}, []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record.get("type") == "dataset":
                metadata = record
            elif record.get("type") == "image":
                images.append(record)
    return metadata, images


def prepare(ndjson: Path, out: Path, limit: int) -> None:
    metadata, images = load_metadata(ndjson)
    if limit:
        images = images[:limit]
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    lines = []
    expected = []
    class_counts = Counter()
    split_counts = Counter()
    for record in images:
        split = SPLIT_MAP.get(str(record.get("split", "")).lower())
        if split is None:
            raise SystemExit(f"unknown split: {record.get('split')}")
        filename = str(record["file"])
        stem = Path(filename).stem
        image_rel = (out / "images" / split / filename).as_posix()
        label_path = out / "labels" / split / f"{stem}.txt"
        boxes = record.get("annotations", {}).get("boxes", [])
        rows = []
        for box in boxes:
            if len(box) != 5:
                continue
            class_id = int(box[0])
            coords = [max(0.0, min(1.0, float(value))) for value in box[1:]]
            rows.append(f"{class_id} " + " ".join(f"{value:.6f}" for value in coords))
            class_counts[class_id] += 1
        label_path.write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")
        lines.append(f'url = "{record["url"]}"')
        lines.append(f'output = "{image_rel}"')
        expected.append({"file": filename, "split": split, "image": f"images/{split}/{filename}"})
        split_counts[split] += 1

    (out / "download.conf").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "expected_files.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")

    names = metadata.get("class_names", {})
    yaml_lines = [
        f"path: {out.resolve().as_posix()}",
        "train: images/train",
        "val: images/val",
        "test: images/test",
        "",
        "names:",
    ]
    for key in sorted(names, key=lambda value: int(value)):
        yaml_lines.append(f"  {key}: {names[key]}")
    (out / "data.yaml").write_text("\n".join(yaml_lines) + "\n", encoding="utf-8")

    manifest = {
        "dataset": metadata.get("name"),
        "source": str(ndjson),
        "images": len(images),
        "split_counts": dict(split_counts),
        "class_boxes": dict(sorted(class_counts.items())),
        "class_names": names,
    }
    (out / "prepare_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def verify(out: Path) -> None:
    expected = json.loads((out / "expected_files.json").read_text(encoding="utf-8"))
    missing = []
    empty = []
    class_counts = Counter()
    split_counts = Counter()
    total_bytes = 0
    for item in expected:
        image_path = out / item["image"]
        label_path = out / "labels" / item["split"] / f"{Path(item['file']).stem}.txt"
        split_counts[item["split"]] += 1
        if not image_path.exists() or image_path.stat().st_size < 100:
            missing.append(item["image"])
            continue
        total_bytes += image_path.stat().st_size
        if not label_path.exists():
            missing.append(str(label_path))
            continue
        rows = [line.split() for line in label_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows:
            empty.append(item["image"])
        for row in rows:
            class_counts[int(row[0])] += 1
    report = {
        "expected": len(expected),
        "missing": len(missing),
        "missing_examples": missing[:10],
        "empty_labels": len(empty),
        "empty_examples": empty[:10],
        "bytes": total_bytes,
        "split_counts": dict(split_counts),
        "class_boxes": dict(sorted(class_counts.items())),
    }
    (out / "verify_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not missing else 1)


def main() -> None:
    args = parse_args()
    ndjson = Path(args.ndjson)
    out = Path(args.out)
    if args.verify:
        verify(out)
    else:
        prepare(ndjson, out, args.limit)


if __name__ == "__main__":
    main()

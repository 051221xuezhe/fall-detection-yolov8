from __future__ import annotations

import argparse
import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image

SPLIT_MAP = {"train": "train", "val": "val", "valid": "val", "validation": "val", "test": "test"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import an Ultralytics Platform NDJSON dataset export into YOLO format."
    )
    parser.add_argument("--ndjson", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--limit", type=int, default=0, help="only import the first N images (debug)")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_records(path: Path) -> tuple[dict, list[dict]]:
    metadata: dict = {}
    images: list[dict] = []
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


def main() -> None:
    args = parse_args()
    ndjson = Path(args.ndjson)
    out = Path(args.out)
    metadata, images = read_records(ndjson)
    if args.limit:
        images = images[: args.limit]
    if not images:
        raise SystemExit("no image records found")

    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    lock = threading.Lock()
    counters = Counter()
    failures: list[dict] = []
    class_counts: Counter[int] = Counter()
    split_counts: Counter[str] = Counter()
    started = time.time()

    def import_one(index: int, record: dict) -> None:
        split = SPLIT_MAP.get(str(record.get("split", "")).lower())
        if split is None:
            raise ValueError(f"unknown split: {record.get('split')}")
        filename = str(record["file"])
        stem = Path(filename).stem
        image_path = out / "images" / split / filename
        label_path = out / "labels" / split / f"{stem}.txt"

        with lock:
            split_counts[split] += 1

        if not args.overwrite and image_path.exists() and label_path.exists() and image_path.stat().st_size > 0:
            with lock:
                counters["skipped"] += 1
                for box in record.get("annotations", {}).get("boxes", []):
                    class_counts[int(box[0])] += 1
            return

        response = None
        for attempt in range(3):
            try:
                response = requests.get(record["url"], timeout=90)
                if response.status_code == 200 and response.content:
                    break
            except requests.RequestException:
                response = None
            time.sleep(1.5 * (attempt + 1))
        if response is None or response.status_code != 200 or not response.content:
            raise RuntimeError(f"download failed status={getattr(response, 'status_code', None)}")

        with Image.open(__import__("io").BytesIO(response.content)) as image:
            image.verify()

        boxes = record.get("annotations", {}).get("boxes", [])
        lines = []
        for box in boxes:
            if len(box) != 5:
                continue
            class_id = int(box[0])
            coords = [max(0.0, min(1.0, float(value))) for value in box[1:]]
            lines.append(f"{class_id} " + " ".join(f"{value:.6f}" for value in coords))

        temp_image = image_path.with_suffix(image_path.suffix + ".part")
        temp_image.write_bytes(response.content)
        temp_image.replace(image_path)
        label_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

        with lock:
            counters["downloaded"] += 1
            for box in boxes:
                class_counts[int(box[0])] += 1
            done = counters["downloaded"]
            if done % 250 == 0:
                elapsed = time.time() - started
                rate = done / max(elapsed, 1e-6)
                print(f"[{done}/{len(images)}] {rate:.1f} img/s, failed={len(failures)}", flush=True)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(import_one, index, record): record for index, record in enumerate(images)}
        for future in as_completed(futures):
            record = futures[future]
            try:
                future.result()
            except Exception as exc:
                with lock:
                    failures.append({"file": record.get("file"), "error": str(exc)})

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
        "source": str(ndjson),
        "dataset": metadata.get("name"),
        "class_names": names,
        "images": len(images),
        "downloaded": counters["downloaded"],
        "skipped": counters["skipped"],
        "failed": len(failures),
        "split_counts": dict(split_counts),
        "class_boxes": dict(sorted(class_counts.items())),
        "failures": failures[:100],
    }
    (out / "import_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({key: value for key, value in manifest.items() if key != "failures"}, ensure_ascii=False, indent=2))
    if failures:
        print(f"[warn] {len(failures)} failed downloads, see import_manifest.json")
        raise SystemExit(1)


if __name__ == "__main__":
    main()

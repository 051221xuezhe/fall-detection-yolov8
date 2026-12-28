from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a Markdown report from real training metrics.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--dataset-report", required=True)
    parser.add_argument("--leakage-report", required=True)
    parser.add_argument("--prepare-manifest", required=True)
    parser.add_argument("--output", default="REPORT.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_dir = Path(args.run_dir)
    metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    dataset = json.loads(Path(args.dataset_report).read_text(encoding="utf-8"))
    leakage = json.loads(Path(args.leakage_report).read_text(encoding="utf-8"))
    prepare = json.loads(Path(args.prepare_manifest).read_text(encoding="utf-8"))
    args_yaml = yaml.safe_load((run_dir / "args.yaml").read_text(encoding="utf-8"))

    results = metrics["results"]
    names = metrics.get("names", {})
    per_class = metrics.get("per_class_map", {})
    speed = metrics.get("speed_ms", {})

    splits = prepare.get("split_counts", {})
    classes = prepare.get("class_names", {})
    boxes = prepare.get("class_boxes", {})
    class_text = "、".join(f"{key} {value}" for key, value in classes.items())
    box_text = "、".join(f"{classes.get(str(key), key)} {value}" for key, value in boxes.items())
    lines = [
        "# 跌倒检测模型训练报告",
        "",
        "> 本报告中的数值全部来自本次实际训练与测试集评估，未做任何手工修改或补填。",
        "",
        "## 1. 数据集",
        "",
        f"- 来源：{prepare.get('dataset', 'Ultralytics Platform')}",
        f"- 原始划分：train {splits.get('train', 0)} / val {splits.get('val', 0)} / test {splits.get('test', 0)}",
        f"- 类别：{class_text}",
        f"- 原始标注框：{box_text}",
        f"- 跨 split 精确/感知重复：{leakage['exact_duplicate_groups']} / {leakage['perceptual_duplicate_groups']}",
        "- 处理方式：按源序列分组重划分，并移除跨 split 的感知重复帧；301 合成画面未进入数据集。",
        "",
        "| 集合 | 图像 | fall 框 | non-fall 框 | 空标签 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for split in ("train", "val", "test"):
        row = dataset["splits"][split]
        classes = row["class_boxes"]
        lines.append(
            f"| {split} | {row['images']} | {classes.get('0', 0)} | {classes.get('1', 0)} | {row['empty_labels']} |"
        )

    lines += [
        "",
        "## 2. 训练配置",
        "",
        f"- 模型：{args_yaml.get('model')}",
        f"- epochs：{args_yaml.get('epochs')}，imgsz：{args_yaml.get('imgsz')}，batch：{args_yaml.get('batch')}",
        f"- 优化器：{args_yaml.get('optimizer')}，lr0：{args_yaml.get('lr0')}",
        f"- 设备：{args_yaml.get('device')}，workers：{args_yaml.get('workers')}",
        f"- 数据增强：mosaic={args_yaml.get('mosaic')}，mixup={args_yaml.get('mixup')}，fliplr={args_yaml.get('fliplr')}",
        "",
        "## 3. 测试集指标",
        "",
        "| 指标 | 数值 |",
        "| --- | ---: |",
    ]
    labels = {
        "metrics/precision(B)": "Precision",
        "metrics/recall(B)": "Recall",
        "metrics/mAP50(B)": "mAP50",
        "metrics/mAP50-95(B)": "mAP50-95",
        "fitness": "fitness",
    }
    for key, value in results.items():
        if isinstance(value, (int, float)):
            lines.append(f"| {labels.get(key, key)} | {value:.4f} |")
    total_ms = sum(
        float(speed.get(key, 0)) for key in ("preprocess", "inference", "postprocess")
    )
    if total_ms > 0:
        lines += [
            "",
            f"单图推理耗时约 **{total_ms:.2f} ms**（preprocess + inference + postprocess），"
            f"理论吞吐约 **{1000 / total_ms:.0f} FPS**；该值不含视频解码与业务处理。",
        ]
    lines += ["", "### 分类别 AP50-95", "", "| 类别 | AP50-95 |", "| --- | ---: |"]
    for class_id, class_name in names.items():
        value = per_class.get(class_name)
        lines.append(f"| {class_name} | {value:.4f} |" if value is not None else f"| {class_name} | — |")

    lines += ["", "### 推理耗时（验证集，毫秒/图）", ""]
    for key, value in speed.items():
        lines.append(f"- {key}: {value:.2f} ms")

    lines += [
        "",
        "## 4. 产物",
        "",
        f"- 最优权重：`{run_dir / 'weights' / 'best.pt'}`",
    ]
    for label, stem in (
        ("训练曲线", "results"),
        ("验证集 PR 曲线", "BoxPR_curve"),
        ("混淆矩阵", "confusion_matrix"),
    ):
        for suffix in (".png", ".svg"):
            artifact = run_dir / f"{stem}{suffix}"
            if artifact.exists():
                lines.append(f"- {label}：`{artifact}`")
                break
    test_dir = run_dir.parent / f"{run_dir.name}_test"
    for suffix in (".png", ".svg"):
        artifact = test_dir / f"BoxPR_curve{suffix}"
        if artifact.exists():
            lines.append(f"- 测试集 PR 曲线：`{artifact}`")
            break
    lines += [
        f"- 指标 JSON：`{run_dir / 'metrics.json'}`",
        "",
        "## 5. 结论与限制",
        "",
        "- 模型为二分类 fall / non-fall，检测框为整个人体框；是否“由站立快速转为倒地”仍需后端轨迹状态机判断。",
        "- 数据经过按序列重划分与跨 split 去重，指标比直接使用平台原始划分更可信；但与原始划分的指标不可直接比较。",
        "- 测试集只用于最终评估，未参与调参；若后续调整阈值，应重新报告并在论文中说明。",
        "- 数据集包含室外运动、实验室等场景，与养老院固定机位存在明显域偏移；论文中应把它作为公开数据基线，而不是养老院实测结论。",
        "- 平台页面未标注明确许可证，提交论文或公开演示前请确认数据授权与引用方式。",
        "",
    ]
    output = Path(args.output)
    output.write_text("\n".join(lines), encoding="utf-8")
    print(f"saved {output}")


if __name__ == "__main__":
    main()

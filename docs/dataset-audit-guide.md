# 数据集只读核查说明

`scripts/yolo_dataset_audit.py` 是只读核查脚本，不会移动、删除或改写图片和标签。

## 检查内容

- 图片与标签是否匹配；
- YOLO 标签字段数和归一化坐标是否合法；
- 类别编号是否超出 `data.yaml` 定义范围；
- 各类别、各划分的样本数量；
- 完全重复图片和感知哈希近似重复图片；
- 同一视频片段或人物前缀是否跨训练、验证、测试集出现。

## 运行方式

```bash
python scripts/yolo_dataset_audit.py --root datasets/fall-detect
```

显式指定类别配置：

```bash
python scripts/yolo_dataset_audit.py \
  --root datasets/fall-detect \
  --data-yaml datasets/fall-detect/data.yaml
```

文件名中的视频编号规则特殊时，可用正则指定来源片段：

```bash
python scripts/yolo_dataset_audit.py \
  --root datasets/fall-detect \
  --group-regex '^(clip_\\d+)'
```

## 输出文件

报告默认写入 `audit_reports/`：

- `dataset_audit_summary.json`：总体统计；
- `dataset_audit_images.csv`：每张图片的划分、标签、哈希和来源组；
- `dataset_audit_issues.csv`：格式、类别、坐标和跨划分来源组问题；
- `dataset_audit_duplicates.csv`：完全重复与近似重复候选；
- `dataset_audit_groups.csv`：来源片段在各划分中的分布。

近似重复和文件名分组都可能存在误报，删除或合并数据前应人工查看对应图片。空标签文件在背景图场景中可能正常；缺少标签文件则需要重点确认。

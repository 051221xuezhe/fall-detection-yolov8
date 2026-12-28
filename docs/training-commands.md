# YOLOv8 训练、验证、测试与导出命令

> 说明：本文是早期命令记录，实际数据路径、脚本与参数以 [`system/training/README.md`](../system/training/README.md) 为准。

适用 detect 检测框路线。训练前先确认数据集已通过只读核查，`data.yaml` 的类别编号、类别名和后端配置一致；合成演示画面不要进入 train / val / test。

## 1. 训练前核查

```bash
pip install -r requirements.txt
python scripts/yolo_dataset_audit.py --root datasets/fall-detect
```

类别配置不在数据集根目录时：

```bash
python scripts/yolo_dataset_audit.py \
  --root datasets/fall-detect \
  --data-yaml datasets/fall-detect/data.yaml
```

`data.yaml` 示例：

```yaml
path: ../datasets/fall-detect
train: images/train
val: images/val
test: images/test

names:
  0: fall
  1: non-fall
```

## 2. 训练 YOLOv8n

本轮实测配置：40 epochs、输入尺寸 640、batch 16、RTX 4060 Laptop。

```bash
yolo detect train \
  data=datasets/fall-detect/data.yaml \
  model=yolov8n.pt \
  epochs=40 \
  imgsz=640 \
  batch=16 \
  workers=4 \
  device=0 \
  patience=20 \
  project=runs/detect \
  name=fall_yolov8n \
  exist_ok=True
```

显存不足时按顺序调整：减小 batch、降低 `imgsz`；Windows 下 DataLoader 多进程报错可加 `workers=0`。

训练中断后从最后一个权重继续：

```bash
yolo detect train \
  model=runs/detect/fall_yolov8n/weights/last.pt \
  data=datasets/fall-detect/data.yaml \
  resume=True
```

## 3. 验证集评估

模型选择、阈值调整和超参数比较只使用验证集：

```bash
yolo detect val \
  model=runs/detect/fall_yolov8n/weights/best.pt \
  data=datasets/fall-detect/data.yaml \
  split=val \
  device=0
```

## 4. 测试集评估

测试集只在方案和阈值基本确定后评估一次，不要反复根据测试集结果调参：

```bash
yolo detect val \
  model=runs/detect/fall_yolov8n/weights/best.pt \
  data=datasets/fall-detect/data.yaml \
  split=test \
  device=0
```

## 5. 导出 ONNX

```bash
yolo export \
  model=runs/detect/fall_yolov8n/weights/best.pt \
  format=onnx \
  imgsz=640 \
  opset=12 \
  simplify=True
```

导出的 ONNX 文件通常位于 `runs/detect/fall_yolov8n/weights/best.onnx`。后端实际加载路径、输入尺寸和类别顺序必须与训练时保持一致。

## 6. 报告需要记录的结果

- 数据集规模、训练 / 验证 / 测试图片数和标注框数；
- `mAP50`、`mAP50-95`、Precision、Recall、F1；
- 分类别 AP50 和 AP50-95；
- 测试集上的误报、漏报和典型难例；
- 部署设备上的 FPS、单帧耗时和显存占用；
- 阈值调整前后的告警数量、误报率和漏报变化。

指标必须来自真实训练、验证和测试结果，不能用合成演示画面的效果代替。

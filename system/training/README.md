# 模型训练与部署

本目录把“数据集 → 训练 → 评估 → ONNX → 后端替换”串成可执行流程。所有指标以你实际训练结果为准，仓库不包含任何预填数值。

> **数据红线**：训练、验证、测试只允许使用公开的真实室内监控帧与人工 YOLO 框标注。`301 房间` 合成演示画面、程序渲染图、影视片段、游戏画面一律不得进入数据集。合成场景只用于系统演示，不参与任何训练或评估。

## 1. 类别定义

主方案为 5 类姿态，与后端 README、`data.example.yaml` 保持一致：

| ID | 名称 | 含义 |
| --- | --- | --- |
| 0 | stand | 站立 / 行走 |
| 1 | sit | 坐（椅、轮椅、床边） |
| 2 | lie | 卧床 / 有支撑面的躺卧 |
| 3 | bend | 弯腰 / 下蹲 |
| 4 | fall | 非卧床支撑面的倒地 |

若公开数据只有“跌倒 / 非跌倒”两种框，可使用二分类方案（`data.binary.example.yaml`）：

| ID | 名称 | 含义 |
| --- | --- | --- |
| 0 | non-fall | 站立、坐、躺卧、弯腰等非跌倒状态 |
| 1 | fall | 已倒地状态 |

二分类方案下，检测器仍输出整个人体框，后端轨迹状态机继续负责“是否由站立快速转为倒地”，不能只依赖单帧类别。

标注口径：按“当前姿态 + 支撑面”标注，不推测前因后果；“是否由站立快速转为倒地”由后端轨迹状态机判断。

## 2. 目录结构

```text
datasets/fall_v1/
├─ images/
│  ├─ train/  val/  test/
├─ labels/
│  ├─ train/  val/  test/
└─ data.yaml
```

图片与标签同名（`001.jpg` ↔ `001.txt`），YOLO 格式：

```text
class_id x_center y_center width height
```

## 3. 划分：必须按视频 / 人物分组

不要按帧随机划分，否则同一段视频的近重复帧会同时进入训练集和测试集，指标虚高。文件名应能表达“场景 + 人物 + 帧号”，例如：

```text
scene01_personA_0001.jpg
scene01_personA_0002.jpg
scene02_personB_0001.jpg
```

```bash
python split_by_group.py \
  --images raw/images \
  --labels raw/labels \
  --out ../datasets/fall_v1 \
  --group-regex "^(.*?)_[0-9]+$" \
  --ratios 0.7 0.2 0.1
```

脚本按组划分，同一组只进入一个 split，并输出 `split_manifest.json`。若文件名无法编码场景/人物，先按视频来源建立子目录，再以子目录名作为组名。

```bash
python check_dataset.py --root ../datasets/fall_v1 --classes 5
```

## 4. 训练

```bash
python train.py \
  --model yolov8n.pt \
  --data ../datasets/fall_v1/data.yaml \
  --epochs 100 \
  --imgsz 640 \
  --batch 16 \
  --device 0
```

- 6 GB 显存：`--batch 8`；仍 OOM 则 `--imgsz 512`。
- 只有 CPU：`--device cpu --workers 0`，训练会很慢，建议先用小数据跑通。
- Windows 多进程有问题时：`--workers 0`。
- 训练结束会自动在 `test` split 上评估，并把 `mAP50 / mAP50-95 / P / R / 每类 AP / 速度` 写入 `runs/fall/yolov8n_640/metrics.json`。

## 5. 评估

```bash
python evaluate.py \
  --weights runs/fall/yolov8n_640/weights/best.pt \
  --data ../datasets/fall_v1/data.yaml \
  --split test \
  --output metrics_test.json
```

写论文时直接引用 `metrics.json`，不要手工改数；同时报告置信度阈值、IoU 阈值、测试集规模与硬件。

## 6. 导出 ONNX

```bash
python export_onnx.py \
  --weights runs/fall/yolov8n_640/weights/best.pt \
  --imgsz 640 \
  --output ../backend/weights/fall_v1.onnx
```

后端当前默认用 PyTorch `best.pt`；若改用 ONNX，需要把 `services/detector.py` 的 `YOLO(...)` 换成 `onnxruntime` 推理，接口保持 `detect(frame, t) -> list[Detection]` 不变。

## 7. 替换后端模型

```powershell
$env:YOLO_MODEL="weights/fall_v1.pt"
```

重启后端。`YoloDetector` 会自动识别类别：

- 80 类 COCO 模型：只保留 `person`；
- 5 类自训练模型：输出 `fall / stand / sit / lie / bend`，不再按类别过滤。

若模型输出 `fall` 类，建议在 `fall_logic.py` 中把“类别先验”加入评分（例如 `fall` 类给 0.05—0.1 的加分），但仍需保留轨迹速度与卧地时长门控，避免把卧床老人误报为跌倒。

## 8. 实验记录建议

每次训练至少记录：

- 数据集版本、图像/标注数量、分组划分文件哈希；
- 模型、imgsz、batch、epochs、优化器、学习率、随机种子；
- 测试集 mAP50、mAP50-95、P、R、F1、每类 AP；
- 硬件、FPS、端到端时延、误报统计。

消融实验建议：单帧阈值 → 加轨迹状态机 → 加区域先验，分别报告召回率与“每路每日误报次数”。

## 9. 从 Ultralytics Platform 导入数据集

平台导出的不是图片 ZIP，而是 **NDJSON**：第一行是数据集元信息，后续每行是一张图片的签名 URL、尺寸、split 和归一化框。导入流程：

```powershell
# 1) 解析 NDJSON，生成 YOLO 标签、data.yaml 和 curl 下载配置
python download_platform_curl.py `
  --ndjson "..\..\datasets\merged_fall\export.ndjson" `
  --out "../../datasets/merged_fall"

# 2) 用 curl 并行下载图片（Python requests 访问该 CDN 可能 SSL EOF）
curl.exe --parallel --parallel-max 12 --parallel-immediate `
  --retry 5 --retry-all-errors --create-dirs --fail --silent --show-error `
  --config "../../datasets/merged_fall/download.conf"

# 3) 校验 17,905 张是否齐全
python download_platform_curl.py `
  --ndjson "..\..\datasets\merged_fall\export.ndjson" `
  --out "../../datasets/merged_fall" --verify
```

下载完成后，建议先做三件事：

```powershell
# 分布统计
python eda_dataset.py --root "../../datasets/merged_fall" --output "../../datasets/merged_fall/dataset_report.json"

# 跨 split 重复检查
python check_split_leakage.py --root "../../datasets/merged_fall" --output "../../datasets/merged_fall/leakage_report.json"

# 按源序列重划分（避免同一视频相邻帧跨 split）
python resplit_by_group.py --root "../../datasets/merged_fall" --execute

# 移除跨 split 的感知重复帧
python remove_cross_split_duplicates.py --root "../../datasets/merged_fall" --execute
```

本课题实际导入的数据集为 **二分类**：

- 类别：`0 fall`、`1 non-fall`
- 原始 17,905 张，平台划分 13,455 / 1,817 / 2,633
- 按序列重划分并去除跨 split 重复后：12,841 / 1,294 / 2,687
- `301 房间` 合成画面未进入任何 split

训练命令：

```powershell
python train.py `
  --model "..\backend\yolov8n.pt" `
  --data "..\..\datasets\merged_fall\data.yaml" `
  --epochs 40 --imgsz 640 --batch 16 --device 0 --workers 4 `
  --project "C:\Users\d\Downloads\毕业设计\system\training\runs" `
  --name "merged_fall_yolov8n_640" --patience 12
```

训练结束后自动在 `test` split 上评估，指标写入 `runs/merged_fall_yolov8n_640/metrics.json`；用 `model_report.py` 生成可引用的 Markdown 报告。所有数值以该文件为准，不要手工填写。

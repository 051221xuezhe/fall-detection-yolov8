# 基于 YOLOv8 的养老院跌倒检测与护理预警系统

面向养老院、社区养老活动区的视频跌倒检测与护理告警闭环。系统以既有摄像头为数据源，完成 **人体检测 → 轨迹跟踪 → 短时序状态机判定 → 分级告警 → 护理端接单/到场/完成** 全链路，并提供实时监控、告警中心、历史记录、统计分析和系统设置六个页面。

> 本项目定位为辅助护理告警，不替代医护人员现场判断或医疗诊断。

![实时监控](docs/screens/01-monitor.png)

## 当前状态

已完成可运行原型：

- 后端：FastAPI + SQLAlchemy + SQLite（可切 MySQL）+ WebSocket + MJPEG 视频流。
- 前端：Vue 3 + Element Plus + ECharts，桌面端与移动端（底部 Tab、卡片列表、抽屉、底部操作栏）。
- 模型：YOLOv8n，2 类 `fall / non-fall`，已用 17,905 张真实图片完成 40 epoch 训练。
- 权重：`system/backend/weights/fall_v1.pt`，后端默认自动加载。
- 训练数据已完成按源序列重划分与跨 split 去重，301 合成演示画面未进入数据集。

## 实测指标（测试集 2,687 张）

| 指标 | 数值 |
| --- | ---: |
| Precision | 83.49% |
| Recall | 78.06% |
| mAP50 | 82.96% |
| mAP50-95 | 51.88% |
| F1 | 80.69% |
| fall AP50 / AP50-95 | 87.80% / 57.44% |
| non-fall AP50 / AP50-95 | 78.10% / 46.31% |
| 单图推理 | 2.4 ms |
| 预处理 + 后处理合计 | 3.57 ms |
| 理论吞吐 | 约 280 FPS（不含视频解码） |

训练配置：YOLOv8n、40 epochs、640 输入、batch 16、RTX 4060 Laptop，用时约 58 分钟。

完整口径、清洗过程和限制见 [docs/training/REPORT.md](docs/training/REPORT.md) 与 [docs/metrics.md](docs/metrics.md)。FPS 为理论吞吐，未包含视频解码、网络传输、跟踪、状态机与告警业务。

![测试集 PR 曲线](docs/training/test_PR_curve.png)

## 数据集

来源：Ultralytics Platform `051221xuezhe/merged-fall-dataset-yolo`（二分类跌倒检测数据集）。

- 原始 17,905 张，类别 `0 fall / 1 non-fall`。
- 原始划分：train 13,455 / val 1,817 / test 2,633。
- 平台原始划分存在同序列相邻帧跨 split；按源序列重划分后，又移除了 1,083 张跨 split 感知重复帧，最终跨 split 重复为 0。
- 清洗后：train 12,841 / val 1,294 / test 2,687，标注框 12,610 fall / 5,418 non-fall。
- 数据集只用于本地训练，不提交到仓库；`301 房间` 合成画面不进入任何 split。

## 快速开始

Windows 一键启动：

```powershell
双击 启动系统.bat
```

脚本会检查 8000 端口，必要时创建虚拟环境、构建前端并启动后端，然后打开 `http://127.0.0.1:8000`。

手动启动：

```powershell
cd system
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd frontend
npm install
npm run build

cd ..\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

演示账号：`admin / admin123`（管理员）、`nurse / nurse123`（护理员）。

## 目录结构

```text
.
├─ system/
│  ├─ backend/
│  │  ├─ app/                     # FastAPI、模型接入、跟踪、状态机、告警服务
│  │  ├─ tests/                   # 14 个 pytest 用例
│  │  └─ weights/fall_v1.pt       # 本次训练的 2 类权重
│  ├─ frontend/                   # Vue 3 前端源码与 headless 检查脚本
│  ├─ training/                   # 数据导入、清洗、训练、评估、ONNX 导出
│  ├─ data/training/              # 本次训练报告与指标
│  └─ README.md                   # 详细运行与接口说明
├─ docs/
│  ├─ screens/                    # 桌面端与移动端截图
│  ├─ samples/                    # 检测样例
│  ├─ training/                   # 报告、指标、PR 曲线、混淆矩阵
│  └─ 毕设指导材料_修订版.docx/pdf
├─ 启动系统.bat
├─ start_system.ps1
└─ README.md
```

## 模型与训练

权重路径：`system/backend/weights/fall_v1.pt`，默认自动加载。显式指定：

```powershell
$env:YOLO_MODEL="weights/fall_v1.pt"
$env:YOLO_DEVICE="cpu"   # CUDA 版 PyTorch 可设为 0
```

从头训练：

```powershell
cd system/training
..\.venv-gpu\Scripts\python.exe train.py `
  --model "..\backend\yolov8n.pt" `
  --data "..\..\datasets\merged_fall\data.yaml" `
  --epochs 40 --imgsz 640 --batch 16 --device 0 --workers 4 `
  --project "C:\Users\d\Downloads\毕业设计\system\training\runs" `
  --name "merged_fall_yolov8n_640"
```

数据导入、按序列重划分、去重、EDA、泄漏检查、评估和 ONNX 导出命令见 [system/training/README.md](system/training/README.md)。

## 主要接口

- `POST /api/auth/login`：登录
- `GET /api/cameras`：摄像头列表
- `GET /api/cameras/{id}/stream?token=`：MJPEG 实时流
- `GET /api/alarms`：告警分页/筛选
- `POST /api/alarms/{id}/ack|arrive|close|false`：接单、到场、完成、误报
- `GET /api/stats/summary|trend|hours|levels|zones`：统计
- `GET /api/evidence/{day}/{file}?token=`：证据图
- `WS /ws/alarms?token=`：实时告警

Swagger：`http://127.0.0.1:8000/docs`。

## 已知限制

1. 数据集虽名为“室内”，实际包含室外运动、田径、自行车等场景，与养老院固定机位差异明显；**上述指标是公开数据测试集结果，不能当作养老院实测**。
2. 当前为 2 类 `fall / non-fall` 模型，5 类姿态模型尚未训练。
3. 平台页面未标注明确许可证，论文提交或公开使用前请确认数据授权与引用方式。
4. 跟踪器为轻量 IoU 版本，多人重叠时可能短时 ID 切换；可替换 ByteTrack。
5. 当前只保存告警瞬间截图，事件短视频未合成；自动定级只生成一级/二级，三级为预留。
6. 服务不是 Windows 服务，关闭启动窗口或重启电脑后需重新启动。

## 文档

- [系统运行与接口说明](system/README.md)
- [训练与数据清洗流程](system/training/README.md)
- [本次训练报告](docs/training/REPORT.md)
- [指标口径](docs/metrics.md)
- [毕设指导材料（修订版）](docs/基于YOLOv8的养老院跌倒检测与护理预警系统_毕设指导材料_修订版.pdf)

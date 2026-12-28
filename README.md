# 基于 YOLOv8 的养老院跌倒检测与护理预警系统

软件工程毕业设计项目。系统面向养老院、社区养老活动区等场景，通过摄像头画面识别跌倒事件，并形成检测、告警、接单到场、处理记录的护理闭环。

> 本项目定位为辅助护理告警，不替代医护人员现场判断或医疗诊断。

## 当前状态

- 检测路线：YOLOv8n detect，两类目标 `fall` / `non_fall`。
- 已完成一轮 40 epoch 训练与测试集指标记录。
- 后续工作：模型接入后端、样例预测、告警状态机、前端页面、移动端适配、答辩材料整理。

## 核心功能规划

1. **人物与跌倒检测**：在监控画面中识别跌倒与非跌倒目标。
2. **目标跟踪与多帧判断**：结合 IoU 跟踪、宽高比、下落速度、躯干倾角、卧地时长和区域风险评分，通过状态机减少单帧误判。
3. **告警闭环**：检测 → 去重 → 上限控制 → 定级 → WebSocket 推送 → 接单 → 到场 → 完成 / 误报反馈。
4. **记录与追溯**：保存告警截图、历史记录、处理状态，并支持后续统计查询。
5. **移动端适配**：护理人员可通过手机查看监控和处理告警。

## 技术栈

- 模型：Ultralytics YOLOv8n，detect 检测框路线
- 后端规划：FastAPI + SQLAlchemy + WebSocket
- 前端规划：Vue 3 + Element Plus + ECharts
- 数据格式：YOLO detection 标签

## 实测指标摘要

| 指标 | 数值 |
|---|---:|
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

训练配置：YOLOv8n、40 epochs、输入尺寸 640、batch 16、RTX 4060 Laptop，用时约 58 分钟。

完整口径见 [docs/metrics.md](docs/metrics.md)。FPS 为笔记本 GPU 上的理论吞吐，未包含视频解码、网络传输、告警业务逻辑和目标部署端测试。

## 目录结构

```text
fall-detection-yolov8/
├── docs/
│   ├── metrics.md                  # 数据集划分、训练配置与实测指标
│   ├── training-commands.md        # YOLOv8 训练、验证、测试、导出命令
│   └── dataset-audit-guide.md      # 数据集只读核查说明
├── scripts/
│   └── yolo_dataset_audit.py       # 图片/标签/重复帧/跨划分泄漏核查脚本
├── .gitignore
└── requirements.txt
```

## 本地运行

```bash
pip install -r requirements.txt
python scripts/yolo_dataset_audit.py --root datasets/fall-detect
```

## 数据集与权重提交规则

- 数据集图片、标签压缩包、`runs/` 训练输出、`.pt` 和 `.onnx` 权重不普通提交进 Git。
- 如确需保存大文件，应单独评估 Git LFS；代码、配置、文档和指标记录可以正常提交。
- 训练、验证、测试只使用公开真实室内监控帧；合成演示画面只能用于功能演示，不能进入训练集、验证集、测试集或性能指标。

## 答辩注意

当前模型是 `fall / non_fall` 二分类检测，不要表述为 5 类姿态模型。未在目标部署设备上实测的 FPS、端到端延迟、事件级误报率和漏报率，不能提前填写。

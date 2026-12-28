# 跌倒检测模型训练报告

> 本报告中的数值全部来自本次实际训练与测试集评估，未做任何手工修改或补填。

## 1. 数据集

- 来源：merged fall dataset yolo
- 原始划分：train 13455 / val 1817 / test 2633
- 类别：0 fall、1 non-fall
- 原始标注框：fall 13046、non-fall 6065
- 跨 split 精确/感知重复：0 / 0
- 处理方式：按源序列分组重划分，并移除跨 split 的感知重复帧；301 合成画面未进入数据集。

| 集合 | 图像 | fall 框 | non-fall 框 | 空标签 |
| --- | ---: | ---: | ---: | ---: |
| train | 12841 | 9433 | 4200 | 3 |
| val | 1294 | 1047 | 405 | 1 |
| test | 2687 | 2130 | 813 | 2 |

## 2. 训练配置

- 模型：..\backend\yolov8n.pt
- epochs：40，imgsz：640，batch：16
- 优化器：auto，lr0：0.01
- 设备：0，workers：4
- 数据增强：mosaic=1.0，mixup=0.0，fliplr=0.5

## 3. 测试集指标

| 指标 | 数值 |
| --- | ---: |
| Precision | 0.8349 |
| Recall | 0.7806 |
| mAP50 | 0.8296 |
| mAP50-95 | 0.5188 |
| fitness | 0.5188 |

单图推理耗时约 **3.57 ms**（preprocess + inference + postprocess），理论吞吐约 **280 FPS**；该值不含视频解码与业务处理。

### 分类别 AP50-95

| 类别 | AP50-95 |
| --- | ---: |
| fall | 0.5744 |
| non-fall | 0.4631 |

### 推理耗时（验证集，毫秒/图）

- preprocess: 0.77 ms
- inference: 2.41 ms
- loss: 0.00 ms
- postprocess: 0.39 ms

## 4. 产物

- 最优权重：`system\training\runs\merged_fall_yolov8n_640\weights\best.pt`
- 训练曲线：`system\training\runs\merged_fall_yolov8n_640\results.svg`
- 验证集 PR 曲线：`system\training\runs\merged_fall_yolov8n_640\BoxPR_curve.svg`
- 混淆矩阵：`system\training\runs\merged_fall_yolov8n_640\confusion_matrix.svg`
- 测试集 PR 曲线：`system\training\runs\merged_fall_yolov8n_640_test\BoxPR_curve.svg`
- 指标 JSON：`system\training\runs\merged_fall_yolov8n_640\metrics.json`

## 5. 结论与限制

- 模型为二分类 fall / non-fall，检测框为整个人体框；是否“由站立快速转为倒地”仍需后端轨迹状态机判断。
- 数据经过按序列重划分与跨 split 去重，指标比直接使用平台原始划分更可信；但与原始划分的指标不可直接比较。
- 测试集只用于最终评估，未参与调参；若后续调整阈值，应重新报告并在论文中说明。
- 数据集包含室外运动、实验室等场景，与养老院固定机位存在明显域偏移；论文中应把它作为公开数据基线，而不是养老院实测结论。
- 平台页面未标注明确许可证，提交论文或公开演示前请确认数据授权与引用方式。

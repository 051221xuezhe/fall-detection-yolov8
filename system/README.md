# 颐安守护 · 养老院跌倒检测与护理预警系统

基于 YOLOv8 的跌倒检测与护理预警系统可运行原型，对应毕业设计《基于 YOLOv8 的养老院跌倒检测与护理预警系统》。

系统以既有监控摄像头为数据源，完成 **人体检测 → 多目标跟踪 → 轨迹级短时序判定 → 分级告警 → 护理端处置闭环** 全链路。默认内置一个合成演示场景，没有摄像头、没有 GPU、没有训练好的跌倒权重也能直接跑通。

---

## 1. 已实现功能

| 模块 | 说明 |
| --- | --- |
| 视频接入 | 支持 `demo` 合成场景、本地视频文件、RTSP 地址；按 8 FPS 抽帧 |
| 目标检测 | 集成 YOLOv8n（默认 `weights/fall_v1.pt`，2 类 fall / non-fall；可切回 COCO person） |
| 多目标跟踪 | IoU 轨迹关联，维持 `track_id`，缓存最近 2.5 秒轨迹 |
| 跌倒判定 | 宽高比、质心下落速度、躯干倾角、卧地时长、区域风险加权评分 + 状态机 |
| 区域先验 | 每路摄像头可配置多边形 ROI；床位区自动抑制躺卧误报 |
| 分级告警 | 一级（夜间/地面/高分）、二级（确认）、三级（疑似）；同摄像头去重，未处置告警达 5 条后暂停新增，避免告警风暴 |
| 护理端 | WebSocket 实时推送、站内通知、接单、到场、完成、误报标记 |
| 移动端 | 底部 Tab、卡片列表、详情抽屉、底部吸附操作栏，适配手机浏览器 |
| 证据留存 | 告警截图落盘，通过带 token 的接口访问，不暴露静态目录 |
| 历史记录 | 时间、等级、摄像头、状态筛选，详情时间轴，CSV 导出 |
| 统计分析 | 7 日趋势、24 小时分布、等级构成、区域分布、响应时长、误报率 |
| 系统设置 | 判定阈值在线调整、摄像头启停、ROI JSON 编辑、老人档案 |
| 权限 | 管理员 / 护理员两种角色，写操作仅管理员 |

## 2. 技术栈

- 后端：Python 3.12、FastAPI、SQLAlchemy 2.x、Uvicorn
- 视觉：Ultralytics YOLOv8、OpenCV、NumPy
- 数据库：SQLite（默认，开箱即用）；通过 `DATABASE_URL` 可切换 MySQL 8.0
- 实时：WebSocket + MJPEG 视频流
- 前端：Vue 3、Vite、Element Plus、ECharts
- 部署：本地 GPU/CPU 工作站，前端构建后由 FastAPI 直接托管

## 3. 目录结构

```text
system/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 # FastAPI 入口、生命周期
│  │  ├─ config.py               # 环境变量与默认阈值
│  │  ├─ db.py / models.py       # SQLAlchemy 模型
│  │  ├─ security.py             # PBKDF2 密码 + HMAC token
│  │  ├─ serializers.py          # API 序列化
│  │  ├─ seed.py                 # 首次启动种子数据
│  │  ├─ api/                    # auth / cameras / alarms / stats / settings / evidence / ws
│  │  └─ services/
│  │     ├─ demo_scene.py        # 合成养老院房间与跌倒过程
│  │     ├─ detector.py          # YOLOv8 检测器
│  │     ├─ tracker.py           # IoU 跟踪与轨迹特征
│  │     ├─ fall_logic.py        # 短时序状态机
│  │     ├─ pipeline.py          # 单路摄像头工作线程
│  │     ├─ alerts.py            # 告警去重、定级、截图、推送
│  │     ├─ manager.py           # 多路摄像头管理
│  │     └─ zones.py             # 多边形 ROI
│  ├─ tests/                     # 14 个 pytest 用例
│  └─ requirements.txt
├─ frontend/
│  ├─ src/views/                 # 登录、监控、告警、记录、统计、设置
│  ├─ src/components/Layout.vue
│  └─ dist/                      # 构建产物（FastAPI 托管）
├─ training/                     # 数据划分、训练、评估、ONNX 导出
│  ├─ split_by_group.py          # 按视频/人物分组划分，防止近重复帧泄漏
│  ├─ check_dataset.py           # 标签完整性检查
│  ├─ train.py / evaluate.py
│  └─ export_onnx.py
├─ data/                         # SQLite、告警截图（运行时生成）
├─ scripts/
├─ run.ps1
└─ README.md
```

## 3.1 模型训练

完整流程见 [`training/README.md`](training/README.md)。本次已用 Ultralytics Platform 的 17,905 张真实图片训练 2 类模型，权重放在 `backend/weights/fall_v1.pt`，设置 `YOLO_MODEL` 后重启即可接入；`YoloDetector` 会自动区分 COCO 80 类、2 类与 5 类模型。

## 4. 快速启动

### 4.1 一键启动（Windows PowerShell）

```powershell
cd system
.\run.ps1
```

脚本会自动：

1. 检查 `.venv`，不存在则创建并安装 `requirements.txt`；
2. 检查 `frontend/dist`，不存在则执行 `npm install && npm run build`；
3. 启动 `http://127.0.0.1:8000` 并打开浏览器。

首次启动约 10 秒后会出现第一条模拟跌倒告警：301 房间场景每 40 秒重演一次跌倒，同摄像头 60 秒去重，约 80 秒产生一条新告警；当该路未处置告警达到 5 条时暂停新增，处置后自动恢复，避免演示时堆积成“告警风暴”。

### 4.2 手动启动

```powershell
cd system
python -m venv .venv --system-site-packages
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

cd frontend
npm install
npm run build

cd ..\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

开发模式（前端热更新）：

```powershell
# 终端 1
cd system\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 终端 2
cd system\frontend
npm run dev
# 打开 http://127.0.0.1:5173
```

### 4.3 演示账号

| 角色 | 用户名 | 密码 | 权限 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `admin123` | 全部功能、阈值、摄像头配置 |
| 护理员 | `nurse` | `nurse123` | 监控、告警处置、记录查询 |

### 4.4 打不开网站怎么办

服务不是 Windows 服务，不会开机自启；**关闭启动窗口或重启电脑后，网站就会打不开**。按下面顺序排查：

1. 看服务是否在运行：浏览器打开 `http://127.0.0.1:8000/api/health`，正常应返回 `{"status":"ok",...}`。连接被拒绝说明服务没启动。
2. 回到项目根目录，双击 **`启动系统.bat`**，等待 10 秒左右，脚本会自动打开浏览器。启动窗口不要关，关了服务就停。
3. 地址必须是 `http://127.0.0.1:8000`，不要用 `5173`（那是开发模式端口），也不要直接双击 `frontend/dist/index.html`。
4. 端口被占用时，在 PowerShell 执行 `Get-NetTCPConnection -LocalPort 8000` 查看 PID，结束旧进程，或 `.\run.ps1 -Port 8001` 换端口。
5. 手机/平板访问：确保与电脑在同一局域网，用 `http://<电脑IP>:8000`，例如 `http://10.104.70.94:8000`；首次访问需在 Windows 防火墙中允许 Python。

## 5. 使用真实摄像头 / 真实 YOLO 权重

### 5.1 接入 RTSP

在「系统设置 → 摄像头与区域 → 配置」中把视频源改为：

```text
rtsp://user:password@192.168.1.10:554/Streaming/Channels/101
```

保存后该路自动重启。默认加载 `backend/weights/fall_v1.pt`；若该文件不存在则回退到 `yolov8n.pt` 并自动下载。若机器无外网，请提前把权重放到 `backend/weights/` 并把 `YOLO_MODEL` 设为绝对路径。

### 5.2 使用已训练的二分类模型

本次训练使用 Ultralytics Platform 的 `merged-fall-dataset-yolo`：

- 原始 17,905 张，类别 `0 fall / 1 non-fall`
- 按源序列重划分并移除跨 split 重复后：train 12,841 / val 1,294 / test 2,687
- YOLOv8n，40 epochs，640 输入，RTX 4060 Laptop
- 测试集实测：**mAP50 0.830，mAP50-95 0.519，P 0.835，R 0.781**
- fall 类：mAP50 0.878，mAP50-95 0.574；non-fall 类：0.781 / 0.463

权重已放在 `backend/weights/fall_v1.pt`，默认自动加载。也可显式覆盖：

```powershell
$env:YOLO_MODEL="weights/fall_v1.pt"
$env:YOLO_DEVICE="0"   # 需安装 CUDA 版 PyTorch；CPU 环境保持 cpu
```

完整指标、数据清洗过程与限制见 `training/runs/merged_fall_yolov8n_640/REPORT.md`。如果要改成 5 类姿态模型，重新训练后用 `YOLO_MODEL` 指向新权重即可，检测器会自动识别类别；跌倒判定仍由轨迹状态机完成。

### 5.3 调整判定阈值

「系统设置」页可实时修改：

- `score_confirm`：确认评分阈值，默认 0.72
- `drop_speed`：下落速度阈值（身高/秒），默认 1.05
- `drop_ratio`：重心下降比，默认 0.26
- `lying_seconds`：卧地持续时长，默认 0.9 s
- `cooldown_seconds` / `dedupe_seconds`：同一轨迹冷却 / 同摄像头去重

阈值保存在 `settings` 表，修改后立即作用于所有运行中的 worker。

## 6. 数据库

默认 SQLite：`data/fall_guard.db`。切换 MySQL：

```powershell
$env:DATABASE_URL="mysql+pymysql://root:password@127.0.0.1:3306/fall_guard?charset=utf8mb4"
```

需要额外安装 `pymysql`。首次启动自动建表并写入种子数据。核心表：`users`、`cameras`、`elders`、`alarms`、`alarm_logs`、`settings`、`model_versions`。

## 7. API 一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login` | 登录，返回 HMAC token |
| GET | `/api/cameras` | 摄像头列表与运行状态 |
| GET | `/api/cameras/{id}/stream?token=` | MJPEG 实时流 |
| GET | `/api/cameras/{id}/snapshot?token=` | 当前帧抓拍 |
| GET | `/api/alarms` | 告警分页/筛选 |
| POST | `/api/alarms/{id}/ack` | 接单 |
| POST | `/api/alarms/{id}/arrive` | 到场 |
| POST | `/api/alarms/{id}/close` | 完成处置 |
| POST | `/api/alarms/{id}/false` | 标记误报 |
| GET | `/api/stats/summary` | 今日概览 |
| GET | `/api/stats/trend?days=7` | 趋势 |
| GET | `/api/stats/hours` / `levels` / `zones` | 分布 |
| PUT | `/api/settings` | 修改阈值（管理员） |
| GET | `/api/evidence/{day}/{file}?token=` | 告警证据图 |
| WS | `/ws/alarms?token=` | 实时告警推送 |

Swagger：`http://127.0.0.1:8000/docs`。

## 8. 测试

```powershell
cd system\backend
..\.venv\Scripts\python.exe -m pytest -q
```

当前 14 个用例覆盖：

- 快速跌倒触发确认、同一次跌倒只告警一次；
- 缓慢坐下不告警；
- 床位区域抑制倒地误报；
- 同一摄像头未处置告警达到上限后不再新增（防告警风暴）；
- 登录、鉴权、角色权限；
- 摄像头列表、设置读写；
- 告警接单→到场→关闭全流程；
- 统计接口与证据鉴权。

前端可用 headless Chrome 做页面回归：

```powershell
cd system\frontend
node scripts/ui_check.mjs
```

截图输出到 `data/screens/`，控制台错误写入 `console.txt`。

## 9. 已知限制

1. 默认演示画面是**合成场景**，不是真实摄像头；人物与跌倒过程为程序绘制，仅用于演示链路。
2. 当前训练的是 2 类 `fall / non-fall` 模型，数据包含室外运动与实验室场景，和养老院固定机位仍有域偏移；测试集指标不能直接当作养老院实测。5 类姿态模型尚未训练。
3. 本机若只有 CPU，YOLOv8n 单帧推理约 0.9 s（实测 `bus.jpg`、640 输入）；接入真实 RTSP 时建议把 `target_fps` 调到 2—3，或使用 GPU（RTX 3060 级别即可实时处理多路）。演示场景不经过 YOLO，所以 CPU 上也能保持 8 FPS。
4. IoU 跟踪在多人重叠时可能发生短时 ID 切换，后续可替换 ByteTrack。
5. 告警截图已做 token 鉴权，但演示环境仍建议只在内网运行；正式部署需加 HTTPS、审计与视频脱敏。
6. 未实现 10 秒事件短视频合成；当前留存告警瞬间截图，`clip_path` 预留。

## 10. 与论文的对应关系

| 论文内容 | 代码位置 |
| --- | --- |
| 需求分析 16 项功能 | `api/`、`frontend/src/views/` |
| 10 个功能模块 | `services/` 分层 |
| YOLOv8 检测 | `services/detector.py` |
| 轨迹与跟踪 | `services/tracker.py` |
| 短时序判定 | `services/fall_logic.py` |
| 分级告警 / 数据表 | `services/alerts.py`、`models.py` |
| 界面与部署 | `frontend/`、`run.ps1` |
| 测试与结果 | `tests/`、`data/screens/` |

> 说明：系统所有指标（mAP、召回率、FPS、误报率）必须用你的实际训练与试运行数据替换，仓库内不包含任何伪造指标。

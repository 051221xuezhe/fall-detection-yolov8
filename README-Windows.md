# Windows ECS 部署说明（真实视频，不用 demo）

本项目在 Windows 云服务器上以 CPU 运行 YOLOv8n，读取本地视频文件作为摄像头源。适合答辩演示、单路视频；不适合多路实时视频。

## 1. 服务器要求

- Windows Server 2019/2022 或 Windows 10/11
- 2 核 4G 以上，建议 4 核 8G
- 不需要 GPU；有 GPU 更好，但本包按 CPU 配置
- 磁盘至少 20G（Python 依赖约 2–3G）

## 2. 安装 Python

安装 Python 3.10/3.11/3.12（64 位），安装时勾选 **Add Python to PATH**。

验证：

```powershell
python --version
```

## 3. 解压并启动

把本包解压到例如 `C:\fall-guard`，目录应包含：

```text
C:\fall-guard\
├─ system\
│  ├─ backend\
│  ├─ frontend\dist\
│  ├─ data\videos\
│  └─ start_ecs.ps1
└─ README-Windows.md
```

右键 PowerShell 以管理员身份运行：

```powershell
cd C:\fall-guard\system
powershell -ExecutionPolicy Bypass -File .\start_ecs.ps1
```

首次启动会自动创建 `.venv` 并安装依赖，约 5–15 分钟。看到 `Uvicorn running on http://0.0.0.0:8000` 即成功。

## 4. 放真实视频

把视频放到：

```text
C:\fall-guard\system\data\videos\fall.mp4
```

建议 H.264 MP4、720p 或 1080p、25/30 fps、时长 20–60 秒，画面里能完整看到“站立/行走 → 跌倒 → 卧地”的过程。不要用 301 合成演示画面。

登录系统后：

1. 系统设置 → 摄像头与区域 → 301 房间 → 配置；
2. 视频源填：

   ```text
   C:/fall-guard/system/data/videos/fall.mp4
   ```

   用正斜杠，避免 JSON 转义问题；
3. 保存并重启该路检测；
4. 把处理帧率调到 `2` 或 `3`（CPU 不要设 8）；
5. 打开实时监控，确认画面来自视频文件而不是合成场景。

## 5. 开放公网端口

云厂商安全组放行 TCP `8000`；Windows 防火墙放行：

```powershell
New-NetFirewallRule -DisplayName "FallGuard 8000" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Private,Public
```

手机用流量访问：

```text
http://公网IP:8000
```

账号：`admin / admin123`、`nurse / nurse123`。上线前务必改掉默认密码。

## 6. 保持后台运行

`start_ecs.ps1` 的窗口关掉服务就停。建议用 Windows 任务计划程序创建“计算机启动时”任务：

- 程序：`powershell.exe`
- 参数：`-ExecutionPolicy Bypass -File C:\fall-guard\system\start_ecs.ps1`
- 起始于：`C:\fall-guard\system`
- 勾选“不管用户是否登录都要运行”

或者用 NSSM 把 `uvicorn` 注册成 Windows 服务。

## 7. CPU 性能说明

CPU 推理 YOLOv8n 会比 GPU 慢很多，视频播放可能明显慢于原速。这是正常的，不要把它说成实时 FPS。答辩时如实说明：

- 当前为 CPU 单路视频演示；
- 模型是 fall / non-fall 二分类；
- 端到端时延、FPS、事件级误报率以实际测试为准，未实测就不填。

如果要求流畅多路，建议换 GPU ECS，或把推理放回院内 GPU 工作站。

## 8. 安全提醒

- 不要长期用 `admin123` 公网暴露；
- 只开 8000（临时）或 80/443（域名 + HTTPS），不要暴露 RDP 给所有人；
- 视频和证据图只放演示素材，不要放真实老人影像；
- 演示结束关闭 ECS 安全组端口或停机。

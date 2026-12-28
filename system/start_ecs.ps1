param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# CPU-only ECS: smaller input size and a lower processing frame rate.
$env:YOLO_MODEL = "weights/fall_v1.pt"
$env:YOLO_DEVICE = "cpu"
$env:YOLO_IMGSZ = "512"
$env:TARGET_FPS = "3"

Write-Host "启动模式：真实视频文件 + CPU 推理" -ForegroundColor Cyan
Write-Host "若视频很卡，把系统设置里的处理帧率降到 2，或把 YOLO_IMGSZ 改为 416。" -ForegroundColor Yellow

& (Join-Path $root "run.ps1") -Port $Port -NoBrowser

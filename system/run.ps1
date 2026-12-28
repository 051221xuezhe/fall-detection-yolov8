param(
  [int]$Port = 8000,
  [switch]$Dev,
  [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
  Write-Host "[1/3] 创建 Python 虚拟环境..." -ForegroundColor Cyan
  python -m venv (Join-Path $root ".venv") --system-site-packages
  & $python -m pip install --disable-pip-version-check -r (Join-Path $root "backend\requirements.txt")
}

if ($Dev) {
  Write-Host "[dev] 后端 http://127.0.0.1:$Port ，前端 http://127.0.0.1:5173" -ForegroundColor Cyan
  Start-Process -FilePath $python `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "$Port" `
    -WorkingDirectory (Join-Path $root "backend")
  Push-Location (Join-Path $root "frontend")
  npm run dev
  Pop-Location
  exit
}

if (-not (Test-Path (Join-Path $root "frontend\dist\index.html"))) {
  Write-Host "[2/3] 构建前端..." -ForegroundColor Cyan
  Push-Location (Join-Path $root "frontend")
  npm install --no-audit --no-fund
  npm run build
  Pop-Location
}

if (-not $NoBrowser) {
  Start-Process "http://127.0.0.1:$Port"
}

Write-Host "[3/3] 启动后端 http://127.0.0.1:$Port" -ForegroundColor Green
Push-Location (Join-Path $root "backend")
& $python -m uvicorn app.main:app --host 0.0.0.0 --port $Port
Pop-Location

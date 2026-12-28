param(
  [switch]$NoBrowser
)

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$url = "http://127.0.0.1:8000"
$running = $false

try {
  $health = Invoke-RestMethod -Uri "$url/api/health" -TimeoutSec 2
  $running = ($health.status -eq "ok")
} catch {
  $running = $false
}

if (-not $running) {
  Write-Host "服务未运行，正在启动..." -ForegroundColor Cyan
  Start-Process -FilePath "powershell.exe" `
    -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$root\system\run.ps1`"", "-NoBrowser") `
    -WorkingDirectory "$root\system"
  Start-Sleep -Seconds 7
} else {
  Write-Host "服务已在运行：$url" -ForegroundColor Green
}

if (-not $NoBrowser) {
  Start-Process $url
}
Write-Host "系统地址：$url" -ForegroundColor Green
Write-Host "登录账号：admin / admin123    护理员：nurse / nurse123"

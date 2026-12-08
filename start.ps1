$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$serverUrl = "http://127.0.0.1:8000"
$browserJob = Start-Job -ScriptBlock {
    param($url)
    Start-Sleep -Seconds 1
    Start-Process $url
} -ArgumentList $serverUrl

try {
    Write-Host "正在启动房价线性回归实验台..."
    Write-Host "浏览器地址：$serverUrl"
    Write-Host "按 Ctrl+C 停止服务。"
    python app.py
}
finally {
    Remove-Job $browserJob -Force -ErrorAction SilentlyContinue
}

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$serverUrl = "http://127.0.0.1:8000"
$browserJob = Start-Job -ScriptBlock {
    param($url)
    Start-Sleep -Seconds 1
    Start-Process $url
} -ArgumentList $serverUrl

try {
    Write-Host "Starting HouseFit..."
    Write-Host "URL: $serverUrl"
    Write-Host "Press Ctrl+C to stop the server."
    python app.py
}
finally {
    Remove-Job $browserJob -Force -ErrorAction SilentlyContinue
}

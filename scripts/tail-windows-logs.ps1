$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $Root "logs"

if (!(Test-Path $LogDir)) {
  Write-Host "Log klasörü yok: $LogDir"
  exit 0
}

$Latest = Get-ChildItem $LogDir -Filter "*.log" | Sort-Object LastWriteTime -Descending | Select-Object -First 1

if (!$Latest) {
  Write-Host "Log dosyası bulunamadı."
  exit 0
}

Get-Content $Latest.FullName -Tail 120 -Wait

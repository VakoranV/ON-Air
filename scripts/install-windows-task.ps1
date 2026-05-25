$ErrorActionPreference = "Stop"

$TaskName = "ON AIR Discord Bot"
$ScriptPath = Join-Path $PSScriptRoot "start-windows-bot.ps1"

$Action = New-ScheduledTaskAction `
  -Execute "powershell.exe" `
  -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$ScriptPath`""
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -RunLevel Highest

Register-ScheduledTask `
  -TaskName $TaskName `
  -Action $Action `
  -Trigger $Trigger `
  -Principal $Principal `
  -Description "ON AIR Discord stream notification bot" `
  -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "Kuruldu ve başlatıldı: $TaskName"

param(
    [string]$Python = (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
$TaskName = 'Project Nova Bounded Learning'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    exit
}
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Python was not found at $Python"
}
$Python = (Resolve-Path -LiteralPath $Python).Path
$Script = Join-Path $PSScriptRoot 'auto_learn.py'
$Action = New-ScheduledTaskAction -Execute $Python -Argument "`"$Script`" --train --max-pages 15 --max-practice 2 --timeout 900" -WorkingDirectory $PSScriptRoot
$Trigger = New-ScheduledTaskTrigger -Daily -At '03:00'
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description 'Bounded Nova reading and gated byte-model training' -Force | Out-Null
Write-Output "Scheduled $TaskName daily at 03:00."

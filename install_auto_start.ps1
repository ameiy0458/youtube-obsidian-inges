$ErrorActionPreference = "Stop"

$taskName = "YouTubeToObsidianLocalService"
$projectRoot = $PSScriptRoot
$venvPythonw = Join-Path $projectRoot ".venv\Scripts\pythonw.exe"
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$server = Join-Path $projectRoot "local_service\server.py"

if (Test-Path -LiteralPath $venvPythonw) {
    $python = $venvPythonw
} elseif (Test-Path -LiteralPath $venvPython) {
    $python = $venvPython
} else {
    throw "Python virtual environment not found. Run setup_windows.ps1 first."
}

if (-not (Test-Path -LiteralPath $server)) {
    throw "Server script not found: $server"
}

$existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -ne $existingTask) {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
}

$action = New-ScheduledTaskAction -Execute $python -Argument "-m local_service.server" -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Starts the local YouTube to Obsidian transcription service when Windows logs in." `
    -Force | Out-Null

Start-ScheduledTask -TaskName $taskName

Write-Output "Installed and started scheduled task: $taskName"
Write-Output "Service URL: http://127.0.0.1:8765"

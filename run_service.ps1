$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$server = Join-Path $projectRoot "local_service\server.py"

if (Test-Path -LiteralPath $venvPython) {
    $python = $venvPython
} else {
    $python = "python"
}

if (-not (Test-Path -LiteralPath $server)) {
    throw "Server script not found: $server"
}

& $python -m local_service.server

$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$venv = Join-Path $projectRoot ".venv"
$python = "python"

if (-not (Get-Command $python -ErrorAction SilentlyContinue)) {
    throw "Python was not found. Install Python 3.10+ first."
}

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Warning "ffmpeg was not found on PATH. Install ffmpeg or run install_easy.ps1."
}

if (-not (Test-Path -LiteralPath $venv)) {
    & $python -m venv $venv
}

$venvPython = Join-Path $venv "Scripts\python.exe"
& $venvPython -m ensurepip --upgrade
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $projectRoot "requirements.txt")

Write-Output "Setup complete."
Write-Output "Run .\run_service.ps1 to start the local service."

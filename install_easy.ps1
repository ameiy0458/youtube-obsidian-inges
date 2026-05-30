$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$extensionPath = Join-Path $projectRoot "extension"
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcutPath = Join-Path $desktop "YouTube Obsidian Ingest.lnk"

function Write-Step($message) {
    Write-Output ""
    Write-Output "==> $message"
}

function Ensure-WingetPackage($commandName, $packageId, $displayName) {
    if (Get-Command $commandName -ErrorAction SilentlyContinue) {
        Write-Output "$displayName found."
        return
    }

    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "$displayName was not found and winget is not available. Install $displayName manually, then rerun this script."
    }

    Write-Output "$displayName not found. Installing with winget..."
    winget install --id $packageId --silent --accept-package-agreements --accept-source-agreements
}

function Find-Chrome {
    $candidates = @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:LocalAppData\Google\Chrome\Application\chrome.exe"
    )

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
    }

    $cmd = Get-Command chrome.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }

    return $null
}

Write-Step "Checking required files"
if (-not (Test-Path -LiteralPath $extensionPath)) {
    throw "Extension folder not found: $extensionPath"
}

Write-Step "Checking/installing Python"
Ensure-WingetPackage "python" "Python.Python.3.12" "Python"

Write-Step "Checking/installing ffmpeg"
Ensure-WingetPackage "ffmpeg" "Gyan.FFmpeg" "ffmpeg"

Write-Step "Installing Python dependencies"
& (Join-Path $projectRoot "setup_windows.ps1")

Write-Step "Installing auto-start background service"
& (Join-Path $projectRoot "install_auto_start.ps1")

Write-Step "Creating Chrome shortcut with the local extension enabled"
$chrome = Find-Chrome
if (-not $chrome) {
    Write-Output "Chrome was not found. Install Chrome, then load the extension manually or rerun this script."
} else {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $chrome
    $shortcut.Arguments = "--load-extension=`"$extensionPath`" https://www.youtube.com"
    $shortcut.WorkingDirectory = Split-Path $chrome
    $shortcut.IconLocation = "$chrome,0"
    $shortcut.Description = "Open Chrome with youtube-obsidian-ingest enabled."
    $shortcut.Save()
    Write-Output "Shortcut created: $shortcutPath"
}

Write-Step "Done"
Write-Output "Open the desktop shortcut: YouTube Obsidian Ingest"
Write-Output "Then open extension options, fill your DeepSeek API key and Obsidian vault path, and click Check local service."


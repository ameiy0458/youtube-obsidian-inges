$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$extensionPath = Join-Path $projectRoot "extension"

$chromeCandidates = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LocalAppData\Google\Chrome\Application\chrome.exe"
)

$chrome = $chromeCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (-not $chrome) {
    $cmd = Get-Command chrome.exe -ErrorAction SilentlyContinue
    if ($cmd) {
        $chrome = $cmd.Source
    }
}

if (-not $chrome) {
    throw "Chrome was not found."
}

Start-Process -FilePath $chrome -ArgumentList @("--load-extension=`"$extensionPath`"", "https://www.youtube.com")


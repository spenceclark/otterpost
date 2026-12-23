# Run from a fresh PowerShell session. Only this script's random project is reset.
param(
    [ValidateSet("01", "02", "03a", "03b", "04a", "04b")]
    [string[]] $Scenes = @("01", "02", "03a", "03b", "04a", "04b"),
    [ValidateRange(1024, 65535)] [int] $Port = 18797
)
$ErrorActionPreference = "Stop"
function Invoke-CaptureCommand {
    param([string] $Program, [string[]] $Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
Push-Location (Join-Path $PSScriptRoot "../..")
try {
    foreach ($tool in "node", "ffmpeg", "ffprobe", "docker") {
        Get-Command $tool -ErrorAction Stop | Out-Null
    }
    if (-not (Test-Path "web/node_modules/@playwright/test")) { throw "Install web dependencies first" }
    $id = [guid]::NewGuid().ToString("N")
    $env:COMPOSE_PROJECT_NAME = "otterpost_takes_${id}_check"
    $env:OTTERPOST_TAKES_DIR = "dist/takes-$id/recording"
    $env:OTTERPOST_PORT = "$Port"
    $env:OTTERPOST_URL = "http://127.0.0.1:$Port"
    $env:OTTERPOST_E2E = "1"
    $env:OTTO_ENABLED = "true"
    $env:COMPOSE_PROFILES = "otto"
    $env:MODEL_PROVIDER = "scripted"
    $env:LANGSMITH_TRACING = "false"
    $env:LANGSMITH_API_KEY = ""
    $env:OPENROUTER_API_KEY = ""
    $env:EXCLUDED_EVENTS = ""
    $env:COURIER_WEBHOOK_SECRET = "otterpost-disposable-integration-only-key"
    Write-Output "Capture directory $env:OTTERPOST_TAKES_DIR"
    $env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
    Invoke-CaptureCommand docker @("compose", "build", "bff", "otto")
    foreach ($version in "frozen", "12.1") {
        $selected = @($Scenes | Where-Object { ($_ -eq "04b") -eq ($version -eq "12.1") })
        if ($selected.Count -eq 0) { continue }
        $manifest = if ($version -eq "frozen") { "docs/vendor-release.json" } else { "docs/vendor-12.1-release.json" }
        $release = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
        $image = docker image inspect --format '{{.Id}}' $release.tag
        if ($LASTEXITCODE -ne 0 -or $image -ne $release.local_image_id) { throw "Check the recorded vendor image for $version" }
        $env:COMPOSE_FILE = "compose.yaml;compose.$version.yaml"
        try {
            Invoke-CaptureCommand docker @("compose", "up", "-d", "--no-build", "--wait", "--wait-timeout", "180")
            foreach ($scene in $selected) {
                Invoke-CaptureCommand node @("web/capture/record.mjs", $scene)
            }
        } finally {
            if ($env:COMPOSE_PROJECT_NAME -eq "otterpost_takes_${id}_check") {
                Invoke-CaptureCommand docker @("compose", "down", "--volumes")
            }
        }
    }
    if (@($Scenes | Sort-Object -Unique).Count -eq 6) {
        Invoke-CaptureCommand node @("web/capture/catalog.mjs")
    }
    Write-Output "Saved $env:OTTERPOST_TAKES_DIR"
} finally {
    Pop-Location
}

# Run from a disposable, already running local investigation project.
# Each case uses the real provider and an in-memory copy of synthetic state.
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()]
    [string]$Run = (Get-Date -Format 'yyyyMMdd-HHmmss')
)
$ErrorActionPreference = 'Stop'
$project = [string]$env:COMPOSE_PROJECT_NAME
$allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
if ($Run.Trim(($allowed + "-").ToCharArray()).Length) { throw "Invalid run label" }
if ($env:OTTERPOST_CAMPAIGN -ne '1' -or
    -not $project.StartsWith("otterpost_") -or -not $project.EndsWith("_check") -or
    $project.Length -le 16 -or $project.Trim($allowed.ToCharArray()).Length -or
    $env:COMPOSE_FILE -ne 'compose.yaml;compose.frozen.yaml;compose.investigations.yaml' -or
    $env:MODEL_PROVIDER -ne 'openrouter' -or $env:LIVE_SMS_ENABLED -ne 'false') {
    throw 'Select a disposable frozen investigation project with simulated SMS and explicitly enable the paid campaign.'
}
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $profile = docker compose exec -T backend printenv SMS_PROVIDER LIVE_SMS_ENABLED
    if ($LASTEXITCODE -ne 0 -or ($profile -join ',') -ne 'simulated,false') { throw 'Simulated provider required' }
    $model = docker compose exec -T otto printenv INVESTIGATIONS MODEL_PROVIDER MODEL_ID
    if ($LASTEXITCODE -ne 0 -or ($model -join ',') -ne 'simulated,openrouter,deepseek/deepseek-v4.1-flash-1214') {
        throw 'Unexpected model or investigation profile'
    }
    $out = Join-Path 'docs/evaluation' $Run
    if (Test-Path -LiteralPath $out) { throw "Run $Run already exists. Supply a fresh -Run name." }
    New-Item -ItemType Directory -Path $out | Out-Null
    $failed = @()
    $suites = @('investigation_choices','investigation_conversations','investigation_scorecard')
    foreach ($suite in $suites) {
        docker compose cp "evals/$suite.py" "otto:/tmp/$suite.py"
        if ($LASTEXITCODE -ne 0) { throw "Unable to stage $suite" }
    }
    foreach ($suite in $suites) {
        $log = Join-Path $out "$suite.jsonl"
        $lines = docker compose exec -T -e OTTERPOST_CAMPAIGN=1 otto python -Bu "/tmp/$suite.py"
        $exit = $LASTEXITCODE
        $lines | ForEach-Object { if ($_.StartsWith('{')) { $_ } else { @{event=$_} | ConvertTo-Json -Compress } } | Set-Content -LiteralPath $log -Encoding UTF8
        Write-Output "$suite $exit · $log"
        if ($exit -ne 0) { $failed += $suite }
    }
    if ($failed.Count) { throw ('Failed suites — ' + ($failed -join ', ')) }
} finally {
    Pop-Location
}

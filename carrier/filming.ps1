# Run from the repository root in a fresh, dedicated PowerShell session.
# This sets process variables only. It never starts a tunnel or sends a text.
$settings = Join-Path (Get-Location) ".env.twilio.local"
if (!(Test-Path -LiteralPath $settings -PathType Leaf)) {
    throw "Create .env.twilio.local as described in docs/sms.md."
}
$env:COMPOSE_PROJECT_NAME = "otterpost_live_sms"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;compose.story.yaml;compose.twilio.yaml;compose.tunnel.yaml"
$env:COMPOSE_ENV_FILES = if (Test-Path -LiteralPath ".env") { ".env,.env.twilio.local" } else { ".env.twilio.local" }
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "openrouter"
$env:OTTERPOST_PORT = "18593"
$env:LIVE_SMS_ENABLED = "false"
# With a named tunnel, its token and address come from .env.tunnel.local.
# Without one, set the temporary address before turning sending on.
$named = Test-Path -LiteralPath ".env.tunnel.local"
if ($named) {
    $env:COMPOSE_FILE += ";compose.named-tunnel.yaml"
    $env:COMPOSE_ENV_FILES += ",.env.tunnel.local"
    Remove-Item Env:TWILIO_PUBLIC_ORIGIN -ErrorAction SilentlyContinue
} else {
    $env:TWILIO_PUBLIC_ORIGIN = "https://demo.example.org"
}
# Never load the account secrets into PowerShell variables. Compose reads
# the private file. Normalise bare UK numbers in memory for this session.
foreach ($key in @("TWILIO_FROM_NUMBER", "LIVE_SMS_ALLOWLIST")) {
    $value = Get-Content -LiteralPath $settings | Where-Object { $_ -match "^$key=" }
    if ($value -isnot [string] -or $value -notmatch "^$key=\+?(44[1-9][0-9]{9})$") {
        throw "Set one UK number in $key with country code 44 and no spaces."
    }
    [Environment]::SetEnvironmentVariable($key, "+" + $Matches[1], "Process")
}

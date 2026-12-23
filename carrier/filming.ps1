# Run from the repository root in a fresh, dedicated PowerShell session.
# This sets process variables only. It never starts a tunnel or arms a send.
$settings = Join-Path (Get-Location) ".env.twilio.local"
if (!(Test-Path -LiteralPath $settings -PathType Leaf)) {
    throw "Create .env.twilio.local as described in docs/sms.md."
}
$env:COMPOSE_PROJECT_NAME = "otterpost_ie1_film"
$env:COMPOSE_FILE = "compose.yaml;compose.twilio.yaml;compose.tunnel.yaml"
$env:COMPOSE_ENV_FILES = ".env.twilio.local"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_PORT = "18593"
$env:LIVE_SMS_ENABLED = "false"
$env:LIVE_SMS_ARM_ID = ""
$otterpostSmsCapSetting = Get-Content -LiteralPath $settings | Where-Object { $_ -match '^SMS_DAILY_SEGMENT_LIMIT=' }
if ($null -eq $otterpostSmsCapSetting) {
    $env:SMS_DAILY_SEGMENT_LIMIT = "1"
} elseif ($otterpostSmsCapSetting -is [string] -and $otterpostSmsCapSetting -match '^SMS_DAILY_SEGMENT_LIMIT=([1-9]|10)$') {
    $env:SMS_DAILY_SEGMENT_LIMIT = $Matches[1]
} else {
    throw "Set SMS_DAILY_SEGMENT_LIMIT once to a whole number from 1 to 10."
}
# Temporary non-routable setup value. Replace with the actual HTTPS origin
# before bringing the backend up, even when receiving only.
$env:TWILIO_PUBLIC_ORIGIN = "https://demo.example.org"
# Never load the account secrets into PowerShell variables. Compose reads
# the private file. Normalise bare UK numbers in memory for this session.
foreach ($key in @("TWILIO_FROM_NUMBER", "LIVE_SMS_ALLOWLIST")) {
    $value = Get-Content -LiteralPath $settings | Where-Object { $_ -match "^$key=" }
    if ($value -isnot [string] -or $value -notmatch "^$key=\+?(44[1-9][0-9]{9})$") {
        throw "Set one UK number in $key with country code 44 and no spaces."
    }
    [Environment]::SetEnvironmentVariable($key, "+" + $Matches[1], "Process")
}

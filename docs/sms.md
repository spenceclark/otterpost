# Two-way SMS

## Local rehearsal

The [base stack](../compose.yaml) uses simulated phones. No Twilio account is required. Start [Otto and Dispatch](../README.md#record-three-scenes) and sign in to each portal in a separate browser profile.

1. Alex requests a delay text. Once the promise appears, close My parcel, advance to the check in Dispatch and reopen My parcel. Alex’s phone and the shared conversation should show the same text. Reply in the phone inbox. The new message appears once in the case with an SMS label.
2. Sam has two open parcels. Send a simulated message. Only Sam sees a waiting-text prompt. Choose OP-1061 and confirm the link. OP-1052 should have no copy of the message. If several messages are waiting, link them in arrival order.
3. Schedule a check on a still eligible parcel. Choose **Stop texts for all parcels** from either of Sam’s active cases. The outstanding check is cancelled. Alex is unaffected. Use a fresh fixture to repeat this scene.

## Synthetic signed requests

Start in the repository root in a new PowerShell session. The [test overlay](../evals/compose.sms.yaml) uses fake credentials, an example HTTPS origin and an ephemeral loopback database port. The running app cannot submit texts. The .NET release test substitutes a local HTTP handler in its own process. The last assertion exercises persistent STOP, so use a new disposable project per run.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_sms_$([guid]::NewGuid().ToString('N'))_check"
$env:COMPOSE_FILE = "compose.yaml;evals/compose.sms.yaml"
$env:OTTERPOST_PORT = "18474"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
$env:OTTERPOST_SMS_FIXTURE = "1"
$env:COURIER_WEBHOOK_SECRET = [guid]::NewGuid().ToString("N")
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:LANGSMITH_API_KEY = ""
$env:OPENROUTER_API_KEY = ""
dotnet build
docker compose up --build --wait --wait-timeout 120
uv run pytest evals/test_twilio.py -v -s
docker compose down --volumes
```

## Filming setup

Keep a separate, persistent project and database for the author's opted-in handset. Keep both portals, credentials, demo controls and internal services private. Check [UK registration and number eligibility](https://www.twilio.com/en-us/guidelines/gb/regulatory) and confirm the UK number supports two-way SMS before filming. Keep any real messages synthetic. A reply becomes part of the shared case and can be processed by the configured model.

Use `docker compose -f compose.yaml -f compose.twilio.yaml` for **every** operation on this project. The [overlay](../compose.twilio.yaml) selects the filming environment. Start with sending off. Supply secrets to the platform through the server environment. Avoid printing rendered Compose settings.

| Setting | Purpose |
| --- | --- |
| `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN` | Dedicated account and signing credential |
| `TWILIO_PUBLIC_ORIGIN` | Public HTTPS origin with no path, query or fragment |
| `TWILIO_FROM_NUMBER` | Two-way UK number in international format beginning +44 |
| `LIVE_SMS_ALLOWLIST` | Exactly one opted-in handset in E.164 format |
| `TWILIO_CUSTOMER` | One demo customer, `alex` or `sam` |
| `LIVE_SMS_ENABLED` | Defaults to `false`. Inbound messages and callbacks still work. |
| `LIVE_SMS_ARM_ID` | A new UUID for one authorised submission across restarts |
| `SMS_DAILY_SEGMENT_LIMIT` | Defaults to 1. Allowed range 1–10 per UTC day across this database. |

Publish only the following POST routes behind HTTPS. Forward the paths and original form parameters intact, use an allowed internal Host such as `backend` and preserve `X-Twilio-Signature`. The platform [validates the signature](https://www.twilio.com/docs/usage/webhooks/webhooks-security) with the Twilio SDK against the configured public URL. It ignores forwarded host headers.

- Configure the number's incoming message webhook as `/hooks/twilio/inbound`. The platform checks the receiving number, account and sender. An unknown sender gets the same empty TwiML as an accepted message. Signed STOP, including the provider opt-out flag, applies across the account. START does not override a stored opt-out.
- Each submission sets its own `/hooks/twilio/status/{notificationId}` URL. Keep it reachable while receipts are outstanding. The platform checks both numbers and the account and binds the first provider SID to the notification.

### Release one approved message

When ready for an authorised take, set `LIVE_SMS_ENABLED=true` and a fresh `LIVE_SMS_ARM_ID`, recreate the backend and confirm **Live SMS · real phone**. The customer must opt in for the current enrolment. Changes to the account, number, customer or signing credential invalidate prior consent. Advance to the promised check. This can queue work. Dispatch must review the case and masked destination and choose **Review live SMS**, then **Send one live SMS**. CI, replay and integration flags block live startup.

The only outbound text is a fixed single GSM segment. The platform rechecks assignment, consent, generation, fresh tracking and the UTC limit under the same lock used by cancellations. It consumes the authorisation and reserves spend before contacting Twilio. To disarm, restore `LIVE_SMS_ENABLED=false`, clear the arm and recreate the backend with the same overlay. STOP and disarming cannot recall a submission already in flight.

### Recovery

The commitment becomes consumed at reservation. Read `sms_status` to determine the [provider outcome](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status). An uncertain submission uses its segment and is never automatically retried. Wait for the signed callback, then consult provider records if it remains uncertain. Do not re-arm as a retry. Duplicate receipts have no additional effect. Delivered phone status cannot close a parcel investigation.

Keep the original enrolment and database intact for reconciliation. Do not run the recording reset, remove volumes or rotate the enrolment during an outstanding submission. See the [migration notes](migration.md#upgrade-and-rollback) before a rollback. The local simulator and signed fixture exercise the integration without establishing account eligibility or carrier delivery.

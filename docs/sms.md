# Two-way SMS

The [shift investigation](investigations.md) uses a simulated conversation inbox at the application boundary. The original carrier and one-shot delay flow below remain separate.

The schema 12 vendor owns all sends, STOP, TwiML, signature verification, one-use grants, spend and provider receipts. FastAPI proxies only the three named provider routes, preserves bytes and forwards the original Twilio signature. The worker holds neither phone credentials nor vendor authority. A delay check may queue a text. Only an authenticated staff release can authorise carrier submission. The offline test uses a provider double. A separate IE1 rehearsal verified real delivery and a reply on 23 December 2026.

## Local rehearsal

The [base stack](../compose.yaml) uses simulated phones. No Twilio account is required. Start [Otto and Dispatch](runbook.md#record-four-scenes) and sign in to each portal in a separate browser profile.

1. Alex requests a delay text. Once the promise appears, close My parcel, advance to the check in Dispatch and reopen My parcel. Alex’s phone and the shared conversation should show the same text. Reply in the phone inbox. The new message appears once in the case with an SMS label.
2. Sam has two open parcels. Send a simulated message. Only Sam sees a waiting-text prompt. Choose OP-1061 and confirm the link. OP-1052 should have no copy of the message. If several messages are waiting, link them in arrival order.
3. Schedule a check on a still eligible parcel. Choose **Stop texts for all parcels** from either of Sam’s active cases. The outstanding check is cancelled. Alex is unaffected. Use a fresh fixture to repeat this scene.

## Synthetic signed requests

Start in the repository root in a new PowerShell session. The [test overlay](../evals/compose.sms.yaml) uses fake credentials, an example HTTPS origin and an ephemeral loopback database port. The running app cannot submit texts. The .NET release test substitutes a local HTTP handler in its own process. The last assertion exercises persistent STOP, so use a new disposable project per run.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_sms_$([guid]::NewGuid().ToString('N'))_check"
# Reuse the image built under Record three scenes.
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;evals/compose.sms.yaml"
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

The [carrier build](../carrier/Dockerfile) is an explicit vendor enhancement after the 4A.1 freeze. It applies a [small diff](../carrier/vendor.patch) to a copy of the schema 12 sources during the build. The original release, its source hashes and the full and restricted comparison profiles remain unchanged. Use [compose.twilio.yaml](../compose.twilio.yaml) with the base file for this build. Do not add the frozen overlay. The application layer receives no Twilio credentials.

The [filming clock](../carrier/FilmingClock.cs) runs inside the single vendor backend under the existing workspace lock. In filming mode with live SMS enabled, the clock advances five fictional minutes per elapsed second toward the next eligible scheduled check. It pauses without a scheduled check and stops at the deadline. A restart resumes from persisted workspace time. The earlier of the tracking poll and the due event can vary. The regular evidence and release checks still apply. UTC spend uses the database's real clock. No fixture or manual clock route is enabled. The filming overlay uses the scripted planner with tracing off.

### Private settings

Use the ignored `.env.twilio.local` file in the repository root. Keep it private and avoid printing rendered Compose settings or container environments. Enter one setting per line with no spaces around `=`. Use a dedicated two-way UK number with its messaging region set to IE1. Check [UK number eligibility](https://www.twilio.com/en-us/guidelines/gb/regulatory) and [Twilio's IE1 setup](https://www.twilio.com/docs/global-infrastructure/messaging-api-with-twilio-regions). Use only an opted-in handset and synthetic text. Messages become part of the shared case.

| Setting | Purpose |
| --- | --- |
| `TWILIO_ACCOUNT_SID` | Account identifier beginning AC |
| `TWILIO_AUTH_TOKEN` | IE1 Auth Token used to verify webhook signatures and bind enrolment |
| `TWILIO_API_KEY_SID` and `TWILIO_API_KEY_SECRET` | IE1 SK key pair for outbound requests to `api.dublin.ie1.twilio.com` |
| `TWILIO_FROM_NUMBER` | Purchased two-way UK number |
| `LIVE_SMS_ALLOWLIST` | One distinct enrolled UK handset |
| `TWILIO_CUSTOMER` | One demo customer, `alex` for the single-case rehearsal or `sam` for case selection |
| `LIVE_SMS_ENABLED` and `LIVE_SMS_ARM_ID` | Keep false and blank in the file. Authorise a single release in a dedicated shell only. |
| `SMS_DAILY_SEGMENT_LIMIT` | Daily cap across the persistent filming database in UTC. Set 1 to 10 in the private file. Defaults to 1. Each release still needs its own arm and staff action. |
| `TWILIO_PUBLIC_ORIGIN` | HTTPS origin with no path, query or fragment. Set for the current tunnel in the shell. |

### Temporary ingress

In a fresh PowerShell session at the repository root, load [filming.ps1](../carrier/filming.ps1). It selects the persistent `otterpost_ie1_film` project, sets the portal to loopback port 18593 and normalises a missing + before 44 in memory. It reads the daily cap from that file without editing it. Keep this shell separate from all tests. Do not run reset scripts or remove this project's volumes.

The next block opens a temporary [Cloudflare Quick Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/) to the [route filter](../carrier/nginx.conf). Use it only for an approved live rehearsal. Keep both portals local.

```powershell
. ./carrier/filming.ps1
docker compose up -d --no-deps hooks tunnel
docker compose logs tunnel
```

Once the tunnel has registered, copy its current HTTPS origin from the log. Replace the placeholder below. A new tunnel can change the origin, so recheck the backend and the provider configuration together.

```powershell
$env:TWILIO_PUBLIC_ORIGIN = "https://REPLACE-ME.trycloudflare.com"
docker compose up -d --build --wait --wait-timeout 150
```

Check that the public root and `/dispatch` return 404 and an unsigned POST to `/hooks/twilio/inbound` returns 403. In the IE1 number settings, record the previous SMS configuration. Use a dedicated number with no existing SMS application, webhook or fallback. Set the incoming webhook to the current origin plus `/hooks/twilio/inbound` using POST. Verify it was saved. The local portals are at http://127.0.0.1:18593 and http://127.0.0.1:18593/dispatch.

Publish only the following POST routes behind HTTPS. Route them to the BFF, preserving path, form bytes and `X-Twilio-Signature`. FastAPI uses the internal vendor origin when proxying the request. The platform [validates the signature](https://www.twilio.com/docs/usage/webhooks/webhooks-security) with the Twilio SDK against the configured public URL. It ignores forwarded host headers.

- Configure the number's incoming message webhook as `/hooks/twilio/inbound`. The platform checks the receiving number, account and sender. An unknown sender gets the same empty TwiML as an accepted message. Signed STOP, including the provider opt-out flag, applies across the account. START does not override a stored opt-out.
- Each submission sets its own `/hooks/twilio/status/{notificationId}` URL. Keep it reachable while receipts are outstanding. The platform checks both numbers and the account and binds the first provider SID to the notification.

### Release one approved message

Only for an authorised new take, check that the handset, sender, hook and remaining segment budget are correct. Arm once in the dedicated shell.

```powershell
$env:LIVE_SMS_ENABLED = "true"
$env:LIVE_SMS_ARM_ID = [guid]::NewGuid().ToString("D")
docker compose up -d --no-deps --force-recreate --wait backend
```

Reload both portals and confirm **Live SMS · real phone**. The customer must opt in for the current enrolment. Changes to the account, number, customer or signing credential invalidate prior consent. Wait for the supported clock to reach the promised check. This can queue work. Dispatch must review the case and masked destination and choose **Review live SMS**, then **Send one live SMS**. CI, replay and integration flags block live startup.

The only outbound text is a fixed single GSM segment. The platform rechecks assignment, consent, generation, fresh tracking and the UTC limit under the same lock used by cancellations. It consumes the authorisation and reserves spend before contacting Twilio. To disarm, restore `LIVE_SMS_ENABLED=false`, clear the arm and recreate the backend with the same overlay. STOP and disarming cannot recall a submission already in flight.

### Close the rehearsal

Keep the tunnel available until all outstanding callbacks and the expected reply have arrived. Verify the reply in the shared timeline and the response in the portal. Otto does not automatically text back. Disarm even if the outcome is uncertain.

```powershell
$env:LIVE_SMS_ENABLED = "false"
$env:LIVE_SMS_ARM_ID = ""
docker compose up -d --no-deps --force-recreate --wait backend
```

Restore the original incoming webhook setting in IE1, checking that the current URL is still yours before clearing it. Confirm the saved URL is empty. Run `docker compose down` without volume removal and close the dedicated shell.

### Verified carrier rehearsal

On 23 December 2026 the customer opted in through the local API and the scripted planner scheduled 18:30 London. The vendor clock reached the deadline. Dispatch released one segment using the staff command after tracking became fresh. The outbox recorded queued, sent and delivered. The signed receipt produced one public conversation entry and the parcel stayed open. One handset reply was routed to the correct case, appeared once in both portals and led to a portal response. No paid inference ran. The incoming URL was cleared, sending was disarmed and the temporary stack was removed with the database retained.

A second rehearsal used a fresh synthetic parcel (OP-1074) on the retained database. With two open parcels the signed reply waited for customer selection. Linking it to OP-1074 through the customer API produced one inbound entry in each portal and an Otto response. Both parcels retained one delivered segment and one linked reply each. The incoming URL was verified empty, sending disabled and the tunnel stopped. The live carrier used the scripted planner with tracing off. OpenRouter and private LangSmith checks ran separately with simulated phones.

For another take, allow several minutes for public DNS, verify the active hook routes and use a new eligible synthetic shipment. A successful tunnel registration alone does not establish public reachability. A consumed promise cannot send again. Keep the original cases, spend and opt-outs. When multiple parcels remain open, include customer selection in the recording.

### Recovery

The commitment becomes consumed at reservation. Read `sms_status` to determine the [provider outcome](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status). An uncertain submission uses its segment and is never automatically retried. Wait for the signed callback, then consult provider records if it remains uncertain. Do not re-arm as a retry. Duplicate receipts have no additional effect. Delivered phone status cannot close a parcel investigation.

Keep the original enrolment and database intact for reconciliation. Do not run the recording reset, remove volumes or rotate the enrolment during an outstanding submission. See the [migration notes](migration.md#upgrade-and-rollback) before a rollback. The local simulator and signed fixture exercise the integration without establishing account eligibility or carrier delivery.

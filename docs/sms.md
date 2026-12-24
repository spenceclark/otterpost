# Two-way SMS

**The application sends every text, in Otto's or a dispatcher's own words.** When OtterPost switched over, SMS sending was turned off in Logistics. Logistics holds no carrier credentials and can't text anyone.

There are two modes:

- **Simulated, the default.** Texts appear at [/phone](http://localhost:8000/phone). No Twilio account is needed.
- **Real.** One Twilio number and one allow-listed phone, belonging to one demo customer.

## How a real text works

1. Otto or a dispatcher writes a text. It is saved in the case with everything else from that turn.
2. Just before sending, the application checks consent, STOP and the daily limit again, and reserves the text in the database.
3. It calls Twilio once. If the result is unknown, it never tries again. The case shows **Delivery unconfirmed** until a signed receipt settles it.
4. Receipts update the message in both portals. If a text fails, Otto is told and decides what to do.

Replies join the same conversation. If a reply could be about more than one parcel, the customer picks one on the website, and nobody else sees the text until then.

**Consent belongs to one phone.** Agreeing to texts on the simulated phone doesn't count for a real one, and changing the number, phone or customer needs a new agreement.

**STOP is permanent.** It covers every parcel, and survives restarts and demo resets. START doesn't undo it. To use the phone again after its owner has agreed, they text START to clear Twilio's own block, and you delete the row in `application.text_optouts` and restart the application.

The code is in [api/texts.py](../backend/otterpost/api/texts.py) and [adapters/twilio.py](../backend/otterpost/adapters/twilio.py). Only the portal service has the credentials.

## Test without Twilio

The [test overlay](../evals/compose.sms.yaml) uses synthetic credentials and a [stand-in for Twilio](../evals/twilio_double.py), so nothing leaves the stack. Build the frozen Logistics image from the [runbook](runbook.md) first, and use a new PowerShell session.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_sms_$([guid]::NewGuid().ToString('N'))_check"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;evals/compose.sms.yaml"
$env:OTTERPOST_PORT = "18474"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
$env:OTTERPOST_SMS_FIXTURE = "1"
$env:MODEL_PROVIDER = "scripted"
docker compose up --build --wait --wait-timeout 120
uv run pytest evals/test_twilio.py -v
docker compose down --volumes
```

## Send to a real phone

### Settings

Put these in the ignored `.env.twilio.local` file in the repository root, one per line with no spaces around `=`. Use a two-way UK number with its messaging region set to IE1. Check [UK number eligibility](https://www.twilio.com/en-us/guidelines/gb/regulatory) and [Twilio's IE1 setup](https://www.twilio.com/docs/global-infrastructure/messaging-api-with-twilio-regions). Only use a phone whose owner has agreed.

| Setting | Purpose |
| --- | --- |
| `TWILIO_ACCOUNT_SID` | Account identifier, beginning AC |
| `TWILIO_AUTH_TOKEN` | IE1 Auth Token. Checks the signature on receipts and replies |
| `TWILIO_API_KEY_SID` and `TWILIO_API_KEY_SECRET` | IE1 key pair, beginning SK. Sends the texts |
| `TWILIO_FROM_NUMBER` | Your Twilio number |
| `LIVE_SMS_ALLOWLIST` | The one phone it may text |
| `TWILIO_CUSTOMER` | Whose phone it is, `alex` or `sam`. Sam has two open parcels, so replies ask which one |
| `SMS_DAILY_SEGMENT_LIMIT` | Segments a day in UTC, from 1 to 100. Defaults to 10 |

`LIVE_SMS_ARM_ID` is no longer used. **Otto's texts often take several segments.** A dash or curly quote cuts each segment from 160 characters to 70, and the first real one used seven.

### Start

[filming.ps1](../carrier/filming.ps1) selects the `otterpost_live_sms` project on port 18593 with the live model and sending off. A temporary [Cloudflare tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/) lets Twilio reach the two webhook routes, and a [filter](../carrier/nginx.conf) blocks everything else. Set `OPENROUTER_API_KEY` first.

```powershell
. ./carrier/filming.ps1
docker compose up -d --no-deps hooks tunnel
docker compose logs tunnel
```

Copy the HTTPS address from the log, then start everything with sending on:

```powershell
$env:TWILIO_PUBLIC_ORIGIN = "https://REPLACE-ME.trycloudflare.com"
$env:LIVE_SMS_ENABLED = "true"
docker compose up -d --build --wait --wait-timeout 200
```

Check that the public address returns 404, and that an unsigned POST to `/hooks/twilio/inbound` returns 403. The portals stay local at http://127.0.0.1:18593 and http://127.0.0.1:18593/dispatch. The header should say **Live SMS · real phone**.

Receipts work straight away. **Replies need one change in the Twilio console:** set the number's incoming message webhook to the public address plus `/hooks/twilio/inbound`, using POST. Note the old value first so you can put it back. A new tunnel gets a new address, so update both together.

Now talk to Otto as usual. Ask him to text you, then move the clock in Dispatch.

### Finish

Restore the webhook in the Twilio console, then stop the stack. Leaving out `--volumes` keeps the day's spend and any STOP.

```powershell
docker compose down
```

## Verified carrier rehearsal

**Historical, 23 December 2026.** This used Logistics' own sender and a patched build of it, both since retired. They are in Git at [`95c876b`](https://github.com/spenceclark/otterpost/tree/95c876b/carrier).

On 23 December 2026 the customer opted in through the local API and the scripted planner scheduled 18:30 London. The vendor clock reached the deadline. Dispatch released one segment using the staff command after tracking became fresh. The outbox recorded queued, sent and delivered. The signed receipt produced one public conversation entry and the parcel stayed open. One handset reply was routed to the correct case, appeared once in both portals and led to a portal response. No paid inference ran. The incoming URL was cleared, sending was disarmed and the temporary stack was removed with the database retained.

A second rehearsal used a fresh synthetic parcel (OP-1074) on the retained database. With two open parcels the signed reply waited for customer selection. Linking it to OP-1074 through the customer API produced one inbound entry in each portal and an Otto response. Both parcels retained one delivered segment and one linked reply each. The incoming URL was verified empty, sending disabled and the tunnel stopped. The live carrier used the scripted planner with tracing off. OpenRouter and private LangSmith checks ran separately with simulated phones.

For another take, allow several minutes for public DNS, verify the active hook routes and use a new eligible synthetic shipment. A successful tunnel registration alone does not establish public reachability. A consumed promise cannot send again. Keep the original cases, spend and opt-outs. When multiple parcels remain open, include customer selection in the recording.

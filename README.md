# OtterPost · Otto Pilot

[Product specification](docs/otterpost-spec.md) · [Migration inventory and evidence](docs/migration.md) · [API contract](docs/contract.md) · [Build order](docs/build-order.md)

OtterPost is a fictional UK delivery company licensing a parcel management product. We built the vendor simulation alongside Otto and generalised it after 4A. See [the amendment](docs/otterpost-amendment-01-before-4B.md) for the exercise and [the build record](docs/build-order.md) for the boundary between preparation and constrained integration.

- **Logistics** runs ASP.NET Core 10 on the private backend:8080 origin. It owns operations, authorisation, audit, tracking, public deadlines, SMS and courier receipts. The partner fixture has a separate database login.
- **OtterPost** runs [FastAPI](backend/otterpost/api/bff.py) on the public loopback port. It serves both React sites, browser sessions, scoped streams, delegation, feedback and a durable signed notification relay.
- **Otto** runs the [Deep Agents worker](backend/otterpost/agent/langchain/README.md) on a separate network with the BFF. It owns private checks, leases, checkpoints, inference spend and optional tracing. It has no vendor token. The refund peer holds only a scoped task credential.

The [verified results](docs/build-order.md#constrained-integration-evidence), [vendor release](docs/vendor-release.json) and [two subscription captures](docs/4a1-cases.json) cover 4A.1. The [capability register](docs/contract.md#capability-register) identifies the authority and fallback for each operation. 4B adds [private A2A discovery](#refund-desk-fixture) and a [repeatable staging rehearsal](docs/hosting.md). A temporary DigitalOcean deployment exercised the retained Supabase database.

Phase 5 tested the [same two journeys with and without deadline notifications](docs/phase5.md). All 20 OpenRouter trials passed. The [trial records](docs/phase5-results.json) include timings, model calls, costs and which wake-up reached Otto first. See [how to replay a flagged decision](docs/phase5.md#rehearse-a-flagged-decision) using synthetic data.

The [review results and runbook](docs/recovery-results.md) cover recovery on frozen Logistics 12 and the separate [12.1 maintenance build](docs/vendor-12.1-release.json). The default Compose command still uses the original vendor sources.

## Start locally

Run Docker Compose from the repository root. These PowerShell examples use loopback only, the synthetic fixture, a simulated clock and simulated SMS. No API key is required. The default command starts the manual desk.

```powershell
docker compose up --build --wait
```

Open [My parcel](http://localhost:8000/) and [Dispatch](http://localhost:8000/dispatch) in separate browser profiles. The [readiness probe](http://localhost:8000/health/ready) checks the application schema and vendor independently of Otto. [OpenAPI](http://localhost:8000/openapi.json) describes FastAPI. The vendor publishes its own private /openapi.json. To stop and retain data use `docker compose --profile otto down` without volume removal. If upgrading a previous checkout, follow [the migration procedure](docs/migration.md#upgrade-and-rollback) first.

### Local logins

| Account | Username | Demo password | Access |
| --- | --- | --- | --- |
| Alex Morgan | `alex` | `blue-gate` | OP-1047 |
| Sam Patel | `sam` | `river-bank` | OP-1052 and OP-1061 |
| Robin Lee | `dispatch` | `mill-lane` | All three parcels, private notes and simulator controls |

Use a separate private browser window for Dispatch to stay signed in as Alex in the
regular window. Each browser profile has one account at a time. All parcels share
the demo clock. The credentials are public fixtures and must stay local.
Sessions use an HTTP-only, SameSite Strict cookie and expire after eight real hours.
The local HTTP build sets the Secure flag only over HTTPS. API limits are per process
and client address, with 20 logins, 60 other writes and 400 reads per minute.


To start a separate integrated demo directly, use a fresh Compose project and a different loopback port. On first install the enabled profile assigns the seeded cases to the service. An existing manual assignment needs a dispatcher to return it explicitly.

```powershell
$env:COMPOSE_PROJECT_NAME="otterpost_integrated"
$env:OTTERPOST_PORT="18479"
$env:OTTO_ENABLED="true"
$env:MODEL_PROVIDER="scripted"
docker compose --profile otto up --build --wait
```

## Try the phone inbox

Open **Alex’s phone** on My parcel. Request a delay text, advance to the check in Dispatch and reply in the simulated inbox. Sam has two open parcels. Send a simulated SMS as Sam and use the parcel picker to link it to one conversation. **Stop texts for all parcels** cancels pending messages across that account.

The default stack cannot send real SMS. The [SMS runbook](docs/sms.md) covers the signed offline drill, the separate [Twilio IE1 filming build](docs/sms.md#filming-setup), and recovery from lost provider responses. The live rehearsal verified one delivery and one inbound reply with the scripted planner. Only the two signed SMS routes were public.

<a id="record-three-scenes"></a>

## Record four scenes

The [capture guide](docs/recording.md) covers the recorded clips, 4K article stills, offline preview and automated retakes. The steps below are for manual rehearsal.

Use a **separate recording stack**. Keep Logistics 12 fixed through scenes 1–3 and the first half of scene 4. Switch to 12.1 only for the replay. If the tag already points to the [recorded release](docs/vendor-release.json), keep it. On another machine the same source can yield a different local image ID as base images and SDKs change. Save the ID before starting and compare it again at the end.

```powershell
docker image inspect otterpost-logistics:12-a1 --format '{{.Id}}'
if ($LASTEXITCODE) { docker build --target desk -t otterpost-logistics:12-a1 ./platform }
$vendor = docker image inspect otterpost-logistics:12-a1 --format '{{.Id}}'
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
```

The first three scenes share this shell and use [My parcel](http://localhost:18480/) and [Dispatch](http://localhost:18480/dispatch). Each reset clears only this stack’s synthetic case history, sessions, messages, receipts and threads. The inference ledger survives a reset. Allow the workspace to go idle and close the two tabs before a reset. Sign in again afterward.

### 1. Where’s my parcel?

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_recording"
$env:OTTERPOST_PORT = "18480"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:OPENROUTER_API_KEY = ""
$env:LANGSMITH_API_KEY = ""
$env:EXCLUDED_EVENTS = ""
docker compose up --build --wait --wait-timeout 150
docker compose run --rm --no-deps migrate /db/reset-demo.sql
```

Select the opt-in as Alex. Wait for Otto’s 18:30 promise, close the tab and use **Advance to 18:20** in Dispatch. Replace only the worker.

```powershell
docker compose up -d --no-deps --force-recreate --wait otto
```

Use **Advance to check**. Reopen Alex’s page and reply through **Simulated SMS reply**. Report a failed attempt in Dispatch. Inspect the evidence and deadline, then choose **Claim depot call**. Repeat the worker replacement command while the call is open. In another browser session, ask for an update as Sam on OP-1052. Alex’s claim should still be waiting when you return.

Enter “Driver confirmed access via Mill Lane. Blue gate opens at 09:00.” and choose **Return finding**. Only the courier receipt confirms the window. For another take, select **Return for premium review** and inspect the £5 approval before deciding. If delivery arrives mid-call, use **Save to history only** to preserve the late answer. If a booking is uncertain, **Check existing booking** looks up the original operation without submitting another one.

Use **Next morning review** to inspect the private 08:00 London decision. **Stage partner delivery** records simulated proof. **Next poll** discovers it over HTTP. A clock jump checks the latest state once per active shipment. Unchanged tracking never invokes the model. After three failed requests the platform holds queued texts until recovery.

#### Review a delivery with Dispatch

For a fresh take, reset the separate recording stack, opt in as Alex and wait for the promise. In Dispatch choose **Confirm delivery**. On Otto’s promise select **Rate decision**, choose **Helpful** or **Needs review**, optionally add a private comment and save. Ratings are final. Only the numeric rating can reach LangSmith when a trace exists. The comment stays in Dispatch.

Choose **Reopen disputed delivery**, enter a private reason and select **Open review**. Check Alex’s page. It should show the original delivery proof and let Alex message Dispatch. Reply as Robin before choosing **Resolve dispute**. Enter a private resolution and select **Close review**. The customer sees the closure and conversation. Only staff can read the reasons.

### 2. What happens when Otto goes away?

```powershell
docker compose run --rm --no-deps migrate /db/reset-demo.sql
```

Repeat the opt-in and wait for the promise, then stop only the worker. Keep Dispatch open.

```powershell
docker compose stop otto
```

Select **Take ownership**, send a staff update, then **Deliver at 18:29** and **Advance beyond cancelled check**. For an overdue alternative leave the parcel undelivered, advance to the check, take ownership and send the due text manually. Restart Otto.

```powershell
docker compose up -d --no-deps --wait otto
```

Press **Replay case events** twice, letting each delivery finish. Verify no second effect and no change in ownership. **Pause Otto for all** is a separate operational switch. **Enable Otto** allows explicit handback. On an open staff case, enter a **Handback reason** and select **Return to Otto**. Otto uses this reason with current tracking. Use **Private only** to inspect the decision.

For the escalation drill, report a failed attempt on OP-1052 and claim the call. Stop Otto again. Choose **Advance 31 min · escalate depot call** and filter the queue by **Overdue**. The original claim remains in place. Advancing again should leave just one escalation in private activity. Restart Otto and verify that only a completed finding can lead to redelivery. Keep the stack running for scene 3.

### 3. The webhook we didn’t get

Use the same shell and built vendor. Provision the restricted subscription **before** the next take.

```powershell
$env:EXCLUDED_EVENTS = "followup.due"
docker compose run --rm --no-deps migrate /db/reset-demo.sql
docker compose exec -T db psql -U otterpost -c "SELECT excluded FROM otterpost.subscriptions"
```

Inspect the check before and after advancing. Run the read-only query below before resetting for another take. The vendor remains responsible for firing the commitment. The relay count stays zero. A successful private admission uses the scheduler source. With stale tracking, Dispatch sees overdue or failed work until a person can follow up.

In Dispatch, choose **This delivery**, enter “Mill Lane gate 3”, tick **Verified with depot**, then **Share note**. Correct the instruction to gate 4 and verify again. Save a separate **Private note**. Only the current verified instruction reaches the worker. Ask Alex for a delay check using the customer button. Replace Otto as in scene 1, advance to 18:30 and show the single receipt. For another take reset, request again, then **Deliver at 18:29** and **Advance beyond cancelled check**. Look for the cancellation and zero texts.

```powershell
docker compose exec -T db psql -U otterpost -c "SELECT status,due_at,fired_at FROM otterpost.commitments; SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due'; SELECT source,status FROM otto.inbox WHERE event_type='followup.due'; SELECT reads,status,checked_at-due_at AS lag FROM otto.private_checks; SELECT count(simulated_receipt) FROM otterpost.sms_outbox"
if ((docker inspect --format '{{.Image}}' (docker compose ps -q backend)) -ne $vendor) { throw "Vendor image changed" }
$env:EXCLUDED_EVENTS = ""
docker compose run --rm --no-deps migrate /db/reset-demo.sql
docker compose down
```

A project reset is only for disposable simulated data. On an existing case, **Pause Otto for all** revokes the service grant, transfers outstanding work and invalidates pending effects. A process stop alone leaves delegation in place. Use **Take ownership** on a single case. Resume never reassigns it automatically.

### 4. When the vendor has a bug

Follow the [Scene 4 shot list and rehearsal](docs/scene4.md). On Logistics 12, arrange Alex’s redelivery and then report a second failed attempt inside the confirmed window. Take ownership in Dispatch and show the old receipt still blocking a new depot call. Repeat on 12.1 with the same application and worker images. Hold on the second courier receipt and Alex’s new date.

### Refund desk fixture

With the integrated stack running and a fresh OP-1047 assigned to Otto, ask for the current scan from a separate container. The [scripted refund desk](docs/contract.md#refund-desk-fixture) discovers Otto’s private Agent Card with the A2A SDK, checks access, submits the request twice, polls for dated status and checks replay after completion. The command prints the task ID and scan. The caller can read only this parcel and cannot issue a refund.

```powershell
docker compose --profile peer run --rm --no-deps refund
```

### Signed depot scans

`POST /hooks/courier` is disabled until the platform has a `COURIER_WEBHOOK_SECRET`
of at least 32 characters. Configure a random secret and recreate the backend. The BFF forwards the original bytes and translates the two X-OtterPost headers to X-Courier.
The server binds this credential to the local workspace. Send a JSON body like
the following, with the occurrence time at or before the current simulation time.

```json
{"event_id":"8cee938f-bd60-475e-b3a5-c02c0da60992","reference":"OP-1061","status":"attempt_failed","occurred_at":"2026-12-21T14:00:00Z"}
```

Set `X-OtterPost-Timestamp` to the current Unix time in seconds. Set
`X-OtterPost-Signature` to the lowercase hexadecimal HMAC-SHA256 of the timestamp,
a single ASCII dot and the exact request bytes using the shared secret. The real
transport clock allows five minutes of skew. Retry with the same event ID and a
fresh signature. Supported statuses are `out_for_delivery`, `attempt_failed`
and `delivered`. Changed input under the same ID returns HTTP 409. Old scans
cannot reverse delivery. Conflicting evidence goes to Dispatch.


### Optional live model

In a fresh shell with the Otto profile and OTTO_ENABLED=true, with `OPENROUTER_API_KEY` in the server environment, set `MODEL_PROVIDER=openrouter`
and run the Compose command again. The default model is `deepseek/deepseek-v4.1-flash-1214`.
OpenRouter receives recent customer messages and projected parcel facts. Use
synthetic data. Model calls can incur charges. Set `MODEL_PROVIDER=scripted`
and recreate Otto to return to offline mode.

**Daily inference budget.** `INFERENCE_DAILY_LIMIT_USD` defaults to `1.00`. Set it
to `0` to block paid calls. Recreate Otto after changing it. All workers
sharing the database use one ledger and should use the same limit. The day
changes at 00:00 UTC on the database clock. Moving the simulator clock, resetting
the demo or replacing a container leaves the ledger intact. Deleting the database
volume removes it. Other stacks and other uses of the API key have separate spend.

Before every live call Otto reserves a conservative cost estimate. A request
that cannot fit stops immediately and creates a private Dispatch entry.
Reported charges replace reservations. Uncertain charges keep the reserved
amount. This is an application limit based on estimated input tokens and
provider reports. For a hard account ceiling, set a limit on the provider key too.
Inspect today's paid and reserved totals with the [ledger query](backend/otterpost/agent/langchain/README.md#daily-inference-spend).

### Inspect Otto in LangSmith

Tracing is off by default. Set `LANGSMITH_TRACING=true` and supply `LANGSMITH_API_KEY`
to the worker. Choose the private project with `LANGSMITH_PROJECT` and match
`LANGSMITH_ENDPOINT` to the key's region (EU by default). In Dispatch, open a
decision trace and expand **Otto model** to inspect the messages and tools for
that call. The private link requires workspace access.

| `LANGSMITH_TRACE_MODE` | What the worker sends |
| --- | --- |
| `metadata` | One decision summary with opaque IDs, settings and usage. The Twilio overlay selects this mode and switches tracing off. |
| `redacted` (default) | Adds the system prompt, channel labels, offered tools, validated calls, safe results, timing and per-call usage. Customer text is masked. |
| `synthetic` | Also includes web and simulated SMS text, including recent turns in the model context. Use only in a disposable demo with synthetic history. |

The synthetic filter withholds messages matching known contact or credential
patterns. It cannot reliably identify every sensitive detail in arbitrary text.
Keep real data out of the entire demo. Recreate the worker after changing modes.
Existing traces are unchanged.

The [framework guide](backend/otterpost/agent/langchain/README.md) explains
what is stored locally, sent to the model and eligible for tracing.


## Develop and test

Use .NET SDK 10, uv with Python 3.14, Node 24 and npm. The EF account mapping uses SQL-managed tables. No EF migration or EnsureCreated runs on startup.

```powershell
dotnet build
dotnet test
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
npm ci --prefix web
npm run build --prefix web
```

For hot reload, `npm run dev --prefix web` uses the Vite proxy. Keep the supplied artwork in the build context.

### Standalone product check

Use the single-image setup under [Record four scenes](#record-four-scenes) and an unused project name. This starts Postgres, the vendor and its partner. A short-lived Python HTTP test client doubles as a webhook subscriber. It imports no application or worker code.

```powershell
$env:COMPOSE_PROJECT_NAME="otterpost_product_check"
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml up --build --wait backend
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml run --build --rm --no-deps --use-aliases subscriber
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml down --volumes
```

### Disposable integration checks

Use a new PowerShell session. The tests reset synthetic data, stop containers and replace workers. Keep the project suffix and isolated port. The [CI workflow](.github/workflows/ci.yml) also rehearses the upgrade and checks the manual-only browser journey.

```powershell
# Use the single-image setup under Record four scenes.
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
$env:EXCLUDED_EVENTS = ""
$env:COMPOSE_PROJECT_NAME = "otterpost_local_check"
$env:OTTERPOST_PORT = "18471"
$env:OTTERPOST_URL = "http://127.0.0.1:18471"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:LANGSMITH_API_KEY = ""
$env:OPENROUTER_API_KEY = ""
$env:COURIER_WEBHOOK_SECRET = [guid]::NewGuid().ToString("N")
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
$env:OTTERPOST_PHASE3A = "1"
$env:OTTERPOST_PHASE3B = "1"
$env:OTTERPOST_PHASE4A = "1"
docker compose up --build --wait --wait-timeout 120
uv run pytest evals -v
Push-Location web
npx playwright install chromium
npm test -- continuity.spec.ts
Pop-Location
docker compose run --rm --no-deps migrate /db/reset-demo.sql
Push-Location web
npm test -- phase3a.spec.ts
Pop-Location
docker compose run --rm --no-deps migrate /db/reset-demo.sql
npm --prefix web test -- phase3b.spec.ts
docker compose run --rm --no-deps migrate /db/reset-demo.sql
npm --prefix web test -- phase4a.spec.ts
docker compose run --rm --no-deps migrate /db/reset-demo.sql
Push-Location web
npm test -- demo.spec.ts
Pop-Location
docker compose down --volumes

$env:COMPOSE_PROJECT_NAME = "otterpost_restricted_check"
$env:EXCLUDED_EVENTS = "followup.due"
docker compose up --build --wait --wait-timeout 150
uv run pytest evals/test_freeze.py evals/test_campaign.py evals/test_restricted.py evals/test_boundary.py::test_crash_between_upstream_receipt_and_bff_commit -v -s
docker compose down --volumes
$env:EXCLUDED_EVENTS = ""
```

With Chrome installed, set `$env:PLAYWRIGHT_CHANNEL = "chrome"` and skip the browser download. The manual browser test uses a fresh manual stack, `OTTERPOST_MANUAL=1` and `npm --prefix web test -- manual.spec.ts`. Set OTTERPOST_URL to that stack’s loopback URL.

For a paid OpenRouter check in a fresh shell, keep the key in the environment,
use a separate disposable project and run the synthetic scenarios below.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_live_check"
$env:OTTERPOST_PORT = "18472"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "openrouter"
$env:LANGSMITH_TRACING = "false"
$env:OTTERPOST_E2E = "1"
docker compose up --build --wait
uv run pytest evals -vs -k "replace_before_due or silence or assisted_redelivery or dispatch_feedback"
docker compose down --volumes
```

For hosted verification, replace the tracing-off line in the paid test shell
with the following settings **before** starting Compose. Supply both keys.
The restart test reads back the exact synthetic opt-in, web question and SMS
reply, checks each model and tool run against the decision and cost ledger,
and verifies private Dispatch access and simulated delivery feedback. The
Dispatch test checks that only the score reaches the original trace.

```powershell
$env:LANGSMITH_TRACING = "true"
$env:LANGSMITH_TRACE_MODE = "synthetic"
$env:LANGSMITH_ENDPOINT = "https://eu.api.smith.langchain.com"
$env:OTTERPOST_TRACE_CHECK = "1"
```

## Code map

| Location | Current responsibility |
| --- | --- |
| `db/` | Local bootstrap, SQL migration, seed and scoped fixture reset |
| `backend/otterpost/domain/`, `agent/` | Typed promise state, deadline policy, run context and reply rendering |
| [`agent/langchain/`](backend/otterpost/agent/langchain/README.md) | Deep Agents graph, tools, providers, Postgres checkpoints and LangSmith export |
| `platform/`, `platform.tests/` | Vendor permissions, business API, operational jobs, SMS, courier fixture and policy tests |
| `backend/otterpost/api/` | Independent bff and ingress entry points, scoped adapter, relay, feedback, trace links and peer fixture |
| `backend/otterpost/runtime/`, `adapters/` | Otto leases, ordered batches, command journal, typed HTTP client, spend ledger, private checks and morning reviews |
| `web/` | Customer and Dispatch routes, API client and browser test |
| `evals/`, `skills/` | Recording checks and a guide to Otto’s versioned, read-only instructions |

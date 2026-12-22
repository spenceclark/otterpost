# OtterPost · Otto Pilot

[Product specification](docs/otterpost-spec.md) · [Migration inventory and evidence](docs/migration.md) · [API contract](docs/contract.md) · [Build order](docs/build-order.md)

OtterPost is a fictional UK parcel company. This reference application models adding an assistant to a working delivery desk. We built the platform alongside Otto and refactored the initial Python prototype into two applications.

- **OtterPost** runs on ASP.NET Core 10 with EF Core, Npgsql and parameterised SQL. It serves React, authenticates both portals, owns the queue, consent, promises, timers and operational receipts, and handles courier and SMS effects. The internal courier simulator uses the same platform image with a restricted login.
- **Otto** runs the [Python agent](backend/otterpost/agent/langchain/README.md) with Deep Agents, OpenRouter or a scripted model, private reviews, checkpoints, spend limits and optional LangSmith. It receives durable events over authenticated HTTP and submits versioned commands to the platform. Customer and operator requests never wait for inference.

## Start locally

Run Docker Compose from the repository root. These PowerShell examples use loopback only, the synthetic fixture, a simulated clock and simulated SMS. No API key is required. The default command starts the manual desk.

```powershell
docker compose up --build --wait
```

Open [My parcel](http://localhost:8000/) and [Dispatch](http://localhost:8000/dispatch) in separate browser profiles. The [readiness probe](http://localhost:8000/health/ready) covers the platform independently. [OpenAPI](http://localhost:8000/openapi.json) describes its routes. To stop and retain data use `docker compose --profile otto down` without volume removal. If upgrading a previous checkout, follow [the migration procedure](docs/migration.md#upgrade-and-rollback) first.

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


## Try the phone inbox

Open **Alex’s phone** on My parcel. Request a delay text, advance to the check in Dispatch and reply in the simulated inbox. Sam has two open parcels. Send a simulated SMS as Sam and use the parcel picker to link it to one conversation. **Stop texts for all parcels** cancels pending messages across that account.

The default stack cannot send real SMS. The [SMS runbook](docs/sms.md) covers the isolated signed-webhook drill, deployment settings and recovery from lost provider responses.

## Record three scenes

Use a **separate recording stack**. All three examples below share this shell and use [My parcel](http://localhost:18480/) and [Dispatch](http://localhost:18480/dispatch). Each reset clears only this stack’s synthetic case history, sessions, messages, receipts and threads. The inference ledger survives a reset. Allow the workspace to go idle and close the two tabs before a reset. Sign in again afterward.

### 1. The desk before Otto

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_recording"
$env:OTTERPOST_PORT = "18480"
$env:COMPOSE_PROFILES = ""
$env:OTTO_ENABLED = "false"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:OPENROUTER_API_KEY = ""
$env:LANGSMITH_API_KEY = ""
docker compose --profile otto down
docker compose up --build --wait
docker compose run --rm --no-deps migrate /db/reset-demo.sql
docker compose ps --services --status running
```

Only backend, db and partner should be running. As Alex ask “Where is my parcel?” As Robin, inspect OP-1047’s 18:00 estimate and send a **Customer reply**. As Alex choose **Text me if it’s late**. Robin chooses **18:30 London** and **Promise delay text**. Close the customer tab. Choose **Advance to check** and show [the due item](docs/manual-desk.png). Select **Send due delay text** to deliver one simulated text. A private note remains in Dispatch.

### 2. Otto joins the team

```powershell
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
docker compose up --build --wait --wait-timeout 120
docker compose run --rm --no-deps migrate /db/reset-demo.sql
```

The profile starts Python. The switch enables automated assignments on new fixtures. Existing manually owned cases stay with staff until **Return to Otto**. Select the opt-in as Alex. Wait for Otto’s 18:30 promise, close the tab and use **Advance to 18:20** in Dispatch. Replace only Python.

```powershell
docker compose up -d --no-deps --force-recreate --wait otto
```

Use **Advance to check**. Reopen Alex’s page and reply through **Simulated SMS reply**. Report a failed attempt in Dispatch. Inspect the evidence and deadline, then choose **Claim depot call**. Repeat the Python replacement command while the call is open. In another browser session, ask for an update as Sam on OP-1052. Alex’s claim should still be waiting when you return.

Enter “Driver confirmed access via Mill Lane. Blue gate opens at 09:00.” and choose **Return finding**. Only the courier receipt confirms the window. For another take, select **Return for premium review** and inspect the £5 approval before deciding. If delivery arrives mid-call, use **Save to history only** to preserve the late answer. If a booking is uncertain, **Check existing booking** looks up the original operation without submitting another one.

Use **Next morning review** to inspect the private 08:00 London decision. **Stage partner delivery** records simulated proof. **Next poll** discovers it over HTTP. A clock jump checks the latest state once per active shipment. Unchanged tracking never invokes the model. After three failed requests the platform holds queued texts until recovery.

#### Review a delivery with Dispatch

For a fresh take, reset the separate recording stack, opt in as Alex and wait for the promise. In Dispatch choose **Confirm delivery**. On Otto’s promise select **Rate decision**, choose **Helpful** or **Needs review**, optionally add a private comment and save. Ratings are final. Only the numeric rating can reach LangSmith when a trace exists. The comment stays in Dispatch.

Choose **Reopen disputed delivery**, enter a private reason and select **Open review**. Check Alex’s page. It should show the original delivery proof and let Alex message Dispatch. Reply as Robin before choosing **Resolve dispute**. Enter a private resolution and select **Close review**. The customer sees the closure and conversation. Only staff can read the reasons.

### 3. Pull the plug

```powershell
docker compose run --rm --no-deps migrate /db/reset-demo.sql
```

Repeat the opt-in and wait for the promise, then stop Python.

```powershell
docker compose stop otto
```

Select **Take ownership**, send a staff update, then **Deliver at 18:29** and **Advance beyond cancelled check**. For an overdue alternative leave the parcel undelivered, advance to the check, take ownership and send the due text manually. Restart Otto.

```powershell
docker compose up -d --no-deps --wait otto
```

Press **Replay case events** twice, letting each delivery finish. Verify no second effect and no change in ownership. **Pause Otto for all** is a separate operational switch. **Enable Otto** allows explicit handback. On an open staff case, enter a **Handback reason** and select **Return to Otto**. Otto uses this reason with current tracking. Use **Private only** to inspect the decision.

For the escalation drill, report a failed attempt on OP-1052 and claim the call. Stop Python again. Choose **Advance 31 min · escalate depot call** and filter the queue by **Overdue**. The original claim remains in place. Advancing again should leave just one escalation in private activity. Restart Otto and verify that only a completed finding can lead to redelivery. Stop the recording stack with `docker compose down`.

### Refund desk fixture

With the integrated stack running and a fresh OP-1047 assigned to Otto, ask for the current scan from a separate container. This [private HTTP peer](docs/contract.md#refund-desk-fixture) has a dedicated credential for one synthetic parcel. The command prints the task ID and scan status. Full A2A discovery remains planned.

```powershell
docker compose --profile peer run --rm --no-deps refund
```

### Signed depot scans

`POST /hooks/courier` is disabled until the platform has a `COURIER_WEBHOOK_SECRET`
of at least 32 characters. Configure a random secret and recreate the backend.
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

Tracing has its own switch. Set `LANGSMITH_TRACING=true` with `LANGSMITH_API_KEY`
to export selected run metadata to `LANGSMITH_PROJECT`. This project uses the EU
endpoint by default. Set `LANGSMITH_ENDPOINT` to match your key's region.
Dispatch links to private traces for the decision and its simulated receipt.
Following the link requires access to the LangSmith workspace. Keep keys out of source.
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

### Disposable integration checks

Use a new PowerShell session. The tests reset synthetic data, stop containers and replace workers. Keep the project suffix and isolated port. The [CI workflow](.github/workflows/ci.yml) also rehearses the upgrade and checks the manual-only browser journey.

```powershell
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

To check hosted traces too, set the following in the paid test shell **before**
starting Compose with both keys available. The test sends synthetic metadata and
simulated delivery feedback. It checks for a single root per trace, the absence
of private data, matching USD totals, a restricted Dispatch link and one receipt.
The Dispatch scenario also checks that the rating reaches the original trace
once and the private comment stays local.

```powershell
$env:LANGSMITH_TRACING = "true"
$env:LANGSMITH_ENDPOINT = "https://eu.api.smith.langchain.com"
$env:OTTERPOST_TRACE_CHECK = "1"
```

## Code map

| Location | Current responsibility |
| --- | --- |
| `db/` | Local bootstrap, SQL migration, seed and scoped fixture reset |
| `backend/otterpost/domain/`, `agent/` | Typed promise state, deadline policy, run context and reply rendering |
| [`agent/langchain/`](backend/otterpost/agent/langchain/README.md) | Deep Agents graph, tools, providers, Postgres checkpoints and LangSmith export |
| `platform/`, `platform.tests/` | ASP.NET Core portals, sessions, actions, operational clock, delivery workers, courier simulator and policy tests |
| `backend/otterpost/api/` | Private event intake, health, refund fixture and trace lookup |
| `backend/otterpost/runtime/`, `adapters/` | Otto leases, ordered batches, command journal, typed HTTP client, spend ledger and morning reviews |
| `web/` | Customer and Dispatch routes, API client and browser test |
| `evals/`, `skills/` | Recording checks and a guide to Otto’s versioned, read-only instructions |

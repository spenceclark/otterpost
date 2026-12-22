# OtterPost · Otto Pilot

[Specification](otterpost-spec.md) · [Build order and parallel workstreams](docs/build-order.md)

This local scaffold exercises the first promise for Alex Morgan’s parcel **OP-1047**.
Python 3.14 and FastAPI serve a React app and run two Postgres-backed case workers.
The fixture starts with an open investigation on Monday 21 December 2026 at 14:00 London time.

**Local demo with simulated SMS.** Ask Otto “Where’s my parcel?” to see a queued
message and a reply based on the delivery estimate. Selecting **Text me if it’s late**
authorises Otto to propose a check time. You can cancel before or after confirmation.
The default model is scripted. Both modes use the same [Deep Agents graph](backend/otterpost/agent/langchain/README.md)
and Postgres checkpoints. Keep the app bound to loopback.

## Run with Docker Compose

From the repository root, with Docker running, use one command.

```sh
docker compose up --build --wait
```

Open [My parcel](http://localhost:8000/) and [Dispatch](http://localhost:8000/dispatch).
The database uses a named volume. Two startup jobs apply application migrations,
seed missing records and prepare the LangGraph checkpoint schema. The API uses
a separate database login. No key or env file is required.

### Optional live model

With `OPENROUTER_API_KEY` in the server environment, set `MODEL_PROVIDER=openrouter`
and run the Compose command again. The default model is `deepseek/deepseek-v4.1-flash-1214`.
OpenRouter receives recent customer messages and projected parcel facts. Use
synthetic data. Model calls can incur charges. Set `MODEL_PROVIDER=scripted`
and recreate the backend to return to offline mode.

**Daily inference budget.** `INFERENCE_DAILY_LIMIT_USD` defaults to `1.00`. Set it
to `0` to block paid calls. Recreate the backend after changing it. All workers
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

### Local logins

| Account | Username | Demo password | Access |
| --- | --- | --- | --- |
| Alex Morgan | `alex` | `blue-gate` | OP-1047 |
| Sam Patel | `sam` | `river-bank` | OP-1052 |
| Robin Lee | `dispatch` | `mill-lane` | Both parcels, private notes and simulator controls |

Use a separate private browser window for Dispatch to stay signed in as Alex in the
regular window. Each browser profile has one account at a time. Both parcels share
the demo clock. The credentials are public fixtures and must stay local.
Sessions use an HTTP-only, SameSite Strict cookie and expire after eight real hours.
The local HTTP build sets the Secure flag only over HTTPS. API limits are per process
and client address, with 20 logins, 60 other writes and 300 reads per minute.

### Record both outcomes

These times use the scripted model. For a live run, use the confirmed time and
the corresponding Dispatch buttons, ten minutes and one minute before the check.

1. Select **Text me if it’s late** on My parcel. Wait for the 18:30 promise and close the tab.
2. In Dispatch choose **Advance to 18:20**. Replace just the application container.

   ```sh
   docker compose up -d --no-deps --force-recreate --wait backend
   ```

3. Refresh Dispatch. Confirm the deadline is still 18:30. Choose **Advance to check**.
   Wait a few seconds for one simulated SMS in both timelines.
4. To repeat, reset the synthetic workspace using the command below. This deletes that fixture’s history.

   ```sh
   docker compose run --rm migrate /db/reset-demo.sql
   ```

5. Sign back in after resetting. Subscribe again. In Dispatch choose **Deliver at 18:29**, then **Advance to check**.
   Expect one cancellation and no SMS. A third run can use **Cancel delay text** on My parcel instead.

The demo clock advances only through Dispatch. Leases, retries and message batching use
real time. The workers check for work every half second and pages refresh every two seconds. Check [readiness](http://localhost:8000/health/ready)
or [local API docs](http://localhost:8000/docs). Stop with `docker compose down` to keep data.

## Develop and test

Use uv with Python 3.14 and Node 24 with npm. Run from the root.

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
npm ci --prefix web
npm run build --prefix web
```

For web development, keep Compose running and use `npm run dev --prefix web`.
The Vite proxy targets the local API. Docker builds reference the supplied PNGs in `artwork/`.
Include those files in the shared baseline before branching.

### Disposable integration checks

Default pytest skips the five Compose scenarios. These tests reset a fixture and replace a
container. Use a separate PowerShell session and a unique project named `otterpost_*_check`.
The example leaves the development volume alone.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_local_check"
$env:OTTERPOST_PORT = "18471"
$env:OTTERPOST_URL = "http://127.0.0.1:18471"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:LANGSMITH_API_KEY = ""
$env:OPENROUTER_API_KEY = ""
$env:OTTERPOST_E2E = "1"
docker compose up --build --wait
uv run pytest evals
Push-Location web
npx playwright install chromium
npm test
Pop-Location
docker compose down --volumes
```

The recovery test runs two short-lived backend containers against the same database.
The first exits with a completed graph and an uncommitted batch. The second
forces lease expiry and recovers the proposal without another model call. It also
checks rollback, cancellation in flight, opt-in after cancellation and retry exhaustion.
Playwright expects a fresh seed. It sends customer messages, checks real worker replies,
switches cases in Dispatch and simulates an early delivery.
With Chrome already installed, set `$env:PLAYWRIGHT_CHANNEL = "chrome"` and skip the browser download.
The [CI workflow](.github/workflows/ci.yml) runs both suites against a fresh Compose stack.

For a paid OpenRouter check in a fresh shell, keep the key in the environment,
use a separate disposable project and run the synthetic scenarios below.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_live_check"
$env:OTTERPOST_PORT = "18472"
$env:MODEL_PROVIDER = "openrouter"
$env:LANGSMITH_TRACING = "false"
$env:OTTERPOST_E2E = "1"
docker compose up --build --wait
uv run pytest evals -vs -k "replace_before_due or silence"
docker compose down --volumes
```

To check hosted traces too, set the following in the paid test shell **before**
starting Compose with both keys available. The test sends synthetic metadata and
simulated delivery feedback. It checks for a single root per trace, the absence
of private data, matching USD totals, a restricted Dispatch link and one receipt.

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
| `backend/otterpost/api/`, `simulation/` | Session and role checks, customer and operator routes, demo commands and persisted clock |
| `backend/otterpost/runtime/`, `adapters/` | Leases, ordered batches, commit checks, due events, simulated outbox and timeline |
| `web/` | Customer and Dispatch routes, API client and browser test |
| `evals/`, `skills/` | Recording checks and the location for future reviewed guidance |

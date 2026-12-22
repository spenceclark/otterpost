# OtterPost · Otto Pilot

[Specification](otterpost-spec.md) · [Build order and parallel workstreams](docs/build-order.md)

This local scaffold exercises the first promise for Alex Morgan’s parcel **OP-1047**.
Python 3.14 and FastAPI serve a React app and run two Postgres-backed case workers.
The fixture starts with an open investigation on Monday 21 December 2026 at 14:00 London time.

**Local simulation only.** Ask Otto “Where’s my parcel?” to see the queued message
and a scripted reply using the case’s delivery estimate. The offline harness has one
read-only tool. The customer chooses whether to receive a text. No paid sends,
live model calls or external integrations run in this build. Keep it bound to loopback.

## Run with Docker Compose

From the repository root, with Docker running, use one command.

```sh
docker compose up --build --wait
```

Open [My parcel](http://localhost:8000/) and [Dispatch](http://localhost:8000/dispatch).
The database uses a named volume. The migration container seeds missing records and exits.
The API uses a separate database login. Compose passes `OPENROUTER_API_KEY` by name if present.
No key or env file is required. Keep the key out of the repository.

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

1. Select **Text me if it’s late** on My parcel. Confirm the 18:30 promise and close the tab.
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
The first exits with a claimed batch. The second forces lease expiry, verifies a stale
commit is rejected, then checks replay, rollback, opt-out and retry exhaustion.
Playwright expects a fresh seed. It sends customer messages, checks real worker replies,
switches cases in Dispatch and simulates an early delivery.
With Chrome already installed, set `$env:PLAYWRIGHT_CHANNEL = "chrome"` and skip the browser download.
The [CI workflow](.github/workflows/ci.yml) runs both suites against a fresh Compose stack.

## Code map

| Location | Current responsibility |
| --- | --- |
| `db/` | Local bootstrap, SQL migration, seed and scoped fixture reset |
| `backend/otterpost/domain/`, `agent/` | Typed promise state, pre-send decision and bounded offline tool calls |
| `backend/otterpost/api/`, `simulation/` | Session and role checks, customer and operator routes, demo commands and persisted clock |
| `backend/otterpost/runtime/`, `adapters/` | Leases, ordered batches, commit checks, due events, simulated outbox and timeline |
| `web/` | Customer and Dispatch routes, API client and browser test |
| `evals/`, `skills/` | Recording checks and the location for future reviewed guidance |

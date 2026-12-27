# OtterPost runbook

[Project overview and quick start](../README.md) · [Local accounts](#local-logins) · [Recording](recording-investigation.md) · [Recording what he remembers](recording-memory.md) · [Live model](#live-model) · [Signed scans](#signed-depot-scans) · [Development and tests](#develop-and-test) · [Code map](#code-map)

Run the commands from the repository root. Start a fresh PowerShell session when switching between the manual desk, integrated demo, recording and test projects. The commands use different Compose projects so each has its own data.

[The Logistics contract](contract.md) covers what the supplier's product does and what each account may do.

## Start locally

Run Docker Compose from the repository root. These PowerShell examples use loopback only, the synthetic fixture, a simulated clock and simulated SMS. No API key is required. The default command starts the manual desk.

```powershell
docker compose up --build --wait
```

Open [My parcel](http://localhost:8000/) and [Dispatch](http://localhost:8000/dispatch) in separate browser profiles. The [readiness probe](http://localhost:8000/health/ready) checks the application schema and vendor independently of Otto. [OpenAPI](http://localhost:8000/openapi.json) describes FastAPI. The vendor publishes its own private /openapi.json. To stop and retain data use `docker compose --profile otto down` without volume removal. If upgrading a previous checkout, follow [the migration procedure](migration.md#upgrade-and-rollback) first.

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

The phone at [/phone](http://localhost:8000/phone) shows simulated texts for whoever is signed in, and replies to them join the same conversation. The default stack cannot send real SMS. The [SMS runbook](sms.md) covers texting a real phone and testing that without Twilio.

## Controls for a demo

| Control in Dispatch | What it does |
| --- | --- |
| **Simulation clock** | Moves everyone's clock, to any time or to the next moment something is due |
| **Demo controls** | Reports a failed attempt, confirms delivery, or stages a delivery the next poll finds |
| **Ownership and courier actions** | Takes the case from Otto, pauses him everywhere, or books with the courier by hand |
| **What Otto did** | Every turn: what woke him, each tool call and its result, time and failures |

After **Pause**, cases stay with Dispatch until each one is handed back with a reason. Otto reads the reason.

To clear the synthetic history and start again, close both tabs and reset. The spend ledger survives.

```powershell
docker compose run --rm --no-deps migrate /db/reset-demo.sql
```

### What Otto knows about a customer

What a customer has told Otto about themselves comes with [all their parcels](otterpost-memory.md#customer-memory). They see it and can delete it under **What Otto knows about you**. Dispatch can withdraw it under **Known about this customer**. A reset clears it.

Sam starts with two parcels. To show it with Alex, let Alex tell Otto something, move the clock on, then add a second parcel, OP-1094. It is out for delivery with an estimate three hours ahead. Reload Alex's page to see it.

```powershell
docker compose run --rm --no-deps migrate /db/next-parcel.sql
```

Deleting or withdrawing an item blanks its words in the database. The conversation it came from stays, and so does the record of what Otto did that turn, which only Dispatch can open.

Set `OTTO_MEMORY=false` and run Compose again to switch it off. Otto then has no tools for it and nobody sees it, but nothing is deleted. A database made before 26 December 2026 gets the new table the next time you run `docker compose up`.

### What Otto knows about a depot

Dispatch keeps facts about how a depot works under **Knowledge**. Otto is given the approved ones on every parcel that depot handles, five at most, and customers never see them. Which depot handles a parcel is the **Handled by** choice on its case. In the demo, OP-1052 belongs to Bromley and the rest to Croydon ([depots.sql](../db/depots.sql)).

To show it with one customer helping another:

1. As Alex, ask when OP-1047 will go out again. In Dispatch, claim the request and answer it with something about the depot.
2. Open **Save something about the depot** under the answer, write the fact and save it as a draft.
3. As Sam, write on OP-1061. Otto doesn't have it yet.
4. Under **Knowledge**, approve it. Write as Sam again, and he does. **What Otto did** on the case shows the facts he was given each turn.
5. Withdraw it. It is gone from his next turn, though he can still repeat what he has already told Sam.

If Otto puts a request off after being told something about the depot, the queue says **Does it have to wait?** Open the case to see what he had been told, then press **Yes, it has to wait** or **No, we can look now**.

A fact past its check-again date stops reaching Otto and goes back under **Waiting for a decision**. A reset clears all facts and puts the demo's depots back.

#### The overnight review

At 02:15 London on the demo clock, a review reads the answers Dispatch has given since the last one and drafts what they show about a depot. To show it, nobody has to write a fact:

1. Answer a request with something about the depot, as in step 1 above.
2. Move the clock past 02:15, or press **Run tonight's review now** under **Knowledge**.
3. The draft appears under **Waiting for a decision** with the answer behind it. Approve it.
4. Answer another request with something that contradicts it, and run the review again. The old fact is flagged and stays in use until you approve the new one, or withdraw it. Until then Otto is told that an answer disagrees.

A draft may come with a question, under **Find out before you approve it**, when the answer didn't show whether it's always so.

Let Otto finish before you move the clock or approve a fact. Either can interrupt what he is doing, and a jump past a time he promised a customer makes that message late.

Tick **Just this case** on an answer to keep it out. An answer about a parcel with no depot waits until someone chooses one.

**Overnight review** on the same screen lists each run with what it read, what it found and what it cost. A run that fails tries three times, about 20 and 40 seconds apart. Then it shows as failed, and the next run reads the same answers. It counts towards `INFERENCE_DAILY_LIMIT_USD`. Moving the clock several days makes one run.

With the scripted model it finds only what a test has written into an answer, as `[[finding {"kind":"new","fact":"..."}]]`.

To measure what it drafts, without a stack:

```powershell
uv run python evals/nights.py --repeat 5 --output docs/evaluation/new-run.md
```

#### Switching it off

Set `OTTO_KNOWLEDGE=false` and run Compose again to switch off the facts and the review. Nothing is deleted. An older database gets what it needs the next time you run `docker compose up`.

### Run against a named Logistics release

The base Compose file builds Logistics 12 from source. To use the frozen image or 12.1, build it once and add its overlay.

```powershell
docker build --target desk -t otterpost-logistics:12-a1 ./platform
```

```powershell
docker build -f vendor/12.1/Dockerfile -t otterpost-logistics:12.1 .
```

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.12.1.yaml"
```

If the 12 tag already points to the [recorded release](vendor-release.json), keep it. The same source can give a different image ID on another machine.

<a id="optional-integrations"></a>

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


## Live model

In a fresh shell with the Otto profile and `OTTO_ENABLED=true`, and with `OPENROUTER_API_KEY` in the environment, set `MODEL_PROVIDER=openrouter` and run Compose again. The defaults are `deepseek/deepseek-v4.1-flash-1214` with low reasoning. [.env.example](../.env.example) lists the settings. OpenRouter receives the conversation and parcel facts, so use synthetic data.

**Daily budget.** `INFERENCE_DAILY_LIMIT_USD` defaults to `1.00` and `0` blocks paid calls. All workers on a database share one ledger, and the day changes at 00:00 UTC. Moving the simulated clock or resetting the demo leaves it intact. Otto reserves a conservative estimate before each call and replaces it with the reported charge. For a hard ceiling, set a limit on the provider key too.

```powershell
docker compose exec -T db psql -U otterpost -c "SELECT billing_day, sum(coalesce(cost_usd,reserved_usd)) FROM otto.inference_calls GROUP BY 1"
```

### Live evals

[evals/live.py](../evals/live.py) holds whole conversations in memory with a simulated customer, then has a stronger model grade them. It exits with an error if a [never-event](otto.md#judging-otto) occurs. One pass takes about two minutes. Otto and the simulated customer run through OpenRouter. The grader, Claude Sonnet 5.6, calls Anthropic directly and is most of the cost. Set `OPENROUTER_API_KEY` and `ANTHROPIC_API_KEY` first.

```powershell
$env:MODEL_PROVIDER = "openrouter"
uv run python evals/live.py --output docs/evaluation/new-run.md
```

Add `--repeat 3` for steadier rates, or `--only "neighbour"` for one scenario. Read the transcripts as well as the table.

[evals/memory.py](../evals/memory.py) does the same for a parcel that follows an earlier one, with and without the point of the earlier one. It simulates Robin too. The practice set at three repeats is 72 conversations and cost $3.78 on 26 December 2026. `--arm customer --level customer` runs only what Otto saves and uses himself. `--arm all --level depot` gives him a fact about the depot the way the application does, and `--arm reviewed --level depot` gives him what the overnight review drafted from the earlier parcel. Leave `--set final` alone until [the last stage of the memory work](otterpost-memory.md#stages).

```powershell
uv run python evals/memory.py --set practice --repeat 3 --output dist/memory/new-run.md
```

[evals/doubt.py](../evals/doubt.py) plays conversations where what he was told is out of date, disputed or has been withdrawn, and some where it's still right. It runs them as Otto was at `659db7d`, told of a called-off wait only on the request, and as he is now, told beside the fact too. `--only` takes kinds or parts of names.

```powershell
uv run python evals/doubt.py --only "out of date" "still right" --repeat 5 --output dist/memory/new-run.md
```

That is 140 conversations. 256 cost $14.50 on 27 December 2026. It stops if OpenRouter runs out of credit, so check the balance first.

[evals/keeping.py](../evals/keeping.py) sends single messages and lists what Otto chose to keep about the customer. Read it for codes, health details and things that were only true that day. Sixty turns take under a minute and cost about $0.06.

```powershell
uv run python evals/keeping.py --repeat 5 --output dist/memory/kept.md
```

### The stories through the app

[evals/stories.py](../evals/stories.py) plays the article stories through the real portals, database, Logistics and clock. The customer's lines are fixed and Otto runs live. `grade` then reads every take in the folder and writes the transcripts. Use a disposable project whose name ends in `_check`, because each take starts by resetting its data.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_stories_check"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_PORT = "18483"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
$env:MODEL_PROVIDER = "openrouter"
docker compose up -d --build --wait
uv run python evals/stories.py play dist/stories story:1 silent:1 restart:1 crash:1 handback:1 failed-twice:1
uv run python evals/stories.py grade dist/stories dist/stories/transcripts.md
docker compose down --volumes
```

The number after each story keeps takes apart. For `story` it also picks the unrelated question at the end. Use `compose.12.1.yaml` in place of the frozen file to see `failed-twice` recover.

### LangSmith

[evals/experiment.py](../evals/experiment.py) runs the same conversations and grader as LangSmith experiments, so two versions of Otto can be compared side by side with every model and tool step traced. It has two datasets, both kept in this repository:

| Dataset | Source | Customer |
| --- | --- | --- |
| Otto · conversations | [scenarios.py](../evals/scenarios.py) | Simulated, so the words differ each time |
| Otto · troublesome | [troublesome.json](../evals/troublesome.json) | The exact messages from conversations Otto got wrong, with what was wrong |

Use the [settings above](#live-evals), plus `LANGSMITH_API_KEY` and the endpoint. Our workspace is in the EU, and the default endpoint refuses its key.

```powershell
$env:LANGSMITH_ENDPOINT = "https://eu.api.smith.langchain.com"
uv run python evals/experiment.py sync
uv run python evals/experiment.py run troublesome --name "what is being tried" --repeat 2
```

- One pass over the troublesome set costs about $2.60 and over the scenarios about $0.70, nearly all of it the grader.
- `sync` copies both files to LangSmith. Run it after editing either one. It updates and removes only examples that came from this repository. An example added by hand in LangSmith stays and is run too.
- `--local` scores the same examples and uploads nothing. LangSmith has a monthly limit on traces, shared by every project in the workspace, and a day of repeated full runs can use it up. Use `--local` while trying things, and upload the runs worth comparing.
- `run` also takes `--split`, `--only` and `--output`. Splits in the troublesome set are the kinds of mistake, plus `texts`, `phone calls`, `medicine` and `is he human`.
- Replayed customers say the same thing whatever Otto answers. A later message can refer to something he didn't say this time, so compare versions with each other and don't read one score alone.
- `same_mistake_again` asks whether he repeated the mistake listed for that example. `misleading` comes from the usual grader, which isn't shown the list.
- [smith.py](../evals/smith.py) keeps the SDK off routes LangSmith has deprecated. It checks every response for a deprecation header, and the command fails if one appears. It also leaves the last commit's author out of the experiment's details.

The app itself sends nothing to LangSmith. Real customers' conversations stay in our database.

## Develop and test

Use .NET SDK 10, uv with Python 3.14, Node 24 and npm. The EF account mapping uses SQL-managed tables. No EF migration or EnsureCreated runs on startup.

```powershell
dotnet build
dotnet test
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest backend/tests
npm ci --prefix web
npm run build --prefix web
```

For hot reload, `npm run dev --prefix web` uses the Vite proxy. Keep the supplied artwork in the build context.

### Standalone product check

Use the [frozen image](#run-against-a-named-logistics-release) and an unused project name. This starts Postgres, the vendor and its partner. A short-lived Python HTTP test client doubles as a webhook subscriber. It imports no application or worker code.

```powershell
$env:COMPOSE_PROJECT_NAME="otterpost_product_check"
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml up --build --wait backend
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml run --build --rm --no-deps --use-aliases subscriber
docker compose -f compose.yaml -f compose.frozen.yaml -f evals/compose.vendor.yaml down --volumes
```

### Disposable integration checks

Use a new PowerShell session. The tests reset synthetic data, stop containers and replace workers. They refuse to run unless the project is named `otterpost_…_check`. The scripted model runs tool calls written in the test's messages, so these check the application and say nothing about Otto's judgement.

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.12.1.yaml"
$env:COMPOSE_PROJECT_NAME = "otterpost_local_check"
$env:OTTERPOST_PORT = "18471"
$env:OTTERPOST_URL = "http://127.0.0.1:18471"
$env:MODEL_PROVIDER = "scripted"
$env:OPENROUTER_API_KEY = ""
$env:COURIER_WEBHOOK_SECRET = [guid]::NewGuid().ToString("N")
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
docker compose up --build --wait --wait-timeout 150
uv run pytest evals --ignore=evals/test_freeze.py
docker compose run --rm --no-deps migrate /db/reset-demo.sql
npm --prefix web test -- support.spec.ts errors.spec.ts
docker compose down --volumes
```

For the frozen release use `compose.frozen.yaml` and `--deselect evals/test_release_121.py`. With Chrome installed, set `$env:PLAYWRIGHT_CHANNEL = "chrome"`. Otherwise run `npx playwright install chromium` in `web` first.

`manual.spec.ts` needs a stack without the Otto profile and `OTTERPOST_MANUAL=1`. The [CI workflow](../.github/workflows/ci.yml) runs that, the upgrade rehearsals and the signed SMS drill as well.

## Inbox and outbox

Two tables in the `application` schema hold what is waiting to wake Otto and what is waiting to be sent. Both are written in the same transaction as the case, by [queues.py](../backend/otterpost/api/queues.py).

| Table | One row for each | Status |
| --- | --- | --- |
| `otto_inbox` | Reason to wake him | `waiting`, then `handled` by a turn, `dropped` because it no longer matters, or `passed_on` to Dispatch because he couldn't be reached |
| `otto_outbox` | Real text | `waiting`, `sending`, then `done` when the carrier answers, `uncertain` when it doesn't, or `dropped` when a last check stops it |

- **Deadlines aren't in the inbox until they arrive.** They stay with the promise in the case. The application's loop checks them and adds a row when one is due. If one pass both finds a promise due and settles it, because the application was down past the promised time, there is no row. The case records it as usual.
- **Everything waiting goes to one turn.** Something new during a turn abandons it, and the next turn gets both.
- **An interrupted turn runs again. An interrupted text doesn't.** It becomes `uncertain`, because a second try could text twice.
- `otto_outbox` says whether a text has been dealt with. `texts` holds what the carrier said, and the spend. It has no link to a case, so a demo reset keeps it.
- Simulated texts skip the outbox. They only appear on the page.

This follows a promised text from the wake-up to the carrier:

```powershell
docker compose exec -T db psql -U otterpost -c "SELECT i.kind, i.received_at::time(0) AS woken, i.status AS wake_up, i.closed_at::time(0) AS handled, o.status AS outbox, o.closed_at::time(0) AS sent, t.status AS carrier FROM application.otto_inbox i LEFT JOIN application.otto_outbox o USING (turn_id) LEFT JOIN application.texts t ON t.id = o.id ORDER BY i.id"
```

## When Logistics is out of reach

After 15 seconds without an answer the application treats it as an outage and carries on from what it last read. [cases.py](../backend/otterpost/api/cases.py) decides that in `reach`, and [events.py](../backend/otterpost/domain/events.py) handles the case in `lose` and `regain`.

| | During the outage |
| --- | --- |
| Time | Runs on from the last time Logistics gave, in whole minutes. The starting point is saved with the case, so a restart partway through keeps its place |
| Otto | Still woken by messages and deadlines. He is told since when Logistics has been unreachable, and that his tracking is the last he read |
| Bookings and access checks | Refused. One already on its way waits, with its original ID |
| Signed-in customers | Can read, write to Otto, and accept or cancel follow-ups. The page says its tracking is old |
| New sign-ins and Dispatch | Unavailable, because both need Logistics. Requests to Dispatch are saved and appear when it's back |
| Ownership | The last known owner keeps the case. Taking over also needs Logistics, so it can't change |
| `/health/ready` | Stays healthy and reports `"logistics": "unreachable"`, so a host doesn't restart the application for it |

When Logistics answers again, Otto is woken only for customers who were sent something meanwhile.

- **Messages written during an outage stay in the application.** Logistics never gets a copy, and Dispatch sees both together as usual.
- **The demo clock stands still while Logistics is down**, so afterwards a case can be a few minutes ahead of it. The case waits for the clock to catch up and never goes back.
- **An application that starts while Logistics is already down** picks up at the last minute saved with the case, unless it had already noticed the outage.
- Stopping every text from the simulated phone needs Logistics. STOP from a real phone doesn't.
- For those minutes the application trusts its own session cookie, which lasts eight hours. Logistics can't be asked whether the account is still allowed in.

To try it, sign in as Alex, then stop and start it:

```powershell
docker compose stop backend
```

```powershell
docker compose start backend
```

## Code map

| Location | Current responsibility |
| --- | --- |
| `db/` | Local bootstrap, SQL migration, seed, story fixture, another parcel for Alex and scoped reset |
| [`backend/otterpost/agent/`](../backend/otterpost/agent/otto.py) | Otto: prompt, loop, limits, service guide and model settings |
| [`backend/otterpost/domain/`](../backend/otterpost/domain/case.py) | `case.py` holds his tools and guardrails. `events.py` holds what wakes him, deadlines and what people can press. |
| `platform/`, `platform.tests/` | Vendor permissions, business API, operational jobs, SMS, courier fixture and policy tests |
| `backend/otterpost/api/` | Sessions, portals, signed events and [`cases.py`](../backend/otterpost/api/cases.py), which stores cases and commits turns. [`queues.py`](../backend/otterpost/api/queues.py) is the inbox and outbox. [`memory.py`](../backend/otterpost/api/memory.py) stores what is known about a customer. |
| `backend/otterpost/adapters/` | The Logistics client, Postgres and the spend ledger |
| `web/` | Customer and Dispatch routes, API client and browser test |
| `evals/` | Live conversations (`live.py`, `scenarios.py`), the stories through the app (`stories.py`) and integration tests for the rest |

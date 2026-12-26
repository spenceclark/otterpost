<h1 align="center">
  <img src="artwork/OtterPost%20horizontal%20logo%20lockup-4.png" width="360" alt="OtterPost">
</h1>

<p align="center">
  A support agent for a parcel company, and everything around him that has to be true.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#how-well-he-does">Results</a> ·
  <a href="#development">Development</a> ·
  <a href="docs/runbook.md">Runbook</a>
</p>

**OtterPost** is a working demo of an always-on AI support agent at a fictional UK delivery company.
Customers bring Otto any problem with a parcel, in their own words, over hours or days. He looks into it, asks
colleagues in Dispatch, makes promises he is held to, and writes every reply himself.

[What Otto is](docs/otto.md) · [Live conversations and results](docs/evaluation/otto-2026-12-24/README.md) · [Record the story](docs/recording-investigation.md) · [What he remembers](docs/evaluation/otto-2026-12-26/memory-final.md)

<p align="center">
  <a href="https://youtu.be/lltCNYKpUyc">
    <img src="docs/meet-otto.jpg" width="640" alt="Watch Who wakes Otto?, the OtterPost demo, on YouTube">
  </a>
  <br>
  <a href="https://youtu.be/lltCNYKpUyc"><strong>▶ Watch the demo on YouTube</strong></a>
</p>

The video (1:34) follows one late parcel. Otto's replies come from the live model, and the texts were sent to a real phone. The website and Dispatch screens are replayed from the saved case, waiting time is cut, and the parcel, people and depot are simulated.

The local demo uses simulated texts, a test courier and a clock you control. It can also [text one real phone](docs/sms.md) through Twilio.

## Quick start

You'll need Git, Docker with Compose v2 or later, and an [OpenRouter](https://openrouter.ai/) key. A conversation usually costs a cent or two, and model spending stops at $1 a day unless you raise the limit.

```sh
git clone https://github.com/spenceclark/otterpost.git
cd otterpost
```

Start Otto and both web apps from the repository root, with `OPENROUTER_API_KEY` in your environment.

**PowerShell**

```powershell
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "openrouter"
docker compose -p otterpost-demo --profile otto up --build --wait
```

**Bash or Zsh**

```sh
OTTO_ENABLED=true MODEL_PROVIDER=openrouter docker compose -p otterpost-demo --profile otto up --build --wait
```

With `MODEL_PROVIDER=scripted` it runs offline. Otto then acknowledges messages without reading them, which is only useful for working on the screens.

Open the two sites in separate browser profiles. A regular window and a private window work well.
These accounts are public test fixtures. Keep the demo on localhost.

| Site | Role | Username | Password |
| --- | --- | --- | --- |
| [My parcel](http://localhost:8000/) | Alex, the customer | `alex` | `blue-gate` |
| [Dispatch](http://localhost:8000/dispatch) | Robin, the dispatcher | `dispatch` | `mill-lane` |

#### Things to try

1. As Alex, ask Otto anything about the parcel. Ask for a text if it hasn't come by a certain time, then leave.
2. In Dispatch, open **OP-1047**. Claim Otto's request, answer it as the depot, and open **What Otto did** to see each step he took.
3. Open **Simulation clock** and advance to the next moment. Read the text on **Open simulated phone** and reply to it.
4. Under **Demo controls**, report a failed attempt or confirm delivery. Then tell Otto the parcel isn't there.

To see recovery, replace the worker at any point. Nothing he promised is lost.

```sh
docker compose -p otterpost-demo --profile otto up -d --no-deps --force-recreate --wait otto
```

To stop the demo and keep its data, run the following command.

```sh
docker compose -p otterpost-demo --profile otto down
```

In a fresh shell with the default configuration, `docker compose up` starts the [manual desk](docs/runbook.md#start-locally).
If you're reusing an existing database, see [upgrades and rollback](docs/migration.md#upgrade-and-rollback).

## How it works

Otto wakes when a customer writes, a scan arrives, a colleague answers or a time he chose comes round. One model sees
the case, uses whichever tools it wants and writes the reply. The portal then repeats his actions on the live case and
saves them with the message in one transaction. Code checks what he does, such as consent, ownership, deadlines and
money. It never checks how he words things.

Otto has no script. A short prompt says who he is and what he's for. [Skills](backend/otterpost/agent/skills/) teach him
parts of the job, such as passing on a colleague's answer, and a [service guide](backend/otterpost/agent/guide.md) holds
the company's policies for him to look up.

If the model is down, deadlines still run. Dispatch is told, and a message he left in advance can go out for him.

<p align="center">
  <img src="artwork/otterpost-diagrams/otterpost-01-architecture.png" width="720" alt="The customer site and Dispatch both use a FastAPI application, which keeps each case, wakes Otto and sends texts through Twilio. Logistics keeps parcels, tracking and bookings. Otto gets the whole case each time he is woken and keeps nothing between turns.">
</p>

| Component | Responsibility |
| --- | --- |
| [My parcel and Dispatch](web/) | React and TypeScript interfaces for customers and staff. Dispatch can take over a case while Otto is offline. |
| [Application API](backend/otterpost/api/) | FastAPI handles sessions, permissions and live updates. It holds each case, keeps the deadlines, wakes Otto and sends the texts. |
| [Otto](backend/otterpost/agent/) | A Python worker built with LangChain and Deep Agents. It takes one turn at a time and keeps no state. |
| [Logistics](platform/) | ASP.NET Core holds parcels, tracking and case ownership, and checks them before it books a courier. |

The services use separate PostgreSQL schemas. The application holds each case: the conversation, Otto's notes, promises
and requests, and a record of every turn. A replacement worker picks up from there.

Logistics simulates a third-party product. We froze [version 12](docs/vendor-release.json) and built the integration
against its API. The [12.1 release](docs/contract.md#logistics-121-maintenance-release) shows what changed when the supplier fixed a bug that
prevented staff and Otto from rebooking a second failed delivery.

## How well he does

On 24 December 2026 we ran [22 takes of the demo stories](docs/evaluation/otto-2026-12-24/stories.md) through the whole
app, with the live model and simulated texts. A second model graded each conversation.

- **Helped:** the customer was fully helped in 18 takes and partly helped in 4.
- **Accuracy is his weak point:** 9 takes contain a sentence that could mislead. Usually he says something has been done when he has only asked for it, or treats a guess as a plan.
- **Promises survive a crash:** in 5 takes we destroyed or killed the app and Otto around a deadline. The customer got one text each time.

The samples are small. Most of the [other live conversations](docs/evaluation/otto-2026-12-24/README.md) have nothing to do
with the stories, and the transcripts are published with the failures left in.

## Development

For local development outside Docker, install .NET SDK 10, Python 3.14 with uv, and Node.js 24 with npm.

```sh
dotnet test
uv sync --locked
uv run pytest backend/tests
npm ci --prefix web
npm run build --prefix web
```

See the [development guide](docs/runbook.md#develop-and-test) for hot reload, linting, browser tests and
isolated integration tests. The [code map](docs/runbook.md#code-map) lists the main entry points.

## Documentation

- [What Otto is](docs/otto.md) — the agent contract. Start here before changing him.
- [Runbook](docs/runbook.md) — local accounts, simulation controls, recorded scenarios and troubleshooting.
- [API contract](docs/contract.md) — what Logistics does, who may do what, and the rules for bookings.
- [Live model](docs/runbook.md#live-model) — settings, the daily budget and the live evals.
- [SMS setup](docs/sms.md) — the simulated phone, and Otto's own words to a real one.
- [Live evaluation](docs/evaluation/otto-2026-12-24/README.md) — results, transcripts and what is still wrong.
- [The real-phone take](docs/evaluation/otto-2026-12-24/real-phone-take.md) — the conversation in the video, in full.
- [Upgrades](docs/migration.md) and [hosted staging](docs/hosting.md).

**From the retired pilot:** [wake-up trials](docs/phase5.md) and [recovery tests](docs/recovery-results.md). They are dated evidence and don't describe the current Otto.

<h1 align="center">
  <img src="artwork/OtterPost%20horizontal%20logo%20lockup-4.png" width="360" alt="OtterPost">
</h1>

<p align="center">
  A parcel delivery assistant that keeps working after you close the browser.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#development">Development</a> ·
  <a href="docs/runbook.md">Runbook</a>
</p>

**OtterPost** is a working demo of an always-on AI agent at a fictional UK delivery company.
Ask Otto to text you if your parcel is late, close the tab and restart the worker.
At the promised time, Otto checks the latest tracking. If the parcel arrived a minute early, your phone stays quiet.

<p align="center">
  <a href="https://youtu.be/A77mY3mBxkY">
    <img src="docs/meet-otto.jpg" width="640" alt="Watch Meet Otto, the OtterPost demo, on YouTube">
  </a>
  <br>
  <a href="https://youtu.be/A77mY3mBxkY"><strong>▶ Watch the demo on YouTube</strong></a>
</p>

The video uses scripted scenarios. The first SMS exchange used a real phone and Twilio.
The local demo uses simulated messages, a test courier and a clock you control.

## Quick start

You'll need Git and Docker with Compose v2 or later. The scripted demo needs no API keys.

```sh
git clone https://github.com/spenceclark/otterpost.git
cd otterpost
```

Start Otto and both web apps from the repository root. Choose the command for your shell.

**PowerShell**

```powershell
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "scripted"
docker compose -p otterpost-demo --profile otto up --build --wait
```

**Bash or Zsh**

```sh
OTTO_ENABLED=true MODEL_PROVIDER=scripted docker compose -p otterpost-demo --profile otto up --build --wait
```

Open the two sites in separate browser profiles. A regular window and a private window work well.
These accounts are public test fixtures. Keep the demo on localhost.

| Site | Role | Username | Password |
| --- | --- | --- | --- |
| [My parcel](http://localhost:8000/) | Alex, the customer | `alex` | `blue-gate` |
| [Dispatch](http://localhost:8000/dispatch) | Robin, the dispatcher | `dispatch` | `mill-lane` |

### Try a delayed delivery

1. As Alex, choose **Text me if it’s late**. Wait for **Otto will check at 18:30**, then close the tab.
2. In Dispatch, select **OP-1047** and choose **Advance to 18:20** under **Demo controls**.
3. To test recovery, replace the worker while Alex is away. This step is optional.

   ```sh
   docker compose -p otterpost-demo --profile otto up -d --no-deps --force-recreate --wait otto
   ```

4. Choose **Advance to check** in Dispatch. Reopen My parcel and look for one simulated text in Alex’s conversation.

For the other outcome, choose **Deliver at 18:29** instead of **Advance to check** in step 4.
Then choose **Advance beyond cancelled check**. The delivery cancels the text.
The [demo walkthrough](docs/runbook.md#record-four-scenes) covers fresh runs, staff takeover and missing webhooks.

To stop the demo and keep its data, run the following command.

```sh
docker compose -p otterpost-demo --profile otto down
```

In a fresh shell with the default configuration, `docker compose up` starts the [manual desk](docs/runbook.md#start-locally).
If you're reusing an existing database, see [upgrades and rollback](docs/migration.md#upgrade-and-rollback).

## How it works

Otto wakes up when a customer replies, a courier scan arrives, a check falls due or a dispatcher returns a case.
A private timer can recover a missing deadline notification. Both paths refer to the same saved promise.

![The customer site and Dispatch use FastAPI. Otto requests actions through that API. Logistics owns tracking, bookings and SMS.](artwork/otterpost-diagrams/otterpost-01-architecture.png)

| Component | Responsibility |
| --- | --- |
| [My parcel and Dispatch](web/) | React and TypeScript interfaces for customers and staff. Dispatch can take over a case while Otto is offline. |
| [Application API](backend/otterpost/api/) | FastAPI handles sessions, permissions, live updates and the delivery of signed events to Otto. |
| [Otto](backend/otterpost/agent/langchain/README.md) | A Python worker built with LangChain and Deep Agents reads each case, proposes actions and asks staff for help. |
| [Logistics](platform/) | ASP.NET Core checks ownership, consent and tracking before it sends a text or books a courier. |

The services use separate PostgreSQL schemas. Logistics records what the customer was promised.
Otto stores his own checkpoints and scheduled work, so a replacement worker can pick up an unfinished case.

Logistics simulates a third-party product. We froze [version 12](docs/vendor-release.json) and built the integration
against its API. The [12.1 comparison](docs/scene4.md) shows what changed when the supplier fixed a bug that
prevented staff and Otto from rebooking a second failed delivery.

## Development

For local development outside Docker, install .NET SDK 10, Python 3.14 with uv, and Node.js 24 with npm.

```sh
dotnet test
uv sync --locked
uv run pytest
npm ci --prefix web
npm run build --prefix web
```

See the [development guide](docs/runbook.md#develop-and-test) for hot reload, linting, browser tests and
isolated integration tests. The [code map](docs/runbook.md#code-map) lists the main entry points.

## Documentation

- [Runbook](docs/runbook.md) — local accounts, simulation controls, recorded scenarios and troubleshooting.
- [Agent implementation](backend/otterpost/agent/langchain/README.md) — tools, context, checkpoints and recovery.
- [API contract](docs/contract.md) — events, permissions, bookings and staff handover.
- [Optional integrations](docs/runbook.md#optional-integrations) — OpenRouter, LangSmith, courier webhooks and a test refunds agent.
- [SMS setup](docs/sms.md) — simulated replies and the separate Twilio configuration.
- [Evaluation results](docs/phase5.md) and [recovery tests](docs/recovery-results.md) — live model runs and 40 scripted trials with simulated SMS.

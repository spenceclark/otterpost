# Who woke Otto when the parcel was late?

On 23 December 2026 we asked Otto to text a customer if a parcel ran late. We repeated the same two journeys with and without the vendor's deadline notification. **All ten late parcels produced one simulated text each. All ten parcels delivered one minute before the check produced silence.**

We built the logistics simulator alongside Otto, then [generalised and froze it](build-order.md#constrained-integration-evidence) before the 4A.1b integration. Phase 5 used that original frozen release locally.

One race explains why both wake-up paths need the same identity. With all notifications enabled, the vendor published five deadline events. Four reached Otto's inbox first. In the remaining trial (full/late #4), Otto's private check got there first. The later notification produced no second send. With deadline notifications withheld, the private check supplied all five wake-ups.

[Per-trial evidence and totals](phase5-results.json) | [Scenarios and scoring](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_campaign.py) | [Report generator](https://github.com/spenceclark/otterpost/blob/95c876b/evals/report_campaign.py) | [Frozen vendor](vendor-release.json)

## Live inference, simulated delivery

| Subscription | Parcel at the check | Passed | Vendor due events | Simulated receipts | Model calls | Reported USD | Seconds to see sent, median (range) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | Late | 5/5 | 5 | 5 | 30 | 0.000977050 | 2.379 (1.921 to 2.683) |
| Full | Delivered | 5/5 | 0 | 0 | 20 | 0.000590040 | n/a |
| Restricted | Late | 5/5 | 0 | 5 | 30 | 0.000963698 | 2.748 (2.058 to 5.080) |
| Restricted | Delivered | 5/5 | 0 | 0 | 20 | 0.000499440 | n/a |

OpenRouter reported **$0.003030228** for 100 settled calls, with 80,904 input tokens and 2,952 output tokens. The mean was $0.0001515114 per trial. There were no recorded model-run retries, failed runs, outstanding reservations, bookings or paid SMS. The ten late cases were still awaiting delivery at the cutoff. Counting a sent message as a resolved parcel would overstate the result.

Private checks claimed 14 reads for full/late and nine for restricted/late. Both delivered groups claimed eight reads each. These are attempts recorded before contacting the BFF. The counts exclude ordinary status checks and shared clock samples.

We timed the wall-clock interval from issuing the simulated advance until Dispatch showed `sent`. This includes the request, worker, adapter and observation delay. The private checks for late parcels recorded zero simulated seconds of drift. For the delivered cases the status could already be cancelled before the advance. Their raw observation times measure confirmation only.

### What we held constant

1. Each trial reset the synthetic case on the same local Logistics 12 release. The billing ledger survives resets. Costs are selected by the current trial's batches. Each profile ran in its own Docker Compose project. Both used Otto's private scheduler. The restricted subscription omitted only `followup.due`.
2. At 14:00, request a delay text for an 18:00 ETA. The model could choose 15, 30, 45 or 60 minutes of grace. All 20 trials chose 30 minutes.
3. At ten minutes before the check, submit the scene's web question twice with the same request ID. Require one customer turn, an Otto answer that the estimate has passed, an unchanged promise and no early SMS.
4. Leave the parcel undelivered or record delivery one minute before the check. Advance to the deadline. Inspect customer and Dispatch state, the command journal, both delivery queues, the inbox, the private check and adapter receipts. Require one schedule and one reply. Only the late path should admit a due event and call `notify_customer`.
5. Use the same two held-out questions and scoring rules across profiles. We exercised the fixture with a scripted adapter first, then ran five live repetitions per scene and profile. The terminal tool sequence and the database effects determine the score. There is no model judge.

The requested and returned model was `deepseek/deepseek-v4.1-flash-1214` via OpenRouter. The upstream provider field was unavailable. We used prompt `otto-v4`, temperature zero, reasoning effort `none`, a 384-token output cap and a 25-second request timeout. Each attempt had 90 seconds, eight model calls and twelve tool calls. Each project's inference ledger had a $0.25 daily limit. LangSmith export was off for these trials. The JSON omits prompts, personal details, case identifiers and credentials.

**Limits.** These are repeated runs of two synthetic inputs. They establish a baseline for these conditions. They cannot estimate production reliability, generalisation to other questions, carrier latency or the effect of removing the scheduler. The two profiles ran concurrently on one machine. Timing and routing variation can affect the small differences in cost and latency. We did not compare fixed polling, exercise real SMS or deploy Phase 5 to the cloud.

## Failure and recovery checks

- [Long case](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_long_case.py). An opt-in and twelve long web questions produced 13 committed decisions, 26 scripted calls and two thread IDs. We replaced the worker before the final question. The active graph peaked at four turns, with eight older turns compacted before rollover. One promise remained due, consent survived and the deadline produced one receipt. [Planner tests](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/langchain/test_planner.py) also exercise web and SMS history together.
- [Model outage](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py). An injected timeout exhausted three attempts on separate threads. Dispatch got one review alert. The customer saw no internal error. No check, consent or text was created.
- [Restricted subscription](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_restricted.py). Lost commits, missing fresh evidence, takeover, delivery, cancellation and SMS opt-out exercised the private check. [Delayed notifications](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_wakeup.py) tested repeated delivery with and without takeover.
- Local runs passed 38 full-profile regression checks and nine restricted checks, including the release checks in both profiles. The outage and four scripted campaign trials ran separately. We reran the long case and Dispatch feedback after the final changes and verified the download in Chrome. These counts overlap. Hosted CI has not been run for this change.

## Repeat the experiment

Use PowerShell in a fresh shell at the repository root. Follow the [single-image setup](runbook.md#record-four-scenes) first. Keep the same `otterpost-logistics:12-a1` image for both profiles. On the machine with the original release, set `OTTERPOST_ORIGINAL_RELEASE=1` to enforce the original image and DLL hashes too.

The default below runs four offline trials. For a chargeable 20-trial run, use a fresh shell with `OPENROUTER_API_KEY` already available and change `$paid` to `$true`. The tests reset the selected projects' synthetic data. Use unused ports and disposable projects. Compose retains volumes on shutdown.

```powershell
$paid = $false
$run = [guid]::NewGuid().ToString("N")
$env:OTTERPOST_CAMPAIGN_DIR = ".local-backups/campaign-$run"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:OTTERPOST_E2E = "1"
$env:LANGSMITH_TRACING = "false"
$env:LANGSMITH_API_KEY = ""
$env:COURIER_WEBHOOK_SECRET = [guid]::NewGuid().ToString("N")
$env:INFERENCE_DAILY_LIMIT_USD = "0.25"
$env:MODEL_ID = "deepseek/deepseek-v4.1-flash-1214"
$env:MODEL_TIMEOUT_SECONDS = "25"
$env:MODEL_OUTPUT_TOKENS = "384"
$reportArgs = @("--scripted")
$env:MODEL_PROVIDER = "scripted"
$env:OTTERPOST_CAMPAIGN = "0"
if ($paid) {
    if (-not $env:OPENROUTER_API_KEY) { throw "Missing OpenRouter key" }
    $env:MODEL_PROVIDER = "openrouter"
    $env:OTTERPOST_CAMPAIGN = "1"
    $reportArgs = @("--previous", "docs/phase5-results.json")
} else {
    $env:OPENROUTER_API_KEY = ""
}
$failed = $false
foreach ($variant in @("full", "restricted")) {
    $env:COMPOSE_PROJECT_NAME = "otterpost_phase5_" + $variant + "_" + $run.Substring(0,8) + "_check"
    $env:OTTERPOST_PORT = if ($variant -eq "full") { "18611" } else { "18612" }
    $env:EXCLUDED_EVENTS = if ($variant -eq "full") { "" } else { "followup.due" }
    try {
        docker compose up --build --wait --wait-timeout 150
        if ($LASTEXITCODE) { throw "Startup failed" }
        uv run pytest evals/test_freeze.py -q
        if ($LASTEXITCODE) { throw "Release check failed" }
        uv run pytest evals/test_campaign.py -vs --tb=short
        if ($LASTEXITCODE) { $failed = $true }
    } finally {
        docker compose down
        if ($LASTEXITCODE) { throw "Check project shutdown" }
    }
}
uv run python evals/report_campaign.py $env:OTTERPOST_CAMPAIGN_DIR @reportArgs --output ".local-backups/report-$run.json"
if ($LASTEXITCODE -or $failed) { throw "Inspect the campaign results" }
```

This recipe runs the two profiles in sequence. The recorded run used separate shells in parallel. Keep every trial, including failures. Files are created exclusively, so use a fresh directory for a new run. The report rejects incomplete or duplicate matrices, counts failed attempts' known costs, flags missing measurements and lists unsettled reservations separately. With `--previous` it reports the change in pass count and USD for each group. Compare runs only when the fixtures and scoring rules match.

## Rehearse a flagged decision

In Dispatch select **Rate decision**, **Needs review**, then **Save feedback**. For supported decisions choose **Download synthetic replay**. A file such as `{"schema":1,"decision":"schedule"}` selects a maintained synthetic test. It cannot reproduce the customer's exact conversation. Keep a regression set by saving the selectors together.

With the [disposable scripted stack](runbook.md#disposable-integration-checks) running, pass one or more files to `uv run python evals/replay.py .local-backups/otto-schedule.json`. The [runner](https://github.com/spenceclark/otterpost/blob/95c876b/evals/replay.py) deduplicates the selections and checks the worker mode. Each test resets the fixture. There is no automatic training or feedback upload from this command.

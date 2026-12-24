# Scene 4 · When the vendor has a bug

**Historical.** Recorded with the pilot, which was replaced on 24 December 2026. The Logistics defect and the 12.1 fix are unchanged.

**On-screen title — The vendor strikes back**

Alex gets a redelivery for Tuesday. On Tuesday the driver can’t get in. Why won’t the system let anyone book Wednesday?

## Shot list

Use OP-1047 in both takes. Start with fresh synthetic data, a full subscription, scripted Otto and simulated SMS. Sign in as Alex and Dispatch in separate browser profiles. Keep the case number, owner and clock in frame. Use the same framing for both takes. The release labels are captions for the edit.

| Shot | Action | Hold on |
| --- | --- | --- |
| 1 · Logistics 12 | In Dispatch, select **Report failed attempt**. Otto opens a depot call. | Alex sees **Delivery attempted**. Dispatch sees **Claim depot call**. |
| 2 · First booking | Claim the call. Enter “Depot verified the blue gate on Mill Lane.” Choose **Return finding**. | Otto submits the booking. Wait for the courier receipt and Alex’s **Tue 22 Dec, 09:00–12:00** confirmation. |
| 3 · Tuesday | Off camera, select **Next morning review** and then **Next poll** thirteen times to reach 09:05. Report the second failed attempt. | Same parcel, same receipt, owner **Otto**. The queue says **Check entrance with depot**. There’s no new depot call. |
| 4 · The human check | Select **Take ownership**. Hold on **Dispatch** in the owner field and the previous receipt. Scroll to the warning under Dispatch actions. | “I thought Otto had got stuck. Then I took over. I couldn’t open a new depot call either.” |
| 5 · Logistics 12.1 | Replay shots 1–3 from a clean start. Cut from the Tuesday failure to the new **Claim depot call** button. Leave ownership with Otto. | “This time, the system knows Tuesday’s booking has already been used.” |
| 6 · Fresh evidence | Claim the new call. Enter “Depot verified the staffed west entrance on Mill Lane.” Choose **Return finding**. | Wait for a **different courier receipt**. End on Alex’s conversation showing both dates, with **Wed 23 Dec, 09:00–12:00** last. |

Insert these cards between shots 4 and 5, within the fictional engagement.

> **Houston, we have a problem.**
>
> We reproduced five defects in the logistics platform without Otto and reported them to the vendor.

> **A little while later…**
>
> The vendor supplied Logistics 12.1 for testing.

Closing line after shot 6 — **Same Otto. Same application. Different vendor release.**

On 12 there is no rejected booking pop-up to film. Otto sees an apparently active booking and stops before submitting another. Dispatch has the same limitation. The [browser test](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/scene4.spec.ts) checks the operator request separately after takeover. The second take starts from the same initial conditions. It does not demonstrate automatic repair of a historical booking.

## Rehearsal

The [Playwright test](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/scene4.spec.ts) signs into both portals, runs the steps above and captures each turn. It waits for Otto’s second scan outcome before takeover. It uses the operator’s session to verify the refusal separately. Only the test harness reads the inbox. The [CI matrix](../.github/workflows/ci.yml) runs this on each release and retains the screenshots.

### Captured browser evidence · 23 December 2026

For the later video takes and 4K originals, see the [capture guide](recording.md). The IDs below belong to the earlier rehearsal.

Both final Chrome runs passed against the recorded local vendor images. This is a rehearsal with stills. No video, real SMS, paid inference or external supplier submission was involved.

| Moment | [Frozen 12](vendor-release.json) | [Maintenance 12.1](vendor-12.1-release.json) |
| --- | --- | --- |
| Monday, first failure | [First depot call](scene4/12-call-1.png) | [First depot call](scene4/12.1-call-1.png) |
| Tuesday slot secured | [First receipt](scene4/12-receipt-1.png) | [First receipt](scene4/12.1-receipt-1.png) |
| Tuesday, 09:05 | [Otto still sees the old receipt](scene4/12-otto-blocked.png) | [Otto opens a new depot call](scene4/12.1-call-2.png) |
| Dispatch | [Takeover leaves the same block](scene4/12-dispatch-blocked.png) | [New finding leads to a second receipt](scene4/12.1-receipt-2.png) |
| Alex’s view | [One confirmation, then a failed attempt](scene4/12-alex.png) | [Tuesday and Wednesday confirmations](scene4/12.1-alex.png) |

The frozen inbox recorded the two failures as `processed` and `superseded` before takeover. A fresh operator `assist` request using the current version returned HTTP 409. Receipt `9df470a6…` remained on screen. On 12.1 both scans were processed. The first booking (`0b757ee4…`) was spent and the second (`369ee4ee…`) confirmed. Compare receipts **within** a take. Each take starts with new IDs.

A first rehearsal exposed a shared display error. The banner said “Expected today” for a future booking. Both portals now use the parcel’s London calendar date. The final runs check the Tuesday date on Monday, “today” on Tuesday morning and, after the successful second booking, Wednesday. Both runs used these identical application image IDs, verified on the running containers.

| Component | SHA-256 |
| --- | --- |
| Portal and BFF | `c98a02976d8fd7fad8621dc7dedc30ed917930256b7dd47a2334c26c797d9083` |
| Otto | `6425f48e17962cff78fec161cbeb3183e959d474b3c8b4aefe7119360867867e` |

### Repeat the comparison

From the repository root, use the two prebuilt images and the [local web test dependencies](runbook.md#develop-and-test). On Windows with installed Chrome set `$env:PLAYWRIGHT_CHANNEL = "chrome"`. Use a fresh shell and keep this separate from the recording, hosted and carrier projects. These commands create a disposable project, build the application once and remove only this project's volumes between runs. Save any wanted shots before repeating a run.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_scene4_$([guid]::NewGuid().ToString('N'))_check"
$env:OTTERPOST_PORT = "18481"
$env:OTTERPOST_URL = "http://127.0.0.1:18481"
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:LANGSMITH_API_KEY = ""
$env:OPENROUTER_API_KEY = ""
$env:COURIER_WEBHOOK_SECRET = "otterpost-disposable-integration-only-key"
$env:EXCLUDED_EVENTS = ""
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
docker compose build bff otto
if ($LASTEXITCODE) { throw "Application build failed" }
foreach ($release in "12", "12.1") {
    $env:OTTERPOST_SCENE4 = $release
    if ($release -eq "12.1") { $env:COMPOSE_FILE = "compose.yaml;compose.12.1.yaml" }
    docker compose up -d --no-build --wait --wait-timeout 150
    if ($LASTEXITCODE) { throw "Check the saved images and project health" }
    docker inspect --format '{{.Name}} {{.Image}}' (docker compose ps -q bff otto backend partner)
    npm --prefix web test -- scene4.spec.ts --output="../dist/scene4-$release"
    if ($LASTEXITCODE) { throw "Inspect the test output and preserve the fixture" }
    docker compose down --volumes
    if ($LASTEXITCODE) { throw "Check the disposable project before continuing" }
}
```

For a manual take, replace the `npm` step with the shot list. Open [My parcel](http://127.0.0.1:18481/) and [Dispatch](http://127.0.0.1:18481/dispatch) in separate profiles. Run the steps one release at a time, closing the tabs before teardown. Preserve the first three scenes’ project and the saved vendor tags. For each pair, compare the BFF and worker image IDs across takes. Backend and partner should both change together.

## Article notes

> OtterPost and its software supplier are fictional. The software, defects, fixes and test results are real. I kept the original release frozen and built a separate maintenance version to model how a supplier would respond during a customer engagement.

The first clue was a button that never came back. Dispatch told me to check the entrance with the depot, but I couldn’t open a depot call. Taking the case away from Otto made no difference. I tried the supported operation as a dispatcher and Logistics rejected it. The booking that got Alex a second attempt was also preventing a third.

| Question | Example | Response |
| --- | --- | --- |
| Did our application lose track of work? | F22. The promise survived takeover. The private timer belonged to the old assignment. | Fix handback in Otto and prove it against the original release. |
| Can we work within a supported limitation? | The subscriber can exclude deadline notifications. | Keep a private check and read current facts through the supported API. The vendor still decides whether a text is authorised. |
| Does the product also fail for an ordinary operator? | F1. A confirmed booking still blocked the next attempt after a new failed scan. | Reproduce independently, report the defect, test the maintenance build and compare the same journey on both releases. |

The [40 scripted recovery trials](recovery-results.md#5-qualification-and-rollback) covered late and delivered parcels on both releases, with and without deadline notifications. Those trials establish that application recovery works on frozen 12. The [separate vendor checks](../evals/test_maintenance.py) and this browser comparison cover redelivery.

### Vendor incident register

| Report | What an ordinary client experienced on 12 | What changed in 12.1 |
| --- | --- | --- |
| F1 · Redelivery | A previous confirmation blocked the next failed attempt. | A new failure retires the completed attempt and preserves the original receipt. The next booking requires fresh evidence. |
| F3 · Cancellation | The customer was told they had cancelled when the service failed to schedule a check. | Wording reflects who acted and whether a promise ever existed. |
| F4 · Courier uncertainty | Even a definitively absent booking stayed uncertain. | Staff can record verified absence. The courier closes the original operation against late submission. A timeout alone proves nothing. |
| F6 · Tracking | Conflicting scans could leave a parcel waiting indefinitely. | Staff can resolve a pre-delivery conflict against identified evidence and record a reason. |
| F13 · Disputes | A customer could reply in web chat during a dispute but could not reply by SMS. | Both channels recognise the open, staff-owned dispute. STOP and duplicate protection remain in force. |

The [maintenance contract](contract.md#logistics-121-maintenance-release) records the changes. The [original freeze](vendor-release.json) and [separate build](vendor-12.1-release.json) make the comparison repeatable. The supplier correspondence and elapsed wait are part of the story.

# Recovery on Logistics 12 and 12.1

**23 December 2026 · Local qualification** · [Review](code-review-opus.md) · [Five-stage plan](review-action-plan.md) · [Maintenance contract](contract.md#logistics-121-maintenance-release) · [Migration and rollback](migration.md#recovery-upgrade-and-conditional-rollback)

**All 40 scripted trials passed.** Each of the 20 late parcels produced one simulated receipt. All 20 parcels delivered at 18:29 stayed silent. Both releases recovered without `followup.due`. The application fixes work with the original vendor image. 12.1 adds the five reported fixes for ordinary logistics clients. Adoption is opt-in.

## 1. Evidence and freeze

The reviewed checkout was `693914e78a06f93b98d08d6b10c3a7ff32a00a17`. The [original manifest](vendor-release.json) still records its own preparation baseline. The original sources, migrations, effective vendor DDL, frozen Compose overlay, [API capture](vendor-12-openapi.json), [freeze checks](../evals/test_freeze.py), [4A.1 cases](4a1-cases.json) and [Phase 5 scores](phase5-results.json) remain unchanged. The new reports come from the working tree based on that checkout. PostgreSQL was 17.10. Each profile used a separate local project with synthetic accounts, scripted inference, simulated SMS and the fixture courier.

| Local release | Image ID, SHA-256 | Logistics.dll, SHA-256 |
| --- | --- | --- |
| `otterpost-logistics:12-a1` | `b32c851f1c33528d673b8ed9bf68046a28d447e37f37dad9679fcdf0ddec91d3` | `277e2f5be9c4d34009dfdd47af2fe4a6a28d71c481710a04125604b8dd49b258` |
| `otterpost-logistics:12.1` | `b0062e16f010e3e51b591c16380bf73999fd142d0f60682a78630e9de2dcb830` | `0e4588f7b299f076e4727103e1c9d0698da85c6d9c4d0ef7148a49dc1057320c` |

Both exact local identities passed. CI rebuilds verified inputs on clean runners. Rebuilt images can have different IDs. The [12.1 manifest](vendor-12.1-release.json) binds the original inputs, patch, Dockerfile, partner DDL, overlay and [OpenAPI](vendor-12.1-openapi.json). It includes a standalone subscriber event and two real fixture receipts.

**F22 reproduction.** On a separately built copy of the reviewed checkout, with the original 12 image and due notifications excluded, schedule at 14:00 for 18:30. Take over at 17:00, hand back at 17:30 and wait for the return event to finish before advancing. At 18:30 the public promise was still scheduled. Assignment 1's only check was superseded. There was no upstream due notification and no receipt. The harness set intermediate fixture times. The [regression](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recovery.py) now runs this sequence on the updated application. The original review supplies the other baseline observations. We did not recapture a separate failing run for every finding.

## 2. Recovery on either vendor

| Finding | Behaviour and evidence |
| --- | --- |
| F22 | [Handback](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py) checks current authority and [re-arms](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/timers.py) the surviving obligation under the new assignment. The old check remains historical. One public schedule survives early, repeated, at-deadline, late and staff-created handbacks. [Replay and replacement](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recovery.py) exercise the same receipt boundary. Delivery, cancellation, STOP and [retained human ownership](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_restricted.py) suppress the automated text. |
| F7 | Claim version fences delayed reads. Total reads retain the Phase 5 definition. Only a known vendor time at or after the deadline consumes the four attempts. Unknown time backs off. [Five early reads](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_relay_recovery.py) left all attempts available. [Persistent stale evidence](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_restricted.py) left the promise for Dispatch. |
| F2 | The [relay](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py) distinguishes rejection from lost acknowledgement. Unmatched approval and SMS correlations park after three attempts and continue checking. Other work can proceed. Reconciliation replays the original operation after its authority or version changes. [Takeover during submission](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_relay_recovery.py) followed by staff scheduling, handback and a new customer message produced one schedule, one text and one reply. |
| F5 | [Worker retries](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py) reread on conflict, honour numeric retry delays and bound transient attempts. Validation failures stop immediately. Exhausted batches report separately by ID. A [lost acknowledgement](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_boundary.py) can recover the saved receipt and timer after the original retries end. [Fault tests](../backend/tests/test_recovery.py) cover 409, 422, 429, 500 and planner failure. [Durable reporting](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_relay_recovery.py) survives duplicate delivery without cancelling consent. |
| F8, F15, F16 | [Relay supervision](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py), [worker liveness](../backend/otterpost/api/ingress.py) and [Dispatch priorities](../backend/otterpost/api/portal.py) keep manual work available through outages. [Browser continuity](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/continuity.spec.ts) and [recording drills](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py) cover replacement and overdue work. |

**Operator procedure.** Check `/health/ready` for automation status, relay age, oldest pending age and last delivery age. A ready portal can report degraded automation. Check worker `/health/live` and `/health/ready` privately. Leave an intentional pause in place until authorised to resume. Review the case timeline, assignment, provider outcome and overdue work before acting. Take ownership for unresolved failures. Reconcile an uncertain operation by its original ID. Never issue a replacement on the strength of a timeout. After recovery, explicitly hand back a still-eligible promise. See [existing stranded cases](migration.md#recovery-upgrade-and-conditional-rollback).

## 3. Vendor maintenance

The [isolated build](../vendor/12.1/Dockerfile) applies the [patch](../vendor/12.1/vendor.patch) during the build. Backend and partner share that image. The 14 public path definitions and API version are unchanged. The input schema adds optional `courier_reference` and `selected_status`. Staff snapshots advertise eligible actions and conflict evidence. The vendor schema remains 12. A [partner-only ledger](../vendor/12.1/partner.sql) prevents late acceptance after a verified closure. No additional service grants, agent-specific actions or wake-ups were introduced.

| Report | 12.1 result and remaining limits on 12 |
| --- | --- |
| F1 | A new applied failure after confirmed redelivery retires that completed attempt. Fresh depot evidence supported a second booking. Existing proof could not be booked twice. On 12 escalate repeat failures. Historical cases receive no automatic rewrite. [Scene 4](scene4.md) adds the paired browser rehearsal. |
| F3 | Customer, operator and service cancellations use actor and promise state. [Model outage](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py) checks the customer timeline on 12.1. Frozen wording can still misattribute an unsuccessful request. |
| F4 | An existing courier receipt blocks closure. Confirmed absence blocks a delayed submission. Replaying the decision returns the original receipt. On 12 retain uncertainty and contact the courier. |
| F6 | Staff can choose either supported scan with evidence and a private reason. Stale proof and customer attempts were rejected. A later contradiction preserved completed delivery. Repeated status alone does not settle a conflict. On 12 escalate to the depot. |
| F13 | [Simulated replies](../evals/test_maintenance.py) work only during an open, staff-owned delivery dispute after delivery. The [signed offline test](../evals/test_twilio.py) routed a duplicate provider ID once. On 12 use web chat in the dispute. |

The [contract register](contract.md#dispatch-recovery-on-121) covers error handling and audit visibility. The standalone subscriber exercised a different principal with no BFF or worker. Seven initial [manual regressions](../evals/test_maintenance.py) passed through the portal API with Otto absent. The expanded eight cases passed with Otto enabled. The standalone subscriber is a compatibility check. It does not exercise every defect. Courier fault injection and SQL assertions live in the harness.

## 4. Remaining application changes and product decisions

| Finding | Result |
| --- | --- |
| F9 | Idle limiter keys expire. [Trusted and untrusted hop tests](../backend/tests/test_recovery.py) verify separate buckets and spoof resistance locally. The temporary cloud deployment had been removed. [Real ingress verification](hosting.md#check-client-identity-before-enabling-public-traffic) remains pending. Proxy trust was not broadened. |
| F10, F21 | Validated trace context persists across relay, inbox and command. [12.1 replacement test](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_relay_recovery.py) matched it through a worker restart. Environment metadata follows the configured profile. Frozen 12 lacks the dedicated delivery span. No external collector was used. |
| F11 | [Both peer bindings](../backend/tests/test_recovery.py) return 503 with a two-second retry hint during an authorised polling gap. [Revocation](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/peer.py) still denies access after takeover. |
| F12, F14 | [Customer guidance](../web/src/Customer.tsx) directs delivery disputes to staff. Reopening stays staff-only. Both slots use 09:00–12:00 London. The £5 option demonstrates approval. Self-service and a distinct premium benefit remain product proposals. |
| F17, F18 | [Browser checks](../web/tests/errors.spec.ts) cover one-time expiry, stable denied and missing states, and list-shaped validation errors. |
| F19 | [Same-session reads](../backend/tests/test_recovery.py) shared one upstream request across ten concurrent calls at the same cursor. A different session and cursor required independent reads. The three-parcel queue uses five vendor calls instead of ten. The [six-tab drill](../evals/test_stream_load.py) checked matching updates, replay and the queue without throttling. From posting a message to the last tab updating took 0.427 s on the reviewed checkout, 0.496 s on updated 12 and 0.431 s on 12.1, all restricted. These single observations show no demonstrated latency improvement. They do not establish sustained capacity. |
| F20 | [Hosted connections](../backend/otterpost/hosting.py) reuse a process-local CA with full TLS verification. [Tests](../backend/tests/test_recovery.py) exercise reuse, exit cleanup and failed initialisation. |

The [specification](otterpost-spec.md) now describes the actual tools, inline skills, fixed replies, demo controls and configuration. Private notes and customer replies use separate paths. Unused models, test-only policy and the simulation time helper were removed. The production review clock uses London time directly. Artwork, historical approval mappings and compatibility columns remain. A second inference provider remains unverified. Learning stays deferred.

## 5. Qualification and rollback

| Release | Subscription | Late receipts | Receipts after 18:29 delivery | Total private reads, late / delivered | Median observed seconds, late / delivered |
| --- | --- | --- | --- | --- | --- |
| [12](recovery-12-results.json) | Full | 5/5 | 0/5 | 11 / 9 | 1.950 / 0.187 |
| 12 | Restricted | 5/5 | 0/5 | 10 / 8 | 2.162 / 0.158 |
| [12.1](recovery-12.1-results.json) | Full | 5/5 | 0/5 | 12 / 7 | 1.499 / 0.101 |
| 12.1 | Restricted | 5/5 | 0/5 | 11 / 8 | 2.454 / 0.118 |

The same local application ran all four cells. Only `followup.due` was excluded in restricted runs. On each release the webhook won four full late races and the private scheduler one. The scheduler won all restricted late cases. All measured late checks had zero simulated clock lag. A duplicate timer disposition means another wake-up won. No duplicate effects, failed trials, skips, pending checks, retries, paid calls, provider messages or bookings occurred in the matrix. Wall times include local load. The [original live-model results](phase5.md) remain separate.

- **Local checks** · 154 Python checks including backend, release inputs and report tests passed. Ruff, formatting, Pyright and web build passed. The SDK produced a legacy tracing deprecation warning. Base .NET tests passed 52 and patched tests passed 55. Each skipped the database-dependent concurrent release test. The signed offline SMS drill separately invoked that test using the repository's base test assembly against the 12.1 fixture database.
- **Integration** · Restricted suites passed 26 on 12 and 24 on 12.1. The first broad full runs passed 52 and 50 respectively with two failures each. An offline warning displaced an overdue deadline and a long BFF restart outlasted retries. Both were corrected and the failing scenarios passed on both releases. A cold 12.1 OpenAPI fetch timed out once and passed with a longer test timeout. Targeted reruns and the complete scripted matrix followed the fixes. The broad suites were not repeated end to end after every change.
- **Browser and hosting** · Twelve integrated Playwright checks per release passed across the individual runs and reruns. The 12.1 manual journey passed. The [local HTTPS rehearsal](../deploy/rehearse.py) checked TLS, private routes, authentication, signed relay and replacement. One repeat failed at Compose startup while other stacks were active. The final isolated rebuild passed, including A2A and browser session continuity across worker replacement. Hosted and carrier builds remain separate. No cloud rollout or real SMS took place.
- **Migration** · Populated rehearsals from vendor versions 7, 8 and 11 passed. Upgrading the original F22 database retained the superseded check and an injected approval handle, surfaced an existing failed batch and recovered the overdue promise after explicit takeover and return. One schedule, one receipt. The [12 → 12.1 → 12 drill](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_release_switch.py) retained a scheduled promise and sent once after rollback. It required no bookings, partner closures or outstanding external effects. Follow the [rollback limits](migration.md#recovery-upgrade-and-conditional-rollback) for any other state.

### Reproduce locally

Run from the repository root in PowerShell. Use a fresh project and an empty report directory for each release. Tests reset disposable fixtures. Keep any existing demo and its volumes separate. The [CI workflow](../.github/workflows/ci.yml) gives the complete matrix, standalone, browser, SMS and switch commands.

```powershell
uv sync --locked
uv run pytest evals/test_freeze.py::test_release_inputs evals/test_release_121.py::test_maintenance_inputs
docker build -f vendor/12.1/Dockerfile --target tests .
docker build -f vendor/12.1/Dockerfile -t otterpost-logistics:12.1 .
```

For the original release use the saved `12-a1` image. On a **clean runner without that tag**, the CI command `docker build --target desk -t otterpost-logistics:12-a1 ./platform` rebuilds the verified inputs. Never replace the saved image. Set `OTTERPOST_ORIGINAL_RELEASE=1` or `OTTERPOST_EXACT_121=1` only for the corresponding recorded image.

```powershell
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
$env:COURIER_WEBHOOK_SECRET = "otterpost-disposable-integration-only-key"
$env:OTTO_ENABLED = "true"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_E2E = "1"
$env:OTTERPOST_SCRIPTED_MATRIX = "1"
$env:OTTERPOST_PORT = "18479"
$run = Get-Date -Format yyyyMMddHHmmss
foreach ($release in "frozen", "12.1") {
    $env:COMPOSE_FILE = "compose.yaml;compose.$release.yaml"
    $contract = if ($release -eq "frozen") { "evals/test_freeze.py" } else { "evals/test_release_121.py" }
    $env:OTTERPOST_CAMPAIGN_DIR = "dist/$run-$release"
    foreach ($profile in "full", "restricted") {
        $env:COMPOSE_PROJECT_NAME = "otterpost_${run}_$($release.Replace('.',''))_${profile}_check"
        $env:EXCLUDED_EVENTS = if ($profile -eq "restricted") { "followup.due" } else { "" }
        docker compose up --build --wait --wait-timeout 150
        if ($LASTEXITCODE) { throw "Startup failed" }
        uv run pytest $contract evals/test_campaign.py evals/test_recovery.py evals/test_restricted.py evals/test_relay_recovery.py evals/test_maintenance.py
        if ($LASTEXITCODE) { throw "Inspect this project and its trial records" }
        docker compose --profile otto down
    }
    uv run python evals/report_campaign.py $env:OTTERPOST_CAMPAIGN_DIR --scripted --repetitions 5 --output "dist/$run-$release.json"
    if ($LASTEXITCODE) { throw "Inspect trial failures" }
}
```

Keep reports outside the trial directory. The reporter rejects incomplete or duplicate cells. The commands retain volumes for investigation. Remove only disposable projects after review.

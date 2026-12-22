# OtterPost build order

Start with the [three recording scenes](otterpost-spec.md#2-the-story-to-record) and [local runbook](../README.md). The [migration inventory](migration.md) maps the prior Python prototype to the split implementation. [The API change log](contract.md) separates the language port from changes to integrate Otto.

## Integrated baseline

1. **The independent desk.** ASP.NET Core serves React, signs in customers and operators, scopes snapshots and event streams, checks consent, records staff replies, fires conditional checks and owns the operational outboxes. The manual browser test must work with no Python process.
2. **Otto through HTTP.** An authenticated subscriber commits incoming events. Two workers take leases by case. A typed client reads current assigned facts and submits durable, versioned commands. The platform alone publishes a customer promise. Replace Otto before the deadline and check for one simulated receipt.
3. **Working queue.** Signed depot events and five-minute tracking polls share the same locked evidence handler. New proof can cancel queued texts. Otto owns the 08:00 London review. Staff can claim assistance, return a finding, approve a specific proposal, take ownership and explicitly return it.
4. **Failure drills.** Exercise expired claims, lost responses, interrupted premium review, missed schedules, changing authority, customer isolation, replay and no direct operational SQL. Run the upgrade test before moving populated databases.

## Phase 3A · Otto and Dispatch · integrated and verified

The baseline at `9fb41b9` covered the first two milestones and the core manual and approval paths in [milestone 3](otterpost-spec.md#10-build-plan-and-handover). The worktrees started from the shared plan in `a28d65d`. All three branches are integrated on `codex/runtime`. The [contract](contract.md#phase-3a-decisions-and-handover) keeps all 20 integrated routes and requires no database migration.

**Exit scenario.** A failed delivery needs verified access. Otto inspects the current evidence and requests help. Dispatch claims the call. Replace Python while the task is open and serve another customer. Return a finding and show Otto selecting an eligible slot. Require a courier receipt before communicating success. Repeat with an intervening delivery, a rejected approval, takeover and a lost response. Late work must leave a history without sending anything twice.

| Owner and branch | Parallel work | Verification |
| --- | --- | --- |
| Platform · `codex/platform` | Authoritative options, evidence and task deadlines, approval and assignment checks, history for superseded calls, operator reconciliation by booking ID | .NET policy tests, idempotent actions and scoped projections |
| Agent · `codex/agent` | Typed tools and read-only guidance for missed delivery, depot help and disputed proof. Let the planner choose assistance, standard redelivery, a due notification or reasoned silence from eligible actions. Preserve the premium interrupt | Scripted and adversarial tests, bounded calls, journal and checkpoint recovery |
| Web · `codex/web` | Dispatch evidence, urgency, decision history, explicit handback context, late findings and uncertain booking checks | TypeScript build and a new Dispatch browser journey |
| Integration · `codex/runtime` | Maintain the contract, exercise the real service boundary, package guidance, run failure drills, browser checks and a bounded live check | Both images, disposable Postgres, replay and audience assertions, updated runbook and results |

### Phase 3A shared contract

- Keep the existing versioned actions and snake case wire format. The assigned-case response adds top-level `delivery_options` as an array of eligible standard slot IDs (initially `standard-am`). Keep `finding`, `parcel.evidence_id` and `actions`. Restrict options by evidence and current booking state. Premium decisions stay bound to a separate approval. Never expose staff notes to the planner.
- Use `assist`, `book`, `send` and `review` with existing fields. A private review records a bounded reason in `body`. Preserve the existing no-inference filters for unchanged tracking, ordinary receipts and routine daily checks. Carry `trace_id` on decisions when available. Derive actor, generation, evidence and destination from trusted state. Always recheck permissions in .NET.
- Dispatch-only parcel fields are nullable `task_detail` (object with `question`, `evidence`, `checks`, `next_action` strings), `booking_id` and `superseded_task_id` (UUIDs). Keep existing `task_expiry`, `task_status`, `booking_status`, `clock_at` and timeline. Use the simulated clock for urgency. Keep findings and decisions private.
- Staff use `handback` with a required nonblank `body` sent as `ownership.returned` payload `note`. Replan against fresh evidence. `late_finding` takes the superseded claim ID as `evidence_id` and a nonblank `body` for history only. `reconcile` takes the uncertain booking ID as `evidence_id` and checks the existing courier operation without resubmitting. All three use a request ID and expected version. Reject stale or unauthorised actions.

### Verification

- The .NET suite passed 15 tests. The offline Python suite passed 75. Ruff, Pyright, TypeScript and the production web build passed.
- The [recording suite](../evals/test_recording.py) passed all 22 scenarios on disposable Postgres. Seven were repeated on the final worker image, including approval and rejection with customer chat already queued. The worker resumes the decision before processing the ordinary thread. The uncertain-booking drill seeds an ambiguous operation and tests recovery with and without a provider receipt.
- All five Chrome tests passed across manual and integrated stacks. The [Dispatch journey](../web/tests/phase3a.spec.ts) checks private handback decisions, redelivery confirmation and a delivery that supersedes a call while the operator is typing.
- Two [live synthetic scenarios](contract.md#phase-3a-live-checks) passed with OpenRouter and LangSmith. SMS and courier delivery remained simulated. The route audit found no deprecated requests.

## Phase 3B · Dispatch follow-through · integrated and verified

All three branches started from the shared plan at `68569f7` and are integrated on `codex/runtime`. The [Dispatch journey](../web/tests/phase3b.spec.ts) demonstrates rating an earlier decision, reopening a disputed delivery, checking the original proof, exchanging messages and recording a resolution. The [service rehearsals](../evals/test_dispatch.py) also leave a depot call unanswered while Otto is down. Dispatch receives one escalation and retains the same authority when Otto returns.

| Worktree | Owner and scope | Acceptance |
| --- | --- | --- |
| `codex/platform` | .NET, platform tests and migration 009 | Versioned, idempotent staff commands, separate proof and resolution, private ratings, once-only overdue escalation across the workspace |
| `codex/agent` | Python worker, adapters and tests | Accept redacted operator feedback without inference, link ratings to existing traces, keep disputed cases out of automatic action |
| `codex/web` | Both portals and browser coverage | Rate an Otto decision, review disputed proof, resolve it and prioritise overdue tasks on desktop and mobile |
| `codex/runtime` | Integration, recording checks and docs | Rehearse upgrades and failure cases, verify audience boundaries, hosted feedback and all three recording scenes |

### Shared contract

- Use the existing staff actions endpoint with request ID and expected version. `feedback` targets an Otto timeline `decision_sequence` with `rating` of `helpful` or `needs_review` and optional private `body`. Offer it once per decision, including offline decisions and closed cases. Staff timeline entries include `can_rate` and nullable `rating`. Never let feedback change operational authority.
- Only the platform resolves the original trace. For traced decisions publish `operator.feedback` with `trace_id` and `rating` only, using the feedback receipt as `causation_id`. Keep the local record authoritative. Otto may attach numeric LangSmith feedback under `operator_helpful` with the same UUID. No comment, customer data or raw replay exports. Dataset comparison remains in phase 5.
- `reopen_dispute` and `resolve_dispute` each require a nonblank private `body`. Expose boolean `dispute_open` to both portals. Keep `delivered_at` and original proof intact. An open dispute belongs to Dispatch and allows customer chat and staff replies. Only Dispatch can close it. Keep automation, new bookings and delay texts disabled. Use neutral shared notices. Late scans cannot reopen or settle the dispute.
- On the simulated clock, escalate an open or claimed overdue access task once, privately. Keep its ID, assignee and permissions. Dispatch sees `task_escalated_at` and the existing `overdue` filter. Use the existing `expire` simulator action to demonstrate this. Premium approval expiry stays strict.

### Verification

- The platform readiness check now expects schema 9. The upgrade preserved a pending deadline from v7 and an open depot task from v8. The [updated contract](contract.md#phase-3b-feedback-disputes-and-escalation) retains all 20 routes.
- All 20 .NET tests, 87 offline Python tests, 25 integration scenarios and six Chrome tests passed across isolated projects. A cold-start sign-in timed out in one parallel run. The replacement scenario passed in isolation. The test fixture now allows 15 seconds for sign-in only.
- Both [live checks](contract.md#phase-3b-live-checks) passed. Ratings are final and hosted export is best effort. The local private record is authoritative. SMS and courier actions remained simulated.

## Phase 4A · Controlled two-way SMS · integrated, carrier test pending

The three worktrees started from the shared plan at `6a2324b` and are integrated on `codex/runtime`. The [SMS runbook](sms.md) covers the simulated phones, signed fixture and separate filming setup. The [contract](contract.md#phase-4a-sms) covers all 22 platform routes. Use schema 11 and the matched platform, portal and Otto builds.

| Worktree | Scope | Verification |
| --- | --- | --- |
| `codex/platform` | Outbound outbox, versioned staff release, real UTC segment budget, status reconciliation and migration 010 | Lost response, replay, stale generation, refusal after cancellation and no blind resubmission |
| `codex/agent` | Inbound SMS routing and opt-out, migration 011 and Otto’s channel boundary | Unknown sender, duplicate SID, ambiguous case selection, immediate STOP and no new model authority |
| `codex/web` | Named simulated inbox, masked contact, status, opt-out, case picker and explicit Dispatch release | Mobile and desktop journeys without a live SMS provider |
| `codex/runtime` | Twilio SDK verification, provider transport, application wiring, migrations bootstrap, integration tests and runbook | Signed offline requests with synthetic credentials, provider doubles, clean upgrade, browser checks and regression tests |

### Shared contract

- `SMS_PROVIDER` defaults to `simulated`. Twilio accepts callbacks even with outbound disabled. Check the SDK signature against a configured public HTTPS origin, then the account, sending and receiving numbers. POST `/hooks/twilio/inbound` and `/hooks/twilio/status/{notificationId}`. Return empty TwiML after durable inbound intake.
- Enrol a single demo customer per Twilio deployment, with a single allowlisted number. Accept unambiguous replies through the existing customer event path. Direct ambiguous replies to a signed-in case picker. Never forward a sender, destination, credentials or transport headers to Otto.
- Keep existing commitment statuses. Add parcel fields `sms_mode` (simulated, disabled or live), `sms_contact` (masked), `sms_status`, `sms_opted_out`, `sms_clarification` and `can_release_sms`. Expose no provider identifiers. Use customer commands `sms_reply`, `sms_stop` and `sms_select` with request ID and expected version. Dispatch alone may submit `release_sms` with a matching generation for one eligible queued text. Clock advances, replay and agent commands cannot release live texts.
- Keep live sends off in Compose and CI. A live release requires deployment opt-in, a server-side one-use authorisation, fresh evidence, current consent, matching ownership and real UTC budget. A timeout after submission is uncertain. Reconcile it using signed callbacks. Never retry an ambiguous submission.

### Verification

- The [browser journeys](../web/tests/phase4a.spec.ts) cover a simulated delay text, SMS reply, choosing between two open cases, account-wide STOP and the Dispatch release flow. The release journey intercepts API calls in the browser.
- The [signed rehearsal](../evals/test_twilio.py) uses real Postgres and an in-memory provider transport. Concurrent retries produced one HTTP submission and one charge. A signed callback reconciled a lost response. Duplicate and older statuses left one sent message and no parcel proof. Demo reset retained the charge, used arm, provider deduplication keys and opt-out.
- The v7 to v11 upgrade preserved the pending commitment. All 22 recording scenarios, three Dispatch scenarios, two simulated SMS scenarios, the signed rehearsal and eight browser journeys passed. The offline suites passed 52 .NET tests and 92 Python tests. The separate .NET release test ran inside the signed rehearsal.
- The live OpenRouter and LangSmith redelivery scenario verified five metadata-only decision traces and simulated receipt feedback. Across Alex and Sam, 12 settled calls cost USD 0.000321005. SMS and courier effects stayed simulated.
- No live Twilio traffic. Confirm the account, two-way number, HTTPS hooks and the author's opt-in before the single real carrier rehearsal. This remains the outstanding 4A check.

### Following increments

4B covers A2A interoperability and hosted deployment. 5 covers context compaction, governed memory, held-out evaluation and article evidence. The [revised specification](otterpost-spec.md) remains the source of acceptance criteria.

## Further parallel work

| Stream | Can start independently | Depends on |
| --- | --- | --- |
| Platform | Reconcile any unresolved SMS submission against provider records | Dedicated account and a retained notification history |
| Channels | Rehearse the real two-way phone journey | Eligible UK number, HTTPS ingress, opted-in destination and one explicit release |
| Otto | Dispute handling, context rollover and reviewed memory | Held-out evaluation fixtures before promoting any change |
| Peer | Extend the scoped refund fixture with Agent Card discovery and SDK interoperability | Pin the A2A binding and test a second peer identity |
| Hosting | Harden both images and migrations for private networking, TLS and rotation | Disable simulator controls, remove fixed fixture credentials and verify backup restore |
| Evaluation | Add long transcripts, referral quality, live comparisons and repeated recovery campaigns | Publish measured results only after collecting denominators |

Keep one owner for each migration number, API schema and external effect. Start each worktree from the integrated baseline. Use a distinct Compose project, host port and test URL for each.

For a fresh clone with no existing feature branches, equivalent sibling worktrees can be created as follows.

```powershell
git worktree add -b codex/runtime ../otterpost-runtime HEAD
git worktree add -b codex/platform ../otterpost-platform HEAD
git worktree add -b codex/agent ../otterpost-agent HEAD
git worktree add -b codex/web ../otterpost-web HEAD
```

In each checkout use .NET 10 and run `uv sync --locked` and `npm ci --prefix web`. Use separate Compose project names for separate volumes and ports for separate listeners. Example for the runtime checkout.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_runtime"
$env:OTTERPOST_PORT = "8011"
$env:OTTERPOST_URL = "http://127.0.0.1:8011"
docker compose up --build --wait
```

Use `otterpost_agent` on 8012, `otterpost_web` on 8013 and `otterpost_platform` on 8014. Set the matching `OTTERPOST_URL` for Vite and Playwright. Run destructive recording checks only on the separate disposable projects described in the [README](../README.md). Worktrees isolate files. They share the Docker daemon and any external accounts.

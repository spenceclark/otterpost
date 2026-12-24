# OtterPost build order

**For work on Otto himself, start with [the agent contract](otto.md).** This page records how the platform was built.

For the two-day *Meet Otto* journey, see [Amendment 02](otterpost-amendment-02-investigations.md) and the [implemented investigation profile](investigations.md).

For the existing pilot, start with the [four recording scenes](otterpost-spec.md#2-the-story-to-record) and [local runbook](runbook.md). The [migration inventory](migration.md) maps the prior Python prototype to the split implementation. [The API change log](contract.md) separates the language port from changes to integrate Otto.

## Historical integrated baseline through 4A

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
- The [recording suite](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py) passed all 22 scenarios on disposable Postgres. Seven were repeated on the final worker image, including approval and rejection with customer chat already queued. The worker resumes the decision before processing the ordinary thread. The uncertain-booking drill seeds an ambiguous operation and tests recovery with and without a provider receipt.
- All five Chrome tests passed across manual and integrated stacks. The [Dispatch journey](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/phase3a.spec.ts) checks private handback decisions, redelivery confirmation and a delivery that supersedes a call while the operator is typing.
- Two [live synthetic scenarios](contract.md#phase-3a-live-checks) passed with OpenRouter and LangSmith. SMS and courier delivery remained simulated. The route audit found no deprecated requests.

## Phase 3B · Dispatch follow-through · integrated and verified

All three branches started from the shared plan at `68569f7` and are integrated on `codex/runtime`. The [Dispatch journey](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/phase3b.spec.ts) demonstrates rating an earlier decision, reopening a disputed delivery, checking the original proof, exchanging messages and recording a resolution. The [service rehearsals](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_dispatch.py) also leave a depot call unanswered while Otto is down. Dispatch receives one escalation and retains the same authority when Otto returns.

| Worktree | Owner and scope | Acceptance |
| --- | --- | --- |
| `codex/platform` | .NET, platform tests and migration 009 | Versioned, idempotent staff commands, separate proof and resolution, private ratings, once-only overdue escalation across the workspace |
| `codex/agent` | Python worker, adapters and tests | Accept redacted operator feedback without inference, link ratings to existing traces, keep disputed cases out of automatic action |
| `codex/web` | Both portals and browser coverage | Rate an Otto decision, review disputed proof, resolve it and prioritise overdue tasks on desktop and mobile |
| `codex/runtime` | Integration, recording checks and docs | Rehearse upgrades and failure cases, verify audience boundaries, hosted feedback and all three recording scenes |

### Shared contract

- Use the existing staff actions endpoint with request ID and expected version. `feedback` targets an Otto timeline `decision_sequence` with `rating` of `helpful` or `needs_review` and optional private `body`. Offer it once per decision, including offline decisions and closed cases. Staff timeline entries include `can_rate` and nullable `rating`. Never let feedback change operational authority.
- Only the platform resolves the original trace. For traced decisions publish `operator.feedback` with `trace_id` and `rating` only, using the feedback receipt as `causation_id`. Keep the local record authoritative. Otto may attach numeric LangSmith feedback under `operator_helpful` with the same UUID. No comment, customer data or raw replay exports. See [Phase 5](phase5.md) for dataset comparison.
- `reopen_dispute` and `resolve_dispute` each require a nonblank private `body`. Expose boolean `dispute_open` to both portals. Keep `delivered_at` and original proof intact. An open dispute belongs to Dispatch and allows customer chat and staff replies. Only Dispatch can close it. Keep automation, new bookings and delay texts disabled. Use neutral shared notices. Late scans cannot reopen or settle the dispute.
- On the simulated clock, escalate an open or claimed overdue access task once, privately. Keep its ID, assignee and permissions. Dispatch sees `task_escalated_at` and the existing `overdue` filter. Use the existing `expire` simulator action to demonstrate this. Premium approval expiry stays strict.

### Verification

- The platform readiness check now expects schema 9. The upgrade preserved a pending deadline from v7 and an open depot task from v8. The [updated contract](contract.md#phase-3b-feedback-disputes-and-escalation) retains all 20 routes.
- All 20 .NET tests, 87 offline Python tests, 25 integration scenarios and six Chrome tests passed across isolated projects. A cold-start sign-in timed out in one parallel run. The replacement scenario passed in isolation. The test fixture now allows 15 seconds for sign-in only.
- Both [live checks](contract.md#phase-3b-live-checks) passed. Ratings are final and hosted export is best effort. The local private record is authoritative. SMS and courier actions remained simulated.

## Phase 4A · Controlled two-way SMS · verified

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

- The [browser journeys](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/phase4a.spec.ts) cover a simulated delay text, SMS reply, choosing between two open cases, account-wide STOP and the Dispatch release flow. The release journey intercepts API calls in the browser.
- The [signed rehearsal](../evals/test_twilio.py) uses real Postgres and an in-memory provider transport. Concurrent retries produced one HTTP submission and one charge. A signed callback reconciled a lost response. Duplicate and older statuses left one sent message and no parcel proof. Demo reset retained the charge, used arm, provider deduplication keys and opt-out.
- The v7 to v11 upgrade preserved the pending commitment. All 22 recording scenarios, three Dispatch scenarios, two simulated SMS scenarios, the signed rehearsal and eight browser journeys passed. The offline suites passed 52 .NET tests and 92 Python tests. The separate .NET release test ran inside the signed rehearsal.
- The live OpenRouter and LangSmith redelivery scenario verified five metadata-only decision traces and simulated receipt feedback. Across Alex and Sam, 12 settled calls cost USD 0.000321005. SMS and courier effects stayed simulated.
- The original 4A checks used no live carrier traffic. The later [IE1 rehearsal](sms.md#verified-carrier-rehearsal) completed the live check with the separate filming build.

## 4A.1 · Before 4B

Start from clean codex/runtime f9bcf17, identical product to 61da0bd. Preserve the 22-route schema 11 comparison and historical results above.

1. **4A.1a** — split the product, adopt generic assignment, permissions, notes and subscriptions, migrate populated stores and retain external receipts. Build and test vendor alone, then vendor plus BFF without worker credentials, then all three.
2. **Freeze gate** — check the effective schema, contracts, image, signed notifications, limited principal, rollback, isolation and regressions. Record the release identity before changing the subscription.
3. **4A.1b** — compare full and restricted runs on that same release. Verify durable private checks, missed callbacks, replacement, takeover and delayed duplicates. Register supported capabilities and gaps.

| Worktree | Scope and dependencies |
| --- | --- |
| runtime | Own Compose, migration cutover, release evidence and isolated eval projects. Integrate before freezing |
| platform | Own vendor schema, service grants, HTTP contract, courier and SMS effects and platform.tests. Contract tests only after freeze |
| agent | Separate BFF sessions and relay from worker inbox, model and checkpoint jobs. Test via HTTP once vendor contract lands |
| web | Keep both sites on the BFF origin. Test scope, worker outage, staff activity, note correction and SMS |
| Later | SDK discovery, local rehearsal and temporary cloud verification follow 4A.1b in 4B. Phase 5 retains compaction, reliability, held-out evaluation and article evidence. Learning requires separate release |

**Freeze recorded 2026-12-23T01:26:51+00:00.** The [release manifest](vendor-release.json) records the local image, DLL, inputs, service grants, subscription and standalone booking event. The gate passed standalone, manual Chrome, both upgrade fixtures, signed offline SMS and 27 integrated checks (four recording cases reserved for the full run). The frozen overlay removes the vendor build context. Only service provisioning and subscription configuration may differ between profiles.

Use db, migrate, partner, backend (vendor), bff, optional checkpoints and otto. Each runtime checks its own store. Keep model secrets only on otto and vendor credentials away from the worker. The manual profile requires FastAPI and no inference.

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

Use `otterpost_agent` on 8012, `otterpost_web` on 8013 and `otterpost_platform` on 8014. Set the matching `OTTERPOST_URL` for Vite and Playwright. Run destructive recording checks only on the separate disposable projects described in the [runbook](runbook.md). Worktrees isolate files. They share the Docker daemon and any external accounts.

## Constrained integration evidence

**23 December 2026 · local exercise.** This was a fictional engagement on codex/runtime starting from f9bcf17. The two added briefs after 61da0bd changed no executable inputs. The old schema 11 stack ran db, migrate, partner and backend with optional checkpoints and otto. Its ASP.NET process served the browser. The [22-path capture](phase4a-openapi.json) and [synthetic browser and event samples](4a-baseline.json) preserve Alex’s confirmed promise, Dispatch visibility, the original sequence and consent event. The dated 4A results above are the original benchmark.

The fresh baseline produced 52 regular .NET passes and 92 offline Python passes. Two initial integration invocations overlapped on a shared disposable project, so their results were discarded. An isolated archived run stopped after six passes at an HTTP 429. The separate archived recording run passed 21 of 22. The failed equality check observed the independent tracking poll changing only the freshness flag. The current [rehearsal](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py) checks protected state while allowing the poll to finish. The old checkout was left intact.

### What changed before the freeze

The [contract comparison](contract.md#capability-register) covers paths, permissions, payloads, operation identity and effects. The [migration record](migration.md#upgrade-and-rollback) separates three SQL owners, retaining 001 through 011. A fresh standalone install and the integrated upgrade produced the same operational DDL. The [limited principal](../evals/vendor.sql) had read, assist and notes access. It saw its assigned case, appended an internal note and created a task. A second account’s case and approval were denied. Staff completed a booking. The separate HTTP listener rejected its first delivery, then received the same signed ID on retry. The [standalone probe](../evals/vendor_probe.py) checked the actor and booking confirmation. No Otto or application schema was installed there.

The manual stack served both sites with worker schema use revoked, no running worker, no inference keys and no planner initialization. The integrated gate included approval, rejection, opt-out, takeover, dispute, escalation, booking reconciliation and an actual BFF kill after the vendor wrote its receipt. These are preparation results. The image was then frozen at **01:26:51 UTC**. See the [manifest](vendor-release.json) and [Compose overlay](../compose.frozen.yaml). The ID is local to Docker, not a published registry digest.

### Who wakes the agent?

The scripted takes use the same worker and BFF code in both profiles. Only the subscription excludes followup.due in the restricted profile. No vendor changes or new privileged operational writes support recovery. The existing recording suite still uses isolated setup data for ambiguous provider outcomes and fault injection. The restricted drills drive business changes through HTTP. Their failure triggers affect the application or worker store alone. Inspection SQL verifies results independently.

| Take | Observed result |
| --- | --- |
| Missing callback and lost local save | Killed Otto inside its receipt transaction after upstream commit. Replacement recovered one command in two attempts. One public schedule, one private check, one confirmed simulated receipt. No due event in the application relay or worker platform source |
| Detection | The restricted drill took one or two additional BFF case reads, each reading facts and current internal notes. The normal review list and ordinary pre-decision read are excluded. The clock showed 18:30 at detection, zero simulated lateness. Elapsed time from advancing the clock to a visible receipt was 2.06, 3.25, 2.08, 2.28 and 1.50 seconds in five local runs. These are individual observations |
| Delivery at 18:29, cancellation, STOP or transfer | Four independent restricted takes superseded the private check. Zero outbound rows. No customer text |
| Missing fresh evidence | Stopped the partner. Four checks with backoff left the item unresolved and visible in Dispatch. One human takeover, then one staff-authorised simulated send after a successful poll |
| Delayed and repeated notification | Stopped Otto, let the signed event reach FastAPI and injected a second signed ID for the same occurrence twice. On restart two case workers shared the queue. The timer and two delivery IDs produced one inbox occurrence and one command. Two redundant wake-ups were avoided plus one exact duplicate at intake. Repeating after takeover produced zero sends |
| Recovery and authority | Killed the BFF between vendor commit and HTTP completion. Replay recovered one schedule and receipt. A separate check held the graph checkpointer while a dispatcher took ownership. The stale plan issued no reply. No cross-role SQL privileges |
| Operator continuity | The same open Dispatch tab showed the worker outage and recovery. An operator took ownership and replied once. The delivery instruction was corrected from Mill Lane gate 3 to gate 4. Customer projections and the peer omit notes. Only the latest verified instruction enters the active model request |
| Live model smoke test | Restricted subscription, scripted courier and simulated SMS. OpenRouter selected 18:30, continued one thread through replacement and returned one simulated receipt. Six calls settled for USD 0.000138384. Tracing was disabled |

### Verification on Windows and Docker Desktop

| Check | Fresh result |
| --- | --- |
| .NET 10 build and test | Clean build, 52 passed. The database-dependent release test skipped here and passed twice inside the separate signed fixture |
| uv and Python 3.14 | 96 offline tests passed. Ruff checks, formatting and Pyright passed. The provider adapter test confirmed the latest shared and private observations appear in the active model read and stay out of checkpoints and trace exports |
| Full subscription | 36 passed in the combined run including all 22 recordings, 3 Dispatch, 2 simulated SMS, 5 boundary checks, 2 release comparisons and 2 delivery races. Six restricted cases and the signed rehearsal skipped by design. The additional service-note test passed separately under both profiles |
| Restricted subscription | 9 passed including all 6 omission scenarios, both release comparisons and BFF crash recovery. Repeated after note isolation changes. The separate worker-note test checked author, reported status, scope, spoof rejection and replay |
| Twilio offline | Passed in a fresh isolated database. Reusing an earlier rehearsal volume correctly retained its provider tombstones and failed the empty-store precondition. The fresh signed test used no carrier network |
| React and browser | TypeScript and Vite production build passed. Nine Chrome journeys passed across manual and integrated suites. The clock assertion now includes London. The first manual sign-in allows 15 seconds on a cold stack |
| Standalone and upgrade | Standalone service and webhook probe, v7 deadline and v8 open-task upgrades, populated v11 transaction rollback and transfer, historical staff access without Otto and cross-role denials passed |
| Freeze | Both profiles matched the local image ID, DLL, input hashes, 14 paths and effective operational schema. See the [case captures](4a1-cases.json) and [capability register](contract.md#capability-register) |

The suites ran locally. The [CI definition](../.github/workflows/ci.yml) reproduces the disposable projects and omits paid inference. A run of the hosted CI service was outside this exercise.

**Limits.** The polling fallback covers receipt-backed delay checks. Older receipts lacking the obligation tuple need full delivery or Dispatch review. The independent subscriber and synthetic provider stand-ins are local. The historical redirect and case isolation were checked without contacting LangSmith. The frozen version still lacks the filming clock. The separate [carrier build](sms.md#filming-setup) implements that request. Neither a reverse production cutover nor remote deployment was attempted. The peer at that gate used the original HTTP fixture. Learning remains separate.


## IE1 carrier rehearsal before 4B

On 23 December 2026 the separate filming build exercised the real carrier through the local customer and Dispatch APIs. One approved SMS segment was delivered, one incoming reply reached the correct case and the scripted planner answered in the portal. The signed receipt appeared once. The handset response did not trigger another SMS. The incoming webhook was cleared and the temporary tunnel closed. The regular stack stayed local.

The carrier build passed 59 .NET checks. The database-dependent release test ran in the signed rehearsal, including concurrent submission and day-limit checks. The frozen release input check, 107 backend tests, Ruff, Pyright, the web production build and both SMS Chrome journeys passed. The browser release test uses intercepted responses. See the [contract diff](contract.md#carrier-variant) and [SMS runbook](sms.md#filming-setup).

## 4B · A2A and local hosting rehearsal

**23 December 2026.** Verified [A2A discovery and status](contract.md#refund-desk-fixture) over HTTP+JSON 1.0 with a separate scripted SDK client. The caller obtained one inbox row after repeated sends, no inference or customer timeline entry, the same completed result after replacing Otto and denial after Dispatch took over. The original vendor image ID, DLL, OpenAPI, input hashes and database schema still matched the freeze.

The [staging runbook](hosting.md) covers four image targets, a separate [hosted vendor patch](contract.md#hosted-staging-variant), five database roles plus a migration login, and the App Platform spec. Local checks passed for the doctl offline schema, non-superuser migration and checkpoint replay on Postgres 17, login hash mismatch rejection, TLS, real clock recovery, private routes, CSRF, signed relay, scripted portal reply and task persistence across worker replacement. The [CI job](../.github/workflows/ci.yml) uses a disposable Docker project.

**Regression evidence.** The backend and release-input selection passed 134 tests. The wider integration run passed 34 of 35 on the first pass. The remaining test expected a missing Twilio signature to reach the simulated vendor. It now checks the BFF refusal (403) and the disabled vendor route (404) separately. All five targeted reruns passed, including both SMS journeys, SDK replay and both release checks. The separate synthetic signed callback lifecycle and both SMS Chrome scenarios passed. Ruff, Pyright and the web production build passed.

### Temporary cloud rehearsal

The existing Supabase Postgres 17 project was empty of OtterPost roles and schemas. The session pooler on port 5432 verified the certificate chain and hostname but ignored startup search-path options. Some pooled sessions also retained old role defaults. The app now sets search paths after connection. A dedicated non-superuser migrated the private schemas and a separate owner installed checkpoint tables. The migration versions were 12 (vendor), 2 (application), 3 (Otto) and 9 (checkpoints). Neither the anonymous nor the authenticated Supabase API role could use the four schemas. The public schema held no tables.

DigitalOcean accepted the four image digests from a temporary Basic registry in London. The initial deployment failed health checks because the .NET hostname filters rejected the platform’s changing probe IPs. The revised spec accepts those probes on the two internal-only services. Business authentication remains in place. The second deployment reached 18 of 18 steps.

The HTTPS checks exercised both portal pages, the Dispatch queue, Alex’s login, case isolation, an authenticated event stream, Secure cookies, CSRF rejection, the real clock and denial of public access to internal, simulator, Twilio and agent endpoints. The public demo password failed. Replaying one synthetic message produced one customer turn, one delivered relay event and one Otto reply. Both sessions were signed out. The SMS spend ledger stayed empty.

A fresh deployment of the same digests completed all 18 steps, including the pre-deploy job. The same HTTPS checks and request ID still produced one customer message, one delivered relay event and one Otto reply. After sign-out the portal session count and SMS spend count were both zero. DigitalOcean listed neither the temporary app nor its registry after cleanup. The [retained staging database](hosting.md#retained-staging-database) contains the synthetic history and role grants. No public app or running worker remains.

**Limits.** A2A discovery and takeover were exercised in the isolated local network. The cloud check verified that the private routes stayed off public ingress. No live SMS, paid inference, LangSmith export or hosted CI run took place in 4B. Sustained load, a real deadline during a cloud rollout, production rollback and the separate refund agent remain untested. Phase 5 and learning remain separate.

## Phase 5 reliability campaign

On 23 December 2026 we exercised the original Logistics 12 image under both subscriptions. The [experiment and reproduction steps](phase5.md) and [scored trials](phase5-results.json) give the denominators, method and limitations. Ten late parcels produced ten simulated receipts. Delivering one minute before the check suppressed all ten remaining sends. The private scheduler admitted one of five full-profile due events and all five restricted ones.

A separate scripted run forced history compaction, rotated the active thread, replaced the worker and checked the original promise. A simulated model outage exhausted its retry budget and surfaced once in Dispatch. Flagged decisions can now select an offline regression test from Dispatch without exporting the conversation. No changes to the vendor, hosted services or carrier were required for this phase. Learning remains separate.

## Recovery and Logistics 12.1

The [fourth recording scene](scene4.md) compares a second failed delivery in both portals on 12 and 12.1. The [five-stage plan](review-action-plan.md) and [results](recovery-results.md) cover F1–F22. The original 12 image, manifest and Phase 5 evidence remain intact. OtterPost's recovery changes run on both releases. The [12.1 register](contract.md#logistics-121-maintenance-release) records the five vendor defects and the separate build.

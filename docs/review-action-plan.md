# Review action plan · Recovery and Logistics 12.1

**23 December 2026 · [Implementation results](recovery-results.md)** · The [review](code-review-opus.md) covers F1–F21 at `693914e`. F22 comes from a subsequent offline handback probe. The stages below preserve the original plan. The results distinguish the checks run locally from remaining deployment checks.

**Goal** · Every promised check should finish, be superseded for a recorded reason, or leave Dispatch with a concrete next action. A failed operation must never authorise a duplicate effect or silently block the next customer message.

## 1. Preserve the experiment and capture failures

**Integration owner** · Keep the original [manifest](vendor-release.json), [OpenAPI](vendor-12-openapi.json), [effective schema](../db/vendor/schema.sql), all hashed inputs, [Compose overlay](../compose.frozen.yaml) and [freeze tests](../evals/test_freeze.py) unchanged. Preserve the [4A.1 captures](4a1-cases.json), [Phase 5 report](phase5.md) and [raw scores](phase5-results.json). Never repoint `otterpost-logistics:12-a1` to 12.1. Distinguish an exact original image from a rebuild of verified inputs.

1. Run the existing freeze checks. Record the commit, image IDs, DLL hash, database versions, subscription exclusions and results in a fresh run directory. Use disposable projects, scripted inference and simulated SMS.
2. Turn the review's reproductions into deterministic tests. Use controlled barriers at command save, vendor commit, response and event delivery. Record each failure on the affected release before fixing it. Test through public or supported service APIs. Keep fault injection and SQL assertions in the test harness.
3. File the [five vendor reports](contract.md#logistics-121-maintenance-release) with a manual reproduction, expected result and impact on other clients. Keep the original review as evidence. Track actual outcomes in the release record.

**Sequence** · Steps 2 and 3 below can proceed independently after baseline capture. Prove the application fixes on Logistics 12 before adopting 12.1. Step 4 covers the remaining application work. Step 5 gates release.

## 2. Repair recovery against frozen Logistics 12

### F22 · A handback before the deadline can strand a promised text

**Worker owner · First regression** · Schedule at 14:00 for 18:30, take over at 17:00 and return the case at 17:30. Wait for handback processing before advancing the clock. Withhold `followup.due` throughout. The offline probe produced a monitoring review at handback and classified the original timer as superseded at the deadline. Confirm the missing send through Compose before treating it as reproduced end to end.

The [vendor changes assignment](../platform/Actions.cs#L196) while the public commitment survives. The [old timer](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/timers.py#L14) correctly loses authority. Only a [schedule receipt](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/commit.py#L59) currently creates a timer, and the [timer key](../db/otto.sql#L29) already exists for this generation.

- On explicit handback, read current vendor facts. If the existing promise remains eligible, durably re-arm the private check for the new assignment before acknowledging the handback. Use the existing commitment, generation and deadline. Never issue a second schedule. Preserve supersession history and fence delayed responses from the old assignment.
- Cover handback before, at and after the deadline, repeated handbacks, worker replacement and a late webhook racing the timer. Check the existing inbox uniqueness rule when an old assignment already claimed the occurrence. Reconcile any previous send before permitting another decision.
- In both profiles require one public promise and one simulated receipt for a still-late eligible case. Require zero sends for delivery at 18:29, cancellation, STOP or retained human ownership. Verify that the restricted event never entered either inbox. Exercise a staff-created promise handed to Otto too.

### F7 · Preserve the deadline retry allowance

**Worker owner** · Separate total observations, the lease or claim counter and attempts made when the vendor clock confirms the deadline has arrived. Keep retry backoff for unknown clocks, bound prolonged outages and surface them to Dispatch. Never infer that a promise is due from host time.

Extend [restricted tests](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_restricted.py) with more than four early reads, a missing clock, a delayed first poll and recovery. Verify one send on recovery, no send on persistent stale evidence, and an actionable overdue case after four unsuccessful due checks. Race two schedulers and a delayed read. Preserve the historical meaning of the Phase 5 read count.

### F2 and F5 · Make failures recoverable across both queues

**BFF and worker owners** · The [relay](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L65) orders events per case. The [worker](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/batches.py#L136) also prioritises an existing batch. Test recovery through both.

- Record definite rejection separately from an unknown submission outcome. A confirmed assignment rejection must stop blocking unrelated receipts. For a lost response, reconcile the original request ID and payload. Never infer rejection from elapsed time or discard a pending approval handle.
- Bound waits for unmatched receipts. Persist unresolved correlations for reconciliation, expose them to staff and allow unrelated work to proceed without reordering dependent effects. Include a repair path for existing orphan rows.
- Reread on version conflict. Retry transient errors with backoff and jitter, respect throttling and surface unresolved work after three attempts. Stop retrying permanent validation errors. Report premium graph failures, exhausted conflicts and unavailable dependencies once through a durable failure record. Keep reporting separate from consent cancellation and preserve the original command identity.
- Reproduce takeover during submission, a staff schedule and receipt, handback and a new customer message. Require one reply and no stale action. Repeat with a committed response lost, delayed premium approval, persistent 422, 429 and 5xx responses, and a restart. Verify another case progresses and the blocked case recovers without database edits.

### F8, F15 and F16 · Make outages visible

**BFF, worker and web owners** · Supervise the relay, log unexpected exceptions safely and track heartbeat age, oldest waiting event and last successful delivery. Expose degraded automation separately from portal readiness. Add worker liveness alongside readiness. Show paused, offline, retrying and failed work distinctly in Dispatch with a next action. Clear recovered warnings while retaining history.

Inject a relay exception, stop the worker, pause automation and restart each process. Verify manual operations remain available, an intentional pause stays paused and queued events drain once. Test the queue and case detail together.

Use additive, independently versioned [application](../db/application.sql) and [worker](../db/otto.sql) migrations where needed. Rehearse populated upgrades with outstanding commands, approvals, timers and existing failures. Recover through each service's own store and supported HTTP calls.

## 3. Qualify Logistics 12.1 independently

**Vendor owner** · Build from verified Logistics 12 inputs in an isolated build directory. Keep a reviewed patch, Dockerfile and tests under `vendor/12.1/`, following the separate [carrier build](https://github.com/spenceclark/otterpost/blob/95c876b/carrier/Dockerfile) pattern. Run .NET tests against the patched source. Give backend and partner the same new image, proposed tag `otterpost-logistics:12.1`, via a separate `compose.12.1.yaml`. Retain schema 12 if practical. If persistence must change, ship a separate forward migration, effective schema snapshot and tested rollback procedure. Never edit a frozen migration.

Use the [contract register](contract.md#logistics-121-maintenance-release) to drive standalone checks with no Otto or BFF. Then run the same journeys through the portals.

| Finding | Acceptance test for 12.1 |
| --- | --- |
| F1 | Confirm redelivery, apply a distinct later failure, obtain fresh depot evidence and confirm a second booking. Replay duplicate, unchanged, late and conflicting scans. None may retire a live booking or reuse the first approval. Confirm the Dispatch buttons and Otto's options agree with the vendor. |
| F3 | Compare customer, operator and service cancellation. Extend the [outage test](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py#L770) to inspect the customer timeline. No false attribution, invented promise, internal error or text. |
| F4 | Simulate no submission, a lost confirmation and a late confirmation racing staff resolution. A timeout or lookup miss alone leaves the booking uncertain. Only verified absence permits a new attempt. Replaying resolution never posts to the courier. |
| F6 | Reverse arrival order for equal-time conflicts. Exercise a later same-status scan from each source, stale proof, staff resolution and intervening delivery. Require an auditable outcome, preserve proof and never restore cancelled consent. |
| F13 | Exercise simulated and signed offline inbound SMS before, during and after a dispute. Test two eligible cases, explicit selection, STOP and a repeated provider ID. Only the selected open conversation gets the message once. |

**Application owner** · Use the generic supported operations and current vendor facts. Gate new staff controls by the deployed release's capabilities. On 12, describe the limitation and available manual escalation. Never bypass a refusal with direct SQL. Keep the hosted and carrier variants separately identified and test patch compatibility before claiming either supports 12.1.

## 4. Finish the application and documentation work

| Finding and owner | Change and verification |
| --- | --- |
| F9 · Hosting | Verify client identity through the actual ingress before changing proxy trust. Restrict trusted hops, evict idle limiter keys and test separate clients, spoofed headers and sustained traffic. Record any staging check still pending. |
| F10, F21 · Observability | Persist validated trace context across BFF relay and command retries. Use the configured environment. Capture a local trace across a restart, check redaction and document any missing vendor spans. Keep generic vendor diagnostics separate from business payloads. |
| F11 · Peer API | Separate authorisation from temporary tracking freshness. Return a retryable result for an authorised task during polling. Repeat with both peer bindings and verify denial after takeover. |
| F12 · Product | Retain staff-only dispute reopening. Explain the support route on delivered parcels and test that customers cannot reopen cases. Track self-service as a separate proposal. |
| F14 · Product | Document that both slots currently share a window. Label the £5 approval as a simulated approval exercise and remove any unsupported benefit claim. Verify customer and staff copy. Defer pricing or slot redesign. |
| F17, F18 · Web | Handle expired sessions once, render stable denied or missing states and normalise structured validation errors. Browser-test persistent 401, 403, 404 and list-shaped 422 responses without reload loops or render failures. |
| F19 · BFF | Measure vendor requests and update delay with concurrent tabs. Share polling within authorised scopes and reduce queue fan-out. Repeat under the same load, checking replay, isolation and no throttling at the documented demo load. |
| F20 · Hosting | Manage one CA file per process, clean up on shutdown and failure, and verify repeated connections keep TLS verification enabled without accumulating files. |

**Documentation and cleanup** · Reconcile the [spec](otterpost-spec.md) with actual tools, inline skills, fixed replies, note visibility, demo controls and effective environment settings. Verify that private notes cannot be published accidentally. Record the second-provider smoke test as pending unless evidence exists. Move production dependencies out of simulation, replace test-only policy coverage with checks of the production paths, then remove verified unused code in a separate change. Keep artwork, migrated approvals, compatibility columns and frozen schema intact. Leave deferred learning out of scope.

## 5. Release checks and evidence

**Integration owner** · Extend [CI](../.github/workflows/ci.yml) with separate release jobs. Keep the original freeze assertions active on 12 and add equivalent 12.1 checks against its own manifest. Compare one application revision across all four combinations.

| Release | Full subscription | Restricted subscription |
| --- | --- | --- |
| Frozen 12 | Existing integration suite plus application recovery tests | Omit only `followup.due`. Run F7, F22 and replay drills |
| 12.1 candidate | Same checks plus all vendor fixes and new staff controls | Same omission and recovery checks, plus vendor regressions |

1. Run standalone subscriber, populated upgrade, manual and integrated browser journeys, scripted campaign, signed offline SMS and process replacement tests. Reset synthetic data between browser journeys. Record expected 12 limitations explicitly. Never weaken a shared assertion to pass 12.1.
2. Repeat the [Phase 5 scenarios](phase5.md) with five trials per outcome and subscription per release. Store fresh reports by release, including failures, skips, reads, lateness, duplicate effects and unresolved work. Label scripted results separately from the original live-model campaign.
3. Publish `docs/vendor-12.1-release.json`, `docs/vendor-12.1-openapi.json` and a dated comparison with the original manifest. Include source and patch hashes, commit, image and DLL identity, schema, configuration, roles, actions, events, sample receipts, unchanged surfaces and test results. Update the contract register, migration notes and runbook with actual differences and reproduction commands.
4. Rehearse rollback on a populated copy. Stop writers, reconcile pending external effects, disable 12.1-only controls and verify data compatibility before reverting images. If downgrade is unsafe, retain the compatible release and roll forward. Never restore an old snapshot over newer receipts.

**Exit criteria** · Each finding has a linked passing check or an explicit product disposition. Every failed promise has a visible recovery path. No duplicate booking or text, stale assignment effect, or lost approval is accepted. The original frozen experiment remains reproducible. Record the vendor defects reported and the independently verified fixes separately from OtterPost's recovery work.

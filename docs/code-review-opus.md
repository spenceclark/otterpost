# OtterPost code review

**Reviewed:** commit `693914e` on `main`, 23 December 2026. **Scope:** the whole repository against [the spec](otterpost-spec.md), [Amendment 01](otterpost-amendment-01-before-4B.md) and the working documents in `docs/`. No code was changed.

## Summary

The core design holds up. Consent, assignment, evidence and deadline checks run again when an effect commits, credentials are separated per service, and the promise behaviour matches the spec in every automated check I ran.

The main weakness is **recovery after something has already gone wrong**. Several states have no way out through the product, for staff or for Otto. Two need attention first:

1. **A second failed redelivery is a dead end** (F1). Nobody can request depot help or book again.
2. **A rare race can stop a parcel's events reaching Otto for good** (F2). It takes a badly timed takeover followed by a text that staff schedule. I found no way to clear it except a database edit.

| Severity | Count | Findings |
| --- | ---: | --- |
| High | 1 | F1 |
| Medium | 9 | F2 to F10 |
| Low | 11 | F11 to F21 |

**Vendor changes need a decision.** `platform/` and its schema are pinned by [the freeze](vendor-release.json) and [its test](../evals/test_freeze.py). Findings marked *vendor* are post-freeze change requests and should be recorded as vendor exceptions under Amendment 01.

**How each finding was checked**

- **Reproduced:** seen on a disposable Compose stack with the scripted model. Any condition I forced is stated.
- **Fakes:** the real function was run with fake dependencies.
- **Read:** from the code only. Not observed.

## High

### F1 · A second failed redelivery has no way forward

*Vendor and web · Reproduced*

After a confirmed redelivery fails, Dispatch sees "Check entrance with depot", but every relevant action is refused.

- **Observed:** `assist` returned 409 before and after takeover, and `book` returned 409. The case stayed at one task and one booking.
- **Cause:** [`NeedsRedelivery`](../platform/Assistance.cs#L5-L7) requires no booking or a suppressed one. [The case query](../platform/Desk.cs#L117-L118) always joins the latest booking, so the first `confirmed` booking blocks the case permanently. Blocking while a booking is live is intended and [tested](../platform.tests/PolicyTests.cs). The gap is that a newer failed scan does not retire it: [the scan handler](../platform/Courier.cs#L104) suppresses only `pending` bookings.
- **Also affected:** Dispatch hides the buttons through [`canArrange`](../web/src/Dispatch.tsx#L74). Otto stays silent because [its scan rule](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/operations.py#L30-L40) ignores failures while a booking is confirmed.
- **Fix:** treat a booking as spent once a newer failed attempt is applied. Tie eligibility to the current failed scan, then add a test with two failed attempts.

## Medium

### F2 · An orphaned worker command blocks all later events for a parcel

*BFF · Reproduced under forced conditions*

If a takeover lands between the BFF saving Otto's command and the vendor receiving it, the saved command is never completed or removed. That does no harm until a later receipt waits for it.

1. The vendor returns [403 "Assignment ended"](../platform/Actions.cs#L78-L83). The BFF deletes the saved command [only on 409](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L303-L310).
2. The worker marks a 403 [as superseded](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py#L294-L299) and never retries it.
3. When staff later schedule a text and it is sent, the relay finds the unreceipted `schedule` command and [returns without delivering the receipt](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L89-L104).
4. Events are [strictly ordered per case](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L65), so everything behind that receipt waits too.

- **Observed:** after handback, the `sms.receipt` had six attempts and the customer's new message had none. Otto never replied. Dispatch showed "Review failed work" but had no action that cleared it. Deleting the orphaned row fixed it at once.
- **Forced conditions:** Otto was stopped and a script sent its command to the BFF, while I held a workspace lock for ten seconds to make the race reliable. Step 2 is from reading the worker code. A vendor timeout followed by a takeover before the retry should produce the same state, though I did not test that route.
- **Fix:** delete the unreceipted command on a definite 403 as well as 409. Limit how long the relay will wait for a pending command.

### F3 · The customer is told they cancelled when Otto failed

*Vendor and BFF · Reproduced*

With the model unavailable, the customer's timeline read "You cancelled the check. The delay text has been cancelled." They had asked for the text and had not cancelled it.

- **Cause:** on a worker failure the BFF [submits a vendor `cancel`](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L298-L299), and the vendor [hard-codes that sentence](../platform/Actions.cs#L117-L121) for every caller. Staff cancellations use the same text.
- **Test gap:** the model outage test checks Dispatch but not the customer's wording.
- **Fix:** choose the wording from the actor who cancelled.

### F4 · A booking that never reached the courier stays uncertain forever

*Vendor · Reproduced*

With the partner stopped, a booking became `uncertain` and the courier had no record of it. Once the partner returned, `reconcile` returned 200 but changed nothing. `assist` and `book` returned 409.

Refusing to rebook automatically is deliberate and [documented](contract.md#capability-register). The gap is that **a person cannot record the outcome either**. The [booking job](../platform/Jobs.cs#L137-L187) treats a definite "not found" the same as an unknown result.

- **Fix:** add a staff action that records "courier confirms no booking", with a reason. It should suppress the operation and reopen the options.

### F5 · Some worker failures are never surfaced, others retry forever

*Otto · Fakes, except where noted*

The spec asks for retries of known retryable failures, then surfacing after three attempts. [The outcome rules](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py#L294-L303) differ:

| Failure | Result | Sent to Dispatch |
| --- | --- | --- |
| Repeated 409 | `failed` after the limit | Nothing |
| Premium review graph fails three times | `failed`. That the error escapes [the premium branch](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py#L120-L136) is from reading | Nothing |
| 422, 429 or 500 from the BFF | Still `retry` with 50 failures recorded | Nothing |

A waiting customer message may still show as stalled in Dispatch. Operational events have no such signal from the worker. An ordinary planning failure is surfaced correctly.

- **Fix:** send the existing `failure` command whenever a batch ends as `failed`. Stop retrying permanent 4xx responses.

### F6 · Conflicting scans can block a parcel until its status changes

*Vendor · Reproduced*

Two different scans with the same timestamp set the conflict flag. It then refuses the customer's [delay-text request](../platform/Desk.cs#L57) ("No eligible check"). The same flag also gates [sending](../platform/Assistance.cs#L35) and [redelivery](../platform/Assistance.cs#L5-L11).

- A newer scan with the **same** status does not clear it, because [that path returns early](../platform/Courier.cs#L97). A newer scan with a **different** status does.
- From reading the action list, staff have no way to settle it before delivery. The dispute actions apply only afterwards.
- The spec says to route conflicting proof to a person. Here that person has no action to take.
- **Fix:** let staff resolve a conflict with a reason, or let newer unambiguous evidence clear it.

### F7 · Otto's private check can use up its attempts before the deadline

*Otto · Reproduced in part*

With `followup.due` withheld, the private check allows four reads. Reads made before the deadline also count, because [the query](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/timers.py#L43-L53) runs whenever the workspace clock is missing from the current list.

- **Natural run:** stepping the clock from 14:00 to 18:30, the counter reached 11 before the deadline. The text **was still sent**, because the first read after the deadline succeeded.
- **Forced run:** with four reads already recorded and a delayed courier poll, the first unsuccessful read ended the check as `unresolved` and no text was sent. The same delay with zero prior reads recovered and sent it.

So the promise loses its retry allowance rather than failing outright. The vendor's obligation stays visible as overdue in Dispatch. [Phase 5](phase5.md) already notes that extra reads occur.

- **Fix:** count an attempt only when the observed clock is at or past `due_at`.

### F8 · The BFF relay can stop without anyone noticing

*BFF · Read*

[`relay_loop`](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py#L137-L150) handles only database errors and timeouts. Any other exception ends the task, and events stop reaching Otto while the site looks healthy. [`/health/ready`](../backend/otterpost/api/bff.py#L122-L129) does not check it. The spec asks for loop heartbeat age.

- **Fix:** log and continue on unexpected errors, and include the relay's last heartbeat in readiness.

### F9 · Hosted users probably share one rate limit

*BFF · Read*

[The limiter](../backend/otterpost/api/bff.py#L83-L105) uses the connecting address. The [container command](../Dockerfile#L43) does not configure trusted proxy headers, so behind a hosting ingress every visitor is likely to appear as the proxy. All users would then share 20 sign-ins and 60 writes a minute. Entries are also never removed from the limiter's dictionary.

- **Fix:** configure the trusted proxy explicitly, confirm the address on staging, and evict idle keys.

### F10 · End-to-end tracing is not connected

*BFF, vendor and docs · Read*

The spec asks for OpenTelemetry across the platform and HTTP boundary. [The contract](contract.md#delivery-and-observability) says Otto keeps the incoming trace parent for its next command.

- Otto can [accept](../backend/otterpost/api/ingress.py#L108-L111) and send a trace parent, but the BFF never stores or forwards one. The link breaks in both directions.
- The vendor registers [a "Logistics" source](../platform/Program.cs#L36) that nothing writes to. There is also no exporter, though the contract says a collector is not required.
- **Fix:** carry the trace parent through the relay and command path, or correct the contract to match.

## Low

| ID | Finding | Owner | Checked |
| --- | --- | --- | --- |
| F11 | The refund desk can get "Task not found" for a valid task while a courier poll is due, because [`grant`](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/peer.py#L42-L53) looks only at currently eligible cases. I held the poll open to see it. A retryable error would be more accurate. | Otto | Reproduced |
| F12 | A customer cannot dispute a delivery from the portal. A message after delivery returns 409. [The contract](contract.md) gives reopening to staff, so this is a product gap rather than a bug. | Vendor, web | Reproduced |
| F13 | During an open dispute web chat works, but an SMS reply is refused as "SMS unavailable". The same customer's texts were accepted before delivery. [The check](../platform/SmsInbound.cs#L67) ignores open disputes. For real inbound texts, [the case list](../platform/SmsInbound.cs#L108-L110) also excludes delivered parcels. From reading, those would be dropped without a reply. | Vendor | Reproduced (simulated SMS) |
| F14 | The £5 premium slot shows the [same 09:00–12:00 window](../platform/Assistance.cs#L26) as the [standard booking](../platform/Jobs.cs#L183). The customer benefit is unclear. | Vendor | Read |
| F15 | The Otto worker has no `/health/live`. The spec and contract list it for each process. | Otto | Read |
| F16 | [`queue_item`](../backend/otterpost/api/portal.py#L120) does not consider whether automation is paused or the worker is down, so the queue gives no hint that Otto-owned cases are idle. | BFF | Read |
| F17 | [A 401, 403 or 404 reloads the page](../web/src/useParcel.ts#L39-L41). If a parcel stays unavailable, the page could reload repeatedly. | Web | Read |
| F18 | [`request`](../web/src/demo.ts#L120-L123) assumes `detail` is text. FastAPI returns a list for its own 422 errors, which React cannot render. The current forms are unlikely to trigger it. | Web | Read |
| F19 | Each open browser [polls the vendor every 0.35 seconds](../backend/otterpost/api/bff.py#L437), and the queue makes several calls per parcel. All of it shares [one vendor rate limit](../platform/Program.cs#L40-L52). Fine for a demo, not for many users. | BFF | Read |
| F20 | [`database`](../backend/otterpost/hosting.py) writes a new temporary certificate file on each call and never deletes it. | Python | Read |
| F21 | Trace metadata always reports [`environment: local`](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/traces.py#L41), including when hosted. | Otto | Read |

## Adherence to the spec

### Acceptance scenarios

These are the rows in spec section 9. "Met" means a relevant automated check passed in this review. I matched some checks to rows by name and did not audit every assertion.

| Scenario | Result |
| --- | --- |
| Browser closes and container is replaced | Met |
| Parcel arrives at 18:29, or a cancelled timer is queued | Met |
| Incoming SMS with two open cases | Met |
| Duplicate and stale webhooks, unchanged polls, daily review | Met. See F6 for simultaneous scans |
| Operator task spans a restart | Met |
| Premium approved, denied, replayed or stale | Met |
| Human takeover during inference | Mostly met. No stale action was committed, but see F2 |
| Worker dies around a commit | Mostly met. Uncertain bookings are quarantined but cannot be closed (F4) |
| A2A retry or a different peer | Met. See F11 |
| Long transcript, compaction and rollover | Met |
| Model unavailable, malformed call or rescheduling | Partly met. See F3 and F5 |
| Opt-out while queued, forged callback, trace sentinel | Met. Provider webhooks were signed with placeholder credentials and no real SMS was sent |
| Two schedulers, UK clock changes, missed review | Met. The 2027 clock-change dates are tested |

### Differences from the spec text

Some of these look like deliberate simplifications. Where that is so, the spec should say it.

| Spec | Implementation | Suggestion |
| --- | --- | --- |
| Tools include `get_tracking`, `get_delivery_options`, `cancel_follow_up`, `reply_to_peer` and `resolve_case` | [Eight tools](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/tools.py). Facts and options are folded into `get_case`. Otto cannot cancel or resolve | Update the spec |
| Skills loaded through Deep Agents | [Inline text in Python](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/skills.py), explained in [the skills note](https://github.com/spenceclark/otterpost/blob/95c876b/skills/README.md) | Update the spec |
| Conversational replies | The model picks one of two reply types and [the wording is fixed](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/harness.py#L96-L107) | A sound safety choice. State it plainly in the article |
| Confirmation before making a note customer-facing | I found no such step. Customer replies use a separate form | Confirm whether the separate form is enough |
| Demo drawer can simulate A2A, fail an adapter, pause workers and reset | The drawer covers the clock, webhook and partner state. The rest are scripts | Update the spec or add the controls |
| `PUBLIC_BASE_URL`, `CLOCK_MODE` and `APP_TIMEZONE` settings | Not read by any code | Remove or implement |
| A second provider smoke test | I found no test or record of one | Run it or drop the claim |

**Correctly absent.** Learning across cases, guide promotion and the Knowledge UI are [deferred](otterpost-memory-DO-NOT-START.md). I did not count them as gaps.

## Dead code

### Safe to remove now

| Item | Evidence |
| --- | --- |
| `Principal`, `Accepted` and `DeliveryReceipt` in [contracts.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/domain/contracts.py) | No uses |
| `DemoCommand` in [promise.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/domain/promise.py#L67) | No uses |
| `local_time` in [fixture.py](../backend/otterpost/simulation/fixture.py) | No uses. Its `LONDON` constant is used by [production code](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/reviews.py#L10), so move that out of `simulation` |
| `Timer`, `Batch.timer` and `Batch.review_date` in [batches.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/batches.py#L19-L36) | `timer` is always `None` and neither field is read |
| `APP_TIMEZONE` and `CLOCK_MODE` in [.env.example](../.env.example) | Not read anywhere |
| `OtterPost logo with cheerful cap-wearing otter-1.png` in `artwork/` | Not referenced. Check you don't want it for the article |

### Used only by tests

These give a false sense of coverage, because the tests exercise models the application does not use.

- `TextInput` and `NotificationKey`, used only in [test_access.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/test_access.py)
- `Investigation.may_send`, used only in [test_promise.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/test_promise.py). The real send rule is `Policy.Sendable` in the vendor
- `Entry` and `Snapshot`, used only in the LangChain tests

### Leftovers that need more care

- **Misleading settings.** `APP_ENV`, `SMS_PROVIDER`, `LIVE_SMS_ENABLED` and `DEMO_CONTROLS` in `.env.example` have no effect with the base [compose.yaml](../compose.yaml), which hard-codes them. Add a comment saying so.
- **BFF schema.** `application.relay.handled` is written but read only by one eval. `application.approvals` is still read, but only cutover data fills it. Keep it until no migrated approvals remain.
- **Vendor schema (frozen).** The runtime does not use `cases.assigned_at`, `timeline.origin_id`, its `one_batch_reply` index, `sms_outbox.operation_id` or `sms_outbox.origin_id`. `commitments.reason` is written but never read. Leave these for the next vendor release.

The web code has no unused locals, parameters, exports or CSS classes that I could find.

## Checks run

Integration checks used disposable Compose projects. Three browser specs failed at first because my demo-data reset had not run. They passed once it did.

| Check | Result |
| --- | --- |
| `ruff check`, `ruff format --check`, `pyright` | Passed, 0 errors |
| Python unit tests | 139 passed, 47 skipped (they need a live stack) |
| .NET build and tests | 52 passed, 1 skipped (`ConcurrentRelease`, needs a database) |
| TypeScript check, unused-code check, production build | Passed |
| Integration evals, full subscription | 45 passed, 7 skipped. The seven are the restricted and Twilio tests, run separately below |
| Integration evals, restricted subscription | 11 passed |
| Browser tests, manual stack | 1 passed |
| Browser tests, integrated stack | 8 passed across five spec files, each needing reset demo data |
| Signed Twilio webhook drill, placeholder credentials | 1 passed. Includes the `ConcurrentRelease` test skipped above, run from the existing local build of 23 December, 01:20 |
| Carrier and hosted vendor patches | Both apply cleanly to the current source |

All model calls were scripted and all SMS was simulated. Nothing was sent to a paid or outside service.

**Not run:** live model or LangSmith checks, real Twilio traffic, the hosted rehearsal, the carrier image tests, and the CI migration rehearsals. I did not open any private `.env.*.local` file.

**Not reviewed line by line:** most of `backend/tests` and `platform.tests`, about ten of the eval modules, the browser specs, the numbered migrations and rehearsal SQL, and the stylesheet. I ran the tests but did not judge how good most of them are.

## Suggested order

1. **F1, with F3, F4 and F6.** Group these into one vendor change request, each with a regression test. F1 is the most likely to be met in a demo.
2. **F2, F5, F8.** These are in the BFF and worker, need no vendor change, and cover silent failures.
3. **F7, F9.** Fix before relying on the restricted subscription or a shared hosted demo.
4. **F10 and the spec differences.** Mostly a choice between building and correcting the documents.
5. **Dead code.** Remove the first table in one small change.

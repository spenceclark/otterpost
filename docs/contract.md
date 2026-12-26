# Logistics contract

What Logistics, the fictional supplier's product, does for OtterPost, and what the application may rely on. The code that calls it is [vendor.py](../backend/otterpost/api/vendor.py), [cases.py](../backend/otterpost/api/cases.py) and [bff.py](../backend/otterpost/api/bff.py).

**Logistics 12 is frozen.** Its [manifest](vendor-release.json) pins the source, schema, image and [API](vendor-12-openapi.json), and [release tests](../evals/test_freeze.py) check them. Work around its limits in the application. [12.1](#logistics-121-maintenance-release) is a separate, optional build.

## Who owns what

| Logistics | Application | Otto's worker |
| --- | --- | --- |
| Accounts, parcels, tracking, case ownership, depot calls, approvals, bookings and courier receipts | Browser sessions, conversations, Otto's notes, promises and requests, a record of every turn, and [every text](sms.md) | Nothing between turns, apart from the model spend ledger |

Each has its own database login and schema, and none reads another's tables. The browser only talks to the application. The worker gets the case with each turn, and has no access to Logistics or the portal.

## Reading

| Route | Who can use it |
| --- | --- |
| `POST /api/v1/tokens`, `DELETE /api/v1/tokens/current`, `GET /api/v1/identity` | Any account. The application swaps the token for its own eight-hour cookie. |
| `GET /api/v1/cases` | Staff see every case. Otto's service account sees open cases assigned to it. |
| `GET /api/v1/cases/{reference}` | The parcel's customer, staff, or the service it is assigned to |
| `GET /api/v1/cases/{reference}/notes` | Staff, or the assigned service. Staff-only notes are left out for a service. |
| `GET /api/v1/changes?after=N` | Keeps open pages up to date |
| `GET /api/v1/services/{id}` | Staff. Shows whether Otto is paused. |

Another customer's parcel returns 404. The assigned service loses access once a parcel is delivered or a person takes over.

## Acting

Everything goes through `POST /api/v1/cases/{reference}/actions`, with a `request_id` and the `expected_version` that was read. A service also sends its `assignment`.

| Role | Actions |
| --- | --- |
| Customer | `customer.message`, `subscribe`, `cancel`, `sms_reply`, `sms_select`, `sms_stop` |
| Otto's service account | `assist`, `premium` and `book`. It is also granted `reply`, `schedule`, `send`, `cancel` and `note`, which the application doesn't use. |
| Staff | `reply`, `note`, `takeover`, `assign`, `suspend`, `resume`, `assist`, `claim`, `complete`, `late_finding`, `premium`, `approve`, `reject`, `book`, `reconcile`, `reopen_dispute`, `resolve_dispute` |

Staff can also use `schedule`, `send` and `cancel` when Otto is switched off. With him on, the application keeps the follow-ups and refuses these.

- **Retry with the same `request_id` and the same body.** The original receipt comes back, even if the case has moved on. Changed input under the same ID is a 409.
- A 409 also means the version or conditions are out of date. Read the case again.
- **`book` returns 202, which means queued.** Only a courier receipt confirms a booking. If the outcome is unknown, staff use `reconcile` to look up the original. Never book again to find out.
- Booking needs current verified evidence and an eligible slot. The £5 premium slot also needs a staff approval that hasn't expired.
- Taking over changes the assignment, so anything Otto still had in flight is refused.
- After delivery, customer messages are refused unless staff have reopened a dispute. The application holds the conversation itself until then.
- When Logistics doesn't answer, the application [carries on from what it last read](runbook.md#when-logistics-is-out-of-reach). A write that got no answer may still have gone through.

## Notifications

Logistics posts signed events to `/internal/notifications`. The signature is an HMAC over the timestamp, a dot and the exact bytes, and is valid for 300 seconds. **The application acts on one kind: a scan that proves delivery.** It accepts the rest and reads cases directly to find out what changed.

The courier's own signed scans arrive at `/hooks/courier`, which passes the original bytes to Logistics to verify. See [signed depot scans](runbook.md#signed-depot-scans).

### Hosted staging variant

The [staging patch](../deploy/vendor.patch) is applied to a separate build, outside the freeze. It adds verified database TLS, authenticated partner calls, a real UTC minute clock and a hosted-only startup policy. See the [staging runbook](hosting.md).

## Requests to the supplier

Record anything that truly needs a change in Logistics here, with what an ordinary client would see. None are open. The five earlier reports were fixed in 12.1, below.

## Logistics 12.1 maintenance release

**Status on 23 December 2026** · The [12.1 candidate](vendor-12.1-release.json) is a separate build after the [Logistics 12 freeze](vendor-release.json) and [Phase 5 campaign](phase5.md). See the [patch](../vendor/12.1/vendor.patch), [API snapshot](vendor-12.1-openapi.json) and [local results](recovery-results.md). The default build still uses Logistics 12.

Each report must reproduce with ordinary customers, operators or a generic service account and the worker absent. A fix must benefit those clients directly. Keep scheduling, authorisation, audit and outbound effects under vendor control. No Otto identities, planner fields, special grants, new wake-ups or changes to subscription exclusions.

| Report | Logistics 12 behaviour | 12.1 behaviour and contract impact |
| --- | --- | --- |
| F1 · Repeat redelivery | A prior confirmed booking blocks the next failed attempt. | Scope active booking eligibility to the current attempt. A genuinely new failure retires the prior attempt for eligibility while preserving the confirmation in history. Return consistent current booking state, assistance eligibility and slots. Keep pending, submitting and uncertain operations protected. |
| F3 · Cancellation wording | Every cancellation says the customer cancelled. | Derive shared text from the authenticated actor and whether a promise existed. Distinguish an unsuccessful request from cancellation of a scheduled check. Preserve consent and suppression rules. Never publish private failure details. |
| F4 · Missing courier booking | Reconciliation can confirm a booking but cannot close a definitively absent one. | Keep `reconcile` as lookup only. Add a staff-only action on the existing actions endpoint for verified non-acceptance, with original booking ID, reason and courier evidence reference. Audit the decision and retire that operation before offering new options. Never submit a replacement automatically. |
| F6 · Conflicting tracking | A later same-status scan can leave a conflict in place indefinitely. | Give staff a way to settle pre-delivery conflicts against identified evidence with a recorded reason. Clear automatically only if a strictly newer authoritative observation resolves the disagreement under a documented source policy. Apply normal delivery and cancellation rules. Keep post-delivery disputes separate. |
| F13 · Dispute SMS | A customer can use web chat during an open dispute but cannot reply by SMS. | Apply the same open, staff-owned dispute rule to simulated replies, signed inbound routing and parcel selection. Retain STOP, enrolment, ambiguity handling and duplicate protection. Closing the dispute closes chat. No new automation, consent, booking or delivery claim. |

### Dispatch recovery on 12.1

Read `recovery_actions` from the operator's parcel. Absence of the field means the current deployment lacks these controls. An empty list means there is no eligible action under current ownership. Take ownership and refresh first. POST to `/api/v1/cases/{reference}/actions` with the operator session, CSRF header, `request_id`, `expected_version`, `action`, `evidence_id` and a private reason in `body` (1–2000 characters).

- **confirm_absence** requires the uncertain `booking_id` as evidence and a nonblank `courier_reference` of at most 120 characters. Check the original operation first with `reconcile`. The partner's private `POST /bookings/{id}/close-absent` serialises against submission of that ID. An existing receipt prevents closure. A recorded closure prevents later acceptance. Only after a 204 does Logistics suppress the uncertain operation. Repeating the closure after an interrupted transaction is safe.
- **resolve_conflict** requires the current `conflict_id` and a `selected_status` from `scan_status` and `conflicting_status`. The operator must check which scan is correct. Both sources use the same ordering. Repeated status alone leaves the conflict open. A strictly newer changed status follows normal ingestion. The operator decision preserves the scan records, records a private reason and publishes a short status update. It cannot reinstate SMS consent or override completed delivery.

Both actions use the ordinary operation receipt and version bump. Repeating the same actor, case, key and full input returns the saved result. A changed fingerprint, stale version, wrong evidence, invalid state or existing courier receipt returns 409. Invalid reason or courier reference returns 422. Role checks can return 403. A courier transport failure returns 503. Retry an uncertain result with the original key and input. Never infer closure from a timeout. No new public path, service permission, event type or notification schema was added. F12 and F14 remain product decisions outside this release.

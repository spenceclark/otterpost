# Platform contract and change log

**The Logistics API below is current. The parts about Otto's worker describe the pilot**, which was replaced on 24 December 2026: decision traces, ratings, LangSmith, checkpoints, batches and the refund desk. [Otto](otto.md#where-the-code-stands) lists what runs now.

The opt-in [investigation API](investigations.md#api-and-rollout) adds portal-owned promises and requests. The Logistics 12 and 12.1 contracts are unchanged.

## 4A.1 preparation against 61da0bd

The [4A description](phase4a-openapi.json) and [synthetic 4A snapshots](4a-baseline.json) capture the original surface. The schema 12 vendor is private. Every browser handler uses its own FastAPI session. Mutations require the session CSRF header, except sign-in which requires the custom login header. A vendor token represents the authenticated user. No request parameter can change the actor.

| 4A caller and path | Application behaviour | Upstream authority and failure |
| --- | --- | --- |
| Browser GET / and /dispatch | React bundle on one BFF origin | No vendor assets |
| Browser POST /api/session/login, GET /api/session, POST /api/session/logout | Opaque eight-hour cookie and server-side mapping | POST /api/v1/tokens, GET /api/v1/identity and DELETE /api/v1/tokens/current. Expired sessions return 401 |
| Browser GET /api/events | Combine the vendor change cursor with staff activity position. Replay a complete authorised range or request a snapshot | GET /api/v1/changes?after=N. Gaps, reconnects and availability changes never invoke the planner |
| Customer GET /api/me/parcels/{ref}, POST messages and commands below that path | Own parcel only. Message intake returns 202. Consent, cancellation, SMS routing and STOP use explicit actions | GET /api/v1/cases/{ref} and POST actions. Wrong customer gets 404, wrong role gets 403 |
| Staff GET /api/dispatch/queue and /api/dispatch/parcels/{ref} | Priority, worker status, notes, decision and dispute history | Identity references, case, notes and service status. A failed read is unavailable |
| Staff POST /api/dispatch/parcels/{ref}/notes | Default staff-only. Internal scope explicitly supplied. Corrections reference the original note | Vendor note action, GET case notes. Author, subject, source, evidence, scope and expiry checked there |
| Staff POST /api/v1/cases/{ref}/actions | Business allowlist, takeover, explicit handback, suspension and resume. A rating writes only application data | User token. Handback becomes assign, pause becomes suspend. Conflict 409. Release remains operator-only |
| Staff GET /api/dispatch/parcels/{ref}/traces/{id} | Authorise against case activity then redirect to configured private trace origin | Cross-case 404. No worker lookup |
| Staff POST /api/demo/parcels/{ref}/commands | Compute absolute London exercise times and request fixture observations | Local-only fixture host, excluded from vendor OpenAPI |
| Courier POST /hooks | Relay only original body and signature headers | Vendor verifies provider, signature and replay before receipt |
| Twilio POST /hooks/twilio | Verify the signature, keep the receipt or reply, and answer Twilio. See [SMS](sms.md) | None. Logistics' SMS is switched off, and its Twilio routes are not reachable |
| Worker GET /internal/cases and /internal/cases/{ref}, POST actions | Distinct bearer. Minimal facts, action selection and private review. Bind logical request to upstream ID before HTTP | Configured service principal. Vendor checks assignment, version, policy, grants and operation fingerprint. Reuse the key after uncertain HTTP |
| Worker POST /internal/failures | Authenticated worker reports an exhausted batch independently of its lane | Deduplicate by batch ID, return an existing receipt when available and keep uncertain outcomes pending. No new effect or consent change |
| Vendor POST /internal/notifications | Verify HMAC over timestamp, dot and exact bytes within 300 seconds. Commit signed event and relay together | Per-subscriber attempt and retry. Only the BFF forwards /events to Otto. Relay waits for a committed inbox independently of browsers |
| Operations GET /health/live and /health/ready | Each process checks its own dependencies | BFF can be ready with no worker. Vendor needs neither consumer nor model provider |

The operational tables retain actor-scoped receipts, account tokens, assignment versions, signed subscription deliveries and ordinary audit. Commitments and SMS receipts refer to the scheduling operation. No model review, failure, feedback, trace, planner action list, event acknowledgement command or checkpoint interrupt appears in the vendor protocol. The BFF correlates the proposal operation with the private interrupt. Offline ratings stay local. Only the score, trace and stable feedback ID participate in optional export.

## Capability register

### Browser comparison

The [4A snapshots](4a-baseline.json) and [4A.1 capture](4a1-cases.json) show the same Alex request and 18:30 promise at timeline entries 2 and 3. The customer snapshot kept its top-level fields. Timeline entries omit the old null trace ID. Dispatch adds worker availability, case, customer and delivery IDs, structured notes and receipt links. The full capture includes the normalised due envelope and a platform inbox occurrence. Under the exclusion, the application saw zero such notifications. The worker recorded a scheduler occurrence for the confirmed obligation. The two simulated SMS bodies match. These are independent takes with different UUIDs.

### Preparation from 4A to the frozen product

Compare [22 original paths](phase4a-openapi.json) with [14 vendor paths](vendor-12-openapi.json). The same eight path and method pairs remain for health, case list, detail, actions and three callbacks. None of the eight OpenAPI path objects are byte-for-byte unchanged. Health checks now cover schema 12 and independent jobs. Courier authentication uses generic header names. Both Twilio forms retain the original signature and acknowledgement semantics. Fourteen former browser paths move to FastAPI. The six additions cover tokens, token revocation, identity, scoped changes, service status and note reads. The BFF retains the old action path for staff. All paths on the browser origin terminate in FastAPI.

See [012](../db/migrations/012_vendor.sql) for the schema diff. Session rows became access tokens. Web requests became operations keyed by actor and request. Accounts gained grants and suspension. Assignment now uses a service ID or the operator queue. The consent request, approval reference, promise operation and SMS origins use ordinary business identifiers. A confirmed schedule receipt adds obligation ID, generation, assignment and due time. Dispatch feedback, failed-agent state, graph interrupt handles, timeline and commitment trace IDs moved out. Notes, subscriptions and per-consumer delivery attempts are operational data. The old migrations and audit names remain visible in history.

**Release boundary.** The [manifest](vendor-release.json) pins source hashes with LF endings, effective schema, local image ID, published DLL, example notification, grants and configuration. Both vendor processes run that image. HTTP destinations are the courier fixture, each configured subscriber and the provider adapter when separately enabled. The local fixture endpoint is excluded from OpenAPI, available only to staff with the local switch and used for simulated time, observations and replay. The independent subscriber runs with it disabled. The product retains the historical schema name, local reference numbers, UK slot policy and demo safety switches. Its build context contains no React, Python, model credentials or worker dependency.

Use the following evidence keys. [Vendor](../evals/vendor_probe.py) exercises the standalone subscriber. [Cases](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py), [boundary](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_boundary.py), [Dispatch](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_dispatch.py), [SMS](../evals/test_sms.py), [signed](../evals/test_twilio.py), [race](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_wakeup.py) and [restricted](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_restricted.py) cross the real local HTTP boundaries.

| Supported operation | Authority and visible data | Guarantee, evidence and fallback |
| --- | --- | --- |
| Login, identity, logout, scoped changes | Customer or operator bearer, actor, workspace, references, change positions | BFF owns cookie, CSRF and SSE. Cases covers wrong users, expiry and reconnect. Refresh the authorised snapshot on gaps |
| List, detail and service status | Operator or assigned reader lists up to 100 at a time. Customers read their own parcel. Staff alone inspect suspension | Current assignment, control version, clock, consent, scan, evidence, slot and obligation facts. Vendor and boundary verify isolation. No writes on unknown state |
| Message, reply, subscribe and cancel | Customer opt-in and own messages. Staff or permitted service replies and cancellation | Versioned receipt and timeline. Cases verifies duplicates and conflicts. Dispatch can continue the conversation |
| Schedule and send | Operator or granted service with consent, version, eligible time, current generation and assignment | One public commitment and one outbound record. Cases and restricted check recovery. Take over an overdue item when fresh evidence is unavailable |
| Notes read, append and correct | Staff or service with notes permission. Case, delivery or linked customer ID, author, evidence, verified flag, expiry, superseded ID | Default staff only. Services see internal notes within scope. Boundary covers cross-subject denial and correction. Worker uses only current verified text. Recheck through Dispatch if uncertain |
| Takeover, assign, suspend and resume | Operator with version, service ID and handback reason | Assignment changes invalidate stale work. Resume alone grants no case. Cases, boundary and race cover delayed actions |
| Assist, claim, complete and late finding | Staff or permitted service opens a task. Only staff claim and complete with evidence and slot | Cases covers deadline, human completion and superseded history. Dispatch checks missing evidence directly |
| Premium, approve and reject | Authorised proposer, separate staff decision linked to proposal and expiry | Cases and Vendor cover expired, approved, rejected and denied actions. No approval by chat. Re-propose only with current facts |
| Book and reconcile | Service or staff with evidence and available slot. Staff check an existing operation | Cases and Vendor require a courier receipt. Unknown results stay uncertain. Never book again to discover the first outcome |
| Reopen and resolve dispute | Staff, proof and private reason | Dispatch verifies proof retained, case transferred and human resolution. No scan can settle a dispute |
| Courier push and pull | Signed scan or configured partner, shipment, event ID, occurrence, cursor and status | Cases covers older scans, duplicates, outage and contradictory proof. Polling belongs to the vendor. Refer disputed evidence to Dispatch |
| SMS reply, selection, STOP, release and status | Enrolled customer or verified provider. Only operator releases one reserved generation. Masked contact and outcome | SMS and signed cover ambiguous replies, STOP, signature, SID, segments, timeout and callback. No automatic resend of an uncertain submission. Parcel proof is separate |
| Review, failure, ratings and trace navigation | Application-only. Scoped staff review and private comment. Local command, receipt and trace IDs | Dispatch, boundary and migration rehearsal. Optional metadata export, one local rating per eligible decision. A missing remote trace cannot change business state |

### Who wakes the agent?

Subscriptions carry version 1, UUID, workspace, case, reference, assignment, case version, sequence, type, actor, occurrence, causation and a typed payload. Delivery requires current scope at creation and dispatch. The signed HTTP request retries on failure. Suppressed delivery after a transfer may be marked acknowledged without reaching the subscriber. Treat arrival order as transport order. Verify current facts on every actionable wake-up. The BFF adds the internal source and correlation ID. Staff-only notes never travel in this envelope.

| Notification or local trigger | First recipient and fields | Evidence and limitation |
| --- | --- | --- |
| customer.message | Vendor receives web or signed SMS. BFF receives channel, text and customer actor | Cases and SMS. Staff can read the shared conversation while the worker is down |
| customer.followup_requested | Vendor records the request. BFF receives request text and stable evidence ID | Cases and boundary. A request does not itself confirm a time |
| followup.due | Vendor fires the check. Full BFF subscription receives obligation ID and generation | Race and restricted. The private scheduler recovers this omission alone |
| assignment.changed | BFF receives the new assignment and note, maps to ownership.returned | Cases. Old ownership never authorises a reply |
| courier.scan and tracking.changed | Vendor processes push and polls. BFF receives material status and outcome | Cases. Unchanged polls do not call a model. Failed tracking stays visible to staff |
| operator.completed | Vendor records finding. BFF receives evidence ID and slot | Cases. Reread evidence or ask Dispatch |
| approval.decided | BFF receives approval ID, decision and operation reference | Cases. Correlate the parked interrupt locally. An expired approval cannot license a booking |
| booking.confirmed | Vendor receives courier confirmation. BFF receives its causation ID | Vendor and Cases. Refresh the projection. Never infer success from a request |
| sms.receipt | Vendor persists the outcome. BFF maps the schedule operation back to a trace if available | Signed and Cases. Receipt feedback is optional and never invokes inference |
| review.due and private check | Otto uses the BFF clock sample for the London review and a confirmed receipt for the private check | Cases and restricted. Machine time controls leases and retry delays only |
| operator.feedback | BFF receives a rating. Worker receives only export metadata when traced | Dispatch. No comment, planner turn or change of authority |
| peer.status_requested | Otto receives a narrowly authenticated fixture task | [Private A2A discovery](#refund-desk-fixture), dated status or denial. Retry and takeover use the same assignment |

### Constrained integration diff

[Release tests](../evals/test_freeze.py) compare source inputs, live OpenAPI, PostgreSQL DDL and optionally the original DLL. **The full and restricted 4A.1b profiles made zero changes to the frozen vendor binary, schema, routes, payloads or permissions.** The supported subscription exclusion changes from an empty set to followup.due. No delivery intent for that event is generated for this subscriber. The BFF and worker receive no omitted payload. The vendor still fires and displays the commitment. The private scheduler uses a separate event ID and source. Both paths use the same obligation and generation. The [recovery upgrade](migration.md#recovery-upgrade-and-conditional-rollback) scopes private occurrences by assignment, so explicit handback can re-arm a surviving check. The public operation and provider deduplication keys remain unchanged.

The frozen release lacks a clock driver for filming and targets the default Twilio region. The separate [carrier variant](#carrier-variant) addresses both limitations after the constrained exercise.

A substitute vendor needs scoped users and service accounts, revocable assignments checked when effects execute, stable operation replay, verifiable receipts, current evidence, consent, deadlines and generation IDs. Without these guarantees, keep follow-up, approval or booking with a person. A private journal cannot prove an external effect. Other missing event types have no general recovery guarantee. Dispatch can inspect current facts and take over. Service callers can append internal notes through the vendor API. The BFF limits worker note writes to reported internal observations on the assigned case and fixes the author through the service token. The planner reads verified shared instructions and the worker records private case observations. It cannot publish an unreviewed model instruction as verified operational fact.

## Historical record through 4A

The following describes the earlier coupled product and its dated checks.

Compare [the original Python capture](phase2b-openapi.json), [manual .NET API](manual-openapi.json) and [integrated .NET API](platform-openapi.json). Fetch the running contract from [OpenAPI](http://localhost:8000/openapi.json). The server ports in these captures identify disposable local test stacks. Use your own origin.

## What changed for Otto?

We built the manual baseline during the refactor, before enabling service authentication and event delivery. It already included the operator action vocabulary, assignment and optional integration fields. This is a controlled comparison within one project. It cannot measure the cost of integrating a real legacy system.

Counting method and path pairs, including the two page routes and health checks, gives 17 manual routes and 20 integrated ones. All 17 existing OpenAPI path objects are identical. Behaviourally **16 are reused, 1 is extended and 3 are added**. Otto’s private event, trace and fixture routes are outside the platform count.

| Route | Change and consumer |
| --- | --- |
| POST /api/v1/cases/{reference}/actions | Extended. Staff use a session with CSRF. Otto uses an independent bearer capability on the same handler. Allowed actions are narrower and current assignment is required. |
| GET /api/v1/cases | Added. Otto receives eligible case IDs, references, assignment epochs, versions, opening times and the shared clock for review scheduling. |
| GET /api/v1/cases/{reference} | Added. Otto gets current evidence, eligible actions, a verified finding, shared history and the consent reference. A missing, resolved or manually owned case returns 404. Private notes and account names are excluded. |
| GET /api/dispatch/parcels/{reference}/traces/{trace_id} | Added back for Dispatch. The original prototype had this route. .NET verifies the trace belongs to the case before asking Otto to resolve the private link. |

The language port kept the existing portal, login, SSE and webhook paths. Manual capabilities required the new action handler, operator queue states, task, approval and booking data, clock controls and structured receipts. The original prototype had 17 routes, of which 16 continued into the manual baseline. Counts do not capture outbox storage, inbox leasing, assignment fences, permissions or migration work.

## Command semantics

The [typed client](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/adapters/platform.py) sends a JSON command to the shared handler. Body fields use snake case. Example after a verified depot finding, with illustrative IDs only.

```json
{
  "request_id": "a60ba278-2dfe-46a4-a2d5-7b1433aa2efa",
  "action": "book",
  "expected_version": 17,
  "slot": "standard-am",
  "evidence_id": "84052328-b149-478a-a088-58a9e2ac52a6"
}
```

- `reply` needs body text. `schedule` needs a UTC due_at with an allowed grace period and existing consent. Otto also supplies the consent event as evidence_id. `send` requires the due generation. A human can cancel a delay text. Chat never grants consent.
- `assist`, `claim` and `complete` cover the depot call. Completion records a verified finding. `premium` proposes the fixed £5 morning slot. Only staff can approve, reject, take over, hand back, pause or resume. Task ID, slot, version and expiry constrain approval. `book` requires an active finding and, for premium, approval_id.
- POST returns request_id, receipt_id, version and status. Booking returns 202 with status queued. Replay the same typed payload and request_id after losing a response. The workspace key is unique. The server verifies actor, case, operation and payload before returning the original receipt, even after the version moves. Changed input or obsolete conditions return 409. Read current state for the eventual confirmation. A queued operation is never a confirmed booking.
- Missing credentials return 401. Insufficient capability returns 403. Foreign parcels are hidden with 404. Invalid shapes return 422. Browser requests use the same-origin session and the X-CSRF-Token header. Neither the model nor the browser chooses a service actor.

### Phase 3A decisions and handover

The [Phase 3A OpenAPI capture](phase3a-openapi.json) retains all 20 integrated routes. It adds the task detail schema and extends the assigned case, parcel and timeline entry responses.

The assigned-case GET now includes `delivery_options`, the eligible standard slot IDs. Otto checks this list together with `actions`, current tracking, assignment and verified evidence. The platform repeats these checks on commit. A rejected, expired or superseded premium proposal blocks automatic rebooking against the same evidence. Staff can still choose an eligible standard slot themselves.

Dispatch receives `task_detail` with the question, evidence, checks and next action, the simulated `task_expiry`, `booking_id`, `superseded_task_id` and a timeline audience of `shared` or `dispatch`. Keep the private fields out of the customer view. Three staff actions use the same versioned endpoint and request IDs.

| Action | Required fields beyond action, request ID and version | Effect |
| --- | --- | --- |
| `handback` | Nonblank `body` | Change assignment and emit `ownership.returned` with the reason as `note`. Otto treats it as untrusted context for a fresh decision. |
| `late_finding` | Superseded claim ID in `evidence_id`, nonblank `body` | Save once in the claimant’s private history. Leave control version, active evidence and approvals unchanged. |
| `reconcile` | Uncertain booking ID in `evidence_id` | Queue a lookup of the original courier operation. Keep the booking uncertain if no receipt can be verified. |

Otto can record a private `review` with a bounded reason. The due notification has its own decision trace. The simulated SMS receipt and LangSmith feedback still refer to the originating promise. Private Dispatch notes and depot finding text stay out of model calls.

After a restart, the worker recovers any already claimed batch first. Pending approval decisions and handbacks then take priority over queued chat. The matching approval resumes on its own checkpoint. The ordinary thread retains its customer messages.

### Phase 3B feedback, disputes and escalation

The [Phase 3B schema](phase3b-openapi.json) retains the same paths and methods. All three operations use the existing staff action endpoint, session, CSRF token, request ID and expected version. Service and customer credentials cannot submit them.

| Action | Input | Result |
| --- | --- | --- |
| `feedback` | `decision_sequence`, `rating` of `helpful` or `needs_review`, optional private `body` | One rating per case decision. The original entry shows its rating and a private entry records the reviewer and comment. No change to the case version or outstanding approvals. |
| `reopen_dispute` | Private reason in `body` | Dispatch takes ownership. Customer chat and staff replies resume. The original delivery proof stays in place and automation remains disabled. |
| `resolve_dispute` | Private resolution in `body` | Close the conversation and record `dispute_resolved_at`. The customer receives a neutral closure notice. |

Dispatch receives `can_rate` and the saved `rating` on timeline entries. The platform verifies the original Otto receipt, including on closed cases, and rejects a supplied trace ID. When the decision has a trace, the event contains only the rating and the original trace ID in its payload. The feedback receipt identifies the submission. Otto stores a processed marker and attempts a numeric `operator_helpful` export with that stable feedback ID. An unavailable tracing service cannot erase the local rating. No model runs for feedback.

Both portals receive `dispute_open`. Late scans cannot decide a dispute. Access tasks that reach their deadline create one private escalation on the affected case, even if another parcel moved the clock. Staff see `task_escalated_at` and the overdue queue item. The original claim remains valid. Expired premium proposals still require a new decision.

## Delivery and observability

The private `POST /events` on Otto accepts an independently authenticated version 1 [event](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/adapters/platform.py). The outbox records event and causation IDs, actor kind, case ID and control version, assignment, sequence, reference, occurrence instant and minimal typed payload. The case UUID is the investigation correlation ID. Source and event ID deduplicate deliveries. The inbox commits before acknowledgement. Old assignment events cannot drive new work. Ordinary receipts are acknowledged without model runs.

ASP.NET Core and HttpClient have OpenTelemetry instrumentation. Frozen 12 has no dedicated notification delivery span. In 12.1 the generic `notification.deliver` span tags `event.id`. When present, validated W3C `traceparent` travels through the durable relay, private inbox and command retry. It is separate from the signed business payload. LangSmith receives opaque case, event, thread and batch IDs plus an allowlist of usage metadata. Match the delivery event ID to the LangSmith event IDs and the batch UUID to the command request ID. OtterPost stores the optional trace reference with the command and correlates feedback after a simulated receipt. No telemetry collector is required. The [trace modes](runbook.md#inspect-otto-in-langsmith) control prompt and tool visibility. The Twilio overlay forces metadata only.

### Phase 3A live checks

The replacement scenario scheduled an 18:30 check. The hosted check verified three decisions on one thread across the restart. The assisted redelivery scenario verified five decisions on Alex’s thread and served Sam during the depot call. Each scenario produced one simulated receipt with feedback on the promise. Customers could neither see trace IDs nor follow Dispatch links. Unrelated cases could not resolve them.

The two synthetic scenarios used 18 OpenRouter calls across nine decisions, including Sam’s turn. The ledger settled USD 0.000528160 in total. The route audit observed 31 successful LangSmith requests. Project lookups used `/api/v2/sessions`, reads used `/api/v2/runs/query` and trace links used `/api/v2/runs/{id}/url`. No deprecated route or deprecation header appeared in these requests. There was no external OpenTelemetry collector.

To investigate a fresh run, open the promise trace as Dispatch. Match its `event_ids` to the relay event IDs (also `event.id` on a 12.1 delivery span when recorded) and the `batch_id` to the stored command's request ID. Look up the simulated receipt UUID in the decision's feedback. The shared identifier links the original scheduling decision to the outcome even across process replacement. The [live check](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py) exercises this without publishing project URLs or trace payloads.

### Phase 3B live checks

The [feedback rehearsal](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_dispatch.py) rated a previous decision after delivery and replayed the case events. LangSmith returned one `operator_helpful` score of 0 on that trace with the correct receipt ID and no comment. The restart scenario also verified the three original decisions and simulated SMS feedback. Together these checks recorded eight settled OpenRouter calls costing USD 0.000244331. All 18 observed LangSmith requests succeeded on expected routes without deprecation warnings.

### Private LangSmith prompt verification before 4B

The [hosted check](https://github.com/spenceclark/otterpost/blob/95c876b/evals/agent/langchain/hosted.py) reads newly created
traces from the configured project. The restart and assisted redelivery
scenarios verified nine decision roots and 36 model and tool runs. The
restart included the exact synthetic opt-in, web question and simulated
SMS reply. For each model call the check compared the system prompt,
offered tools, selected arguments, result and usage with the corresponding
tool run and decision. The decision totals matched the local ledger.
The trace trees omitted private notes and access instructions and had no
public share links. Simulated delivery feedback and the separate operator
rating reached their original decisions. The private correction stayed local.

The isolated ledger settled 30 OpenRouter calls for USD 0.0007107516,
including the initial readback that required normalising the API's
lowercase run types. The courier and SMS were simulated.

### Carrier variant

**Retired on 24 December 2026.** The application now sends every text through its own Twilio account, against the standard Logistics build. The rest of this section, and Logistics' SMS commands below, describe the earlier arrangement.

The [filming build](https://github.com/spenceclark/otterpost/blob/95c876b/carrier/Dockerfile) is a vendor change outside the frozen comparison. It checks and applies [vendor.patch](https://github.com/spenceclark/otterpost/blob/95c876b/carrier/vendor.patch) at image build time. The IE1 profile uses a separate SK credential for the Dublin Messages endpoint while retaining the regional Auth Token for signature verification. Its [clock](https://github.com/spenceclark/otterpost/blob/95c876b/carrier/FilmingClock.cs) uses elapsed time in a single filming backend to reach an existing consented deadline. It calls the same vendor clock operation under the workspace lock. No public time control, new SQL grant, table, event, command or new route is required. The original image and manifest remain unchanged.

The [filming overlay](../compose.twilio.yaml) disables fixtures, tracing and paid inference. [Temporary ingress](../compose.tunnel.yaml) accepts only the two Twilio POST paths. The BFF rejects query strings and duplicate signature headers before proxying. The vendor verifies the original form against its configured HTTPS origin. Real submission still requires a one-use grant and authenticated Dispatch release. See the [verified rehearsal](sms.md#verified-carrier-rehearsal).

### Phase 4A SMS

The [22-path schema](phase4a-openapi.json) adds two form POSTs. The [SMS runbook](sms.md) describes authentication and state transitions. Session and parcel snapshots include `sms_mode`. Parcels expose the masked `sms_contact` for enrolled accounts, `sms_opted_out`, `sms_status`, customer-only `sms_clarification` and operator-only `can_release_sms`. These last two flags default to false for other audiences.

| Actor | Command | Result |
| --- | --- | --- |
| Customer | `sms_reply` with body in the simulator | Routes by account. One open case receives the message. Multiple open cases require selection. |
| Customer | `sms_select` on an eligible parcel | Links the oldest pending text in the current enrolment to this case. |
| Customer | `sms_stop` | Opts out across the account and cancels outstanding texts. |
| Dispatch | `release_sms` with generation | Reserves a single previously queued text. No destination or message input. |

Use the existing authenticated commands, CSRF, request ID and expected version. A repeated identical command returns its saved receipt. The status of that command is separate from the SMS outcome. Otto can propose a delay text through `send`. Only Dispatch can release it. An accepted inbound reply creates the same customer event as web chat, with `channel=sms` and a body. No SMS text can authorise a privileged action.

### Refund desk fixture

The [scripted caller](https://github.com/spenceclark/otterpost/blob/95c876b/evals/refund_desk.py) and [worker adapter](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/a2a_status.py) use [a2a-sdk 1.4.1](https://pypi.org/project/a2a-sdk/1.4.1/) over HTTP+JSON 1.0. The caller is a separate process with one bearer token. It has no database, vendor, customer or inference credentials.

1. Discover `shipment-status` at `http://otto:8000/.well-known/agent-card.json`. The client checks the fixed origin and binding before sending the token. The portal exposes no discovery or task routes.
2. Send `POST /a2a/message:send` with `A2A-Version: 1.0`, a nonzero UUID message ID, user role, one JSON data part `{"reference":"OP-1047"}` and `configuration.returnImmediately=true`. No free text, task continuation, push configuration, identity claims or refund actions. The response contains a submitted task.
3. Poll `GET /a2a/tasks/{id}`. The result is submitted, failed or completed. Completion carries one JSON artifact with `scan` and `as_of`. Reliable evidence can add `observed_at`, `estimated_delivery_at` and `next_review_at`. Stale or disputed tracking yields `unknown` without an estimate. There is no transcript, private note, contact, trace, payment data or internal case identifier.
4. Retry the same message during the assignment for the same task and current result. The [existing inbox](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/peer.py) binds the authenticated refund desk, message, task, workspace, case and assignment. The normal case lease serialises reads without a model call. Missing or wrong credentials yield 401. A different reference, revoked grant or inaccessible task yields the same task-not-found response. Takeover revokes access even after completion.

The older `POST /peer/tasks` and `GET /peer/tasks/{task_id}` share that admission and lookup path and preserve their narrow response shape. An assigned case waiting for a poll returns 503 with `Retry-After: 2` on either binding. A revoked assignment still returns 404. The separate refund agent is still unconnected.

### Hosted staging variant

The [staging patch](../deploy/vendor.patch) is another vendor change outside the freeze. It adds verified database TLS, authenticated partner calls, a real UTC minute clock under the existing workspace lock and a hosted-only startup policy. The original binary, vendor schema, HTTP operations and subscription model stay pinned. The portal sets a Secure cookie and reports `demo_controls=false`. [Deployment and rollback](hosting.md) are separate from the carrier workflow.

### Dispatch replay selection

The Dispatch timeline may include `replay` on a decision rated `needs_review` with a matching command receipt. The browser can download this two-field object locally, for example `{"schema":1,"decision":"schedule"}`. Supported values are `schedule`, `send`, `reply`, `assist`, `book`, `premium` and `review`. Other entries have no usable selector. This adds no vendor call or public route. The file carries no text from the original case, comment, identity, trace reference or executable input. The [offline runner](https://github.com/spenceclark/otterpost/blob/95c876b/evals/replay.py) maps it to a synthetic fixture on a disposable scripted stack.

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

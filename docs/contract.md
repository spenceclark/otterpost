# Platform contract and change log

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

The [typed client](../backend/otterpost/adapters/platform.py) sends a JSON command to the shared handler. Body fields use snake case. Example after a verified depot finding, with illustrative IDs only.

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

The private `POST /events` on Otto accepts an independently authenticated version 1 [event](../backend/otterpost/adapters/platform.py). The outbox records event and causation IDs, actor kind, case ID and control version, assignment, sequence, reference, occurrence instant and minimal typed payload. The case UUID is the investigation correlation ID. Source and event ID deduplicate deliveries. The inbox commits before acknowledgement. Old assignment events cannot drive new work. Ordinary receipts are acknowledged without model runs.

ASP.NET Core and HttpClient have OpenTelemetry instrumentation. The delivery span carries case and event IDs. Otto retains a valid W3C trace parent for the subsequent command. LangSmith receives opaque case, event, thread and batch IDs plus an allowlist of usage metadata. Match the delivery event ID to the LangSmith event IDs and the batch UUID to the command request ID. The platform stores the optional trace reference with the promise and sends feedback after a simulated receipt. No telemetry collector is required. Hosted exports need a separate redaction review.

### Phase 3A live checks

The replacement scenario scheduled an 18:30 check. The hosted check verified three decisions on one thread across the restart. The assisted redelivery scenario verified five decisions on Alex’s thread and served Sam during the depot call. Each scenario produced one simulated receipt with feedback on the promise. Customers could neither see trace IDs nor follow Dispatch links. Unrelated cases could not resolve them.

The two synthetic scenarios used 18 OpenRouter calls across nine decisions, including Sam’s turn. The ledger settled USD 0.000528160 in total. The route audit observed 31 successful LangSmith requests. Project lookups used `/api/v2/sessions`, reads used `/api/v2/runs/query` and trace links used `/api/v2/runs/{id}/url`. No deprecated route or deprecation header appeared in these requests. There was no external OpenTelemetry collector.

To investigate a fresh run, open the promise trace as Dispatch. Match its `event_ids` to the platform delivery span's `event.id` and the `batch_id` to the stored command's request ID. Look up the simulated receipt UUID in the decision's feedback. The shared identifier links the original scheduling decision to the outcome even across process replacement. The [live check](../evals/test_recording.py) exercises this without publishing project URLs or trace payloads.

### Phase 3B live checks

The [feedback rehearsal](../evals/test_dispatch.py) rated a previous decision after delivery and replayed the case events. LangSmith returned one `operator_helpful` score of 0 on that trace with the correct receipt ID and no comment. The restart scenario also verified the three original decisions and simulated SMS feedback. Together these checks recorded eight settled OpenRouter calls costing USD 0.000244331. All 18 observed LangSmith requests succeeded on expected routes without deprecation warnings.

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

The [scripted peer](../evals/refund_desk.py) uses a separate token and has no database or platform credentials. It sends `POST /peer/tasks` to Otto with a UUID message_id and the one permitted reference OP-1047. The 202 response carries a task_id. Retry the same message to obtain the same task during the assignment. Poll `GET /peer/tasks/{task_id}` for a status and at most one scan state. Otto checks current eligibility on submission and retrieval and uses its regular case lease to answer without a model call. Staff takeover revokes access to the result. The fixture exercises the seventh trigger. Agent Card discovery and A2A SDK interoperability remain future work.

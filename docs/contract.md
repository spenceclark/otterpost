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

## Delivery and observability

The private `POST /events` on Otto accepts an independently authenticated version 1 [event](../backend/otterpost/adapters/platform.py). The outbox records event and causation IDs, actor kind, case ID and control version, assignment, sequence, reference, occurrence instant and minimal typed payload. The case UUID is the investigation correlation ID. Source and event ID deduplicate deliveries. The inbox commits before acknowledgement. Old assignment events cannot drive new work. Ordinary receipts are acknowledged without model runs.

ASP.NET Core and HttpClient have OpenTelemetry instrumentation. The delivery span carries case and event IDs. Otto retains a valid W3C trace parent for the subsequent command. LangSmith receives opaque case, event, thread and batch IDs plus an allowlist of usage metadata. Match the delivery event ID to the LangSmith event IDs and the batch UUID to the command request ID. The platform stores the optional trace reference with the promise and sends feedback after a simulated receipt. No telemetry collector is required. Hosted exports need a separate redaction review.

### One live investigation

The synthetic OpenRouter run chose 18:30. Dispatch associated the promise and eventual simulated receipt with the same private LangSmith trace (prefix `3d87e669`). After the Python container was replaced, a second decision produced another checkpoint on the same thread. The hosted check verified two metadata-only traces, feedback for a single simulated receipt and USD 0.00005902 billed. The customer could neither see the trace IDs nor open the link. An unrelated case could not resolve it either. No external OpenTelemetry collector was configured.

To investigate a fresh run, open the promise trace as Dispatch. Match its `event_ids` to the platform delivery span's `event.id` and the `batch_id` to the stored command's request ID. Look up the simulated receipt UUID in the decision's feedback. The shared identifier links the original scheduling decision to the outcome even across process replacement. The [live check](../evals/test_recording.py) exercises this without publishing project URLs or trace payloads.

### Refund desk fixture

The [scripted peer](../evals/refund_desk.py) uses a separate token and has no database or platform credentials. It sends `POST /peer/tasks` to Otto with a UUID message_id and the one permitted reference OP-1047. The 202 response carries a task_id. Retry the same message to obtain the same task during the assignment. Poll `GET /peer/tasks/{task_id}` for a status and at most one scan state. Otto checks current eligibility on submission and retrieval and uses its regular case lease to answer without a model call. Staff takeover revokes access to the result. The fixture exercises the seventh trigger. Agent Card discovery and A2A SDK interoperability remain future work.

# OtterPost · Move the delivery platform to .NET

**Coding agent handover · 22 December 2026**  
Companion to `otterpost-spec.md`. Apply this change to the working repository. Complete both parts in order, then run the checks and report the results.

## The assignment

**A. Revise the specification, demo story and article plan.** Make OtterPost a conventional parcel business that staff can operate independently. Otto joins it as an API client that can follow up cases over time.

**B. Refactor the implementation.** Put the operational backend in ASP.NET Core. Keep Otto in Python with LangChain, Deep Agents and LangSmith. Get the existing application running across this boundary. Continue from the documentation changes into code without pausing for approval of the plan.

This brief supersedes conflicting single-service assumptions in the original spec. Preserve its remaining requirements and the user's subsequent edits. The current implementation may be partial. Inspect it before deciding what to move. The scope is to migrate working features, establish a usable manual workflow and prove one end-to-end Otto integration. Carry forward unbuilt features as explicit backlog items unless this brief calls for them in the first slice.

**Acceptance test in one sentence.** Stop the Python container, let a dispatcher continue a live case in the same UI, then restart Otto and show that he respects what the dispatcher did while he was away.

## Start with the repository

1. Read local instructions, the most recent spec, README and any existing design decisions. Locate the real entry points, uncommitted work, migrations, Compose services, credentials by variable name only, fixtures and tests. Treat paths in this brief as suggestions.
2. Run available baseline checks. Capture existing routes, response shapes, SSE event names, screenshots or browser tests for the two portals, and an example timeline for OP-1047. Distinguish pre-existing failures from failures introduced by this work.
3. Make a short inventory covering each feature, its current code, existing tests, target owner, migration action and status. Use **keep**, **port**, **wrap**, **retire after parity** or **planned**. Add characterisation tests for important working behaviour that lacks coverage.
4. Preserve user changes, current visual design, Otto artwork, seed identities and useful test cases. Avoid a blanket rewrite or a second unfinished application alongside the first. If only scaffolding exists, start on the target architecture directly.

## A · Revise the spec and story first

Update the canonical spec in the repository, with a short revision note and a link to the migration inventory. If the supplied spec exists only as an attachment, create the revised version in the repository's usual documentation location. Keep this handover separate from the resulting product spec.

### The story to tell

> Alex wants to know where a parcel has got to. A dispatcher can check the tracking, promise to call back and ask the depot for help. What would it take for Otto to pick up that same job, work through the same systems and hand it back when he needs a person?

OtterPost is a fictional company. Explain that the project models integration with an established system. If the platform was built alongside Otto or refactored from an earlier Python prototype, say so. Do not imply a real legacy customer, a production deployment or an untouched pre-existing API.

**Record three short scenes.** Keep the original seven-trigger story as the longer walkthrough. Use a resettable synthetic fixture for each take so the viewer can compare like with like.

| Scene | Demonstrate on screen | Evidence to keep |
| --- | --- | --- |
| 1 · The desk before Otto | Start with Python stopped and no model credentials. Alex reports a delay. An operator checks the ETA, sends a manual reply, records a conditional 18:30 follow-up and sees it become due. | Customer and Dispatch views of one case, an operator audit entry and a due item |
| 2 · Otto joins the team | Reset OP-1047. Enable Otto. Alex closes the browser after Otto makes the same promise. Replace the Python container. The wake-up leads to a text, Alex replies, a failed delivery prompts a depot call and the operator returns verified findings. Otto books a standard slot and reports it only after confirmation. | The same screens and commands, a different actor, one booking receipt and a trace crossing the two runtimes |
| 3 · Pull the plug | Stop Otto after the promise. At 18:29 record delivery, or have a dispatcher take over and arrange redelivery. Advance past 18:30, restart Otto and replay the outstanding event twice. | Work continues during downtime. No stale delay text, second booking or silent reclaim of ownership |

Live SMS is optional for filming. Use the simulated inbox in tests. For the manual case, show a normal staff reply or queue acknowledgement. Never present a human or hard-coded reply as an active AI assistant.

### Required edits to the original spec

| Original sections | Change |
| --- | --- |
| 1–2 · Product and walkthrough | Add the independent manual journey, Otto-assisted journey and outage scene. Preserve Alex, OP-1047, two-way SMS and the 18:29 cancellation test |
| 3–4 · Stack and runtime | Replace the single FastAPI host, shared database access and single image with two deployable services. Draw the API, event delivery, trust boundaries and separate stores |
| 5–6 · Tools and recovery | Replace direct operational repositories inside Python with a typed client. Split the old single transaction into locally durable steps and describe lost-response recovery |
| 7–8 · People, channels and memory | Keep one Dispatch queue. Clarify who owns findings, consent, commitments, private notes, approval decisions, learning and thread state |
| 9–10 · Tests and delivery | Add API contract tests, separate runtime checks, two image builds, independent migrations, manual-only startup and failure drills |
| 11–12 · Articles and references | Preserve the two original design references and their coverage. Add integration evidence, constraints and measured API changes to the article plan |

Preserve the links to [Building Persistent Agents](https://www.langchain.com/blog/building-persistent-agents) and [Building always-on agents](https://claude.com/resources/articles/building-always-on-agents).

Search prose, diagrams, configuration, seed scripts, CI and README for obsolete claims such as “one image”, “FastAPI serves the UI”, “policy in Python”, a single shared `DATABASE_URL` or a single transaction covering both runtimes. Update the actual instructions as well as the diagrams.

## B · Refactor the backend

### The target boundary

```mermaid
flowchart TD
    C["Customer portal"] --> P["OtterPost · ASP.NET Core"]
    D["Dispatch"] --> P
    P --> B[("Operations")]
    P --> X["Courier and SMS adapters"]
    X --> P
    P -->|"Durable events over HTTP"| I["Otto inbox"]
    I --> O["Otto · Python"]
    O -->|"Scoped HTTP commands and queries"| P
    O --> A[("Agent state")]
    O --> L["LangSmith"]
```

The portals must still work when Otto is unavailable. No customer or operator request waits synchronously for an LLM. A single React application and one public origin are sufficient.

| OtterPost platform | Otto service |
| --- | --- |
| ASP.NET Core on .NET 10 LTS, EF Core 10 and compatible Npgsql provider. Use existing repo conventions for project structure | Python 3.14, uv, FastAPI for integration ingress where useful, Pydantic v2 and the existing agent packages |
| Authentication, authorisation, customers, orders, shipments, evidence, cases, messages, contact preferences and consent | One Deep Agents definition, isolated case threads, LangGraph checkpoints, skills, context, working memory and LangSmith |
| Dispatch queue, ownership, assistance, recorded decisions, business commitments, case audit and customer-safe timeline/SSE | Agent inbox, leases, batches, run attempts, tool adapters, private planning timers, daily review, learning and evaluations |
| Courier webhook and polling integration, booking, SMS intake, send and receipt handling. Enforce policy at execution | Chooses when to follow up, what information to seek, when to refer, when to send an update and when to stay quiet |
| Operational outbox and delivery of versioned events to authorised subscribers | Typed API client and A2A adapter. Peer requests grant no extra access to operational data |

**One owner per effect.** For this implementation, put SMS and courier delivery in the platform so an operator can perform the same action when Otto is down. Preserve existing simulated and live adapter behaviour. If the current working transport is Python, retain it behind a temporary adapter during migration, port parity tests and cut it over once. The final manual path runs without Python. Keep the model away from phone numbers and vendor credentials.

**One owner per deadline.** Otto's `schedule_follow_up` tool chooses the timing, condition and purpose, then creates a business follow-up through the platform API. The same capability is available to Dispatch. Store the customer promise and due time in .NET, show it to staff, and emit one due event per active generation. At the deadline it remains visible to staff even if Otto is down. Python owns its private review schedules and internal wake-ups. Do not also fire a second Python timer for the same public promise. A promise becomes customer-visible only after the service has durably accepted it.

**Preserve the Python choices.** Use `langchain-openrouter` / `ChatOpenRouter`, `MODEL_PROVIDER=openrouter` and `MODEL_ID=deepseek/deepseek-v4.1-flash-1214`. Inherit `OPENROUTER_API_KEY` from the user's environment only in the Otto service. Keep inference configurable, scripted CI, Pylance, Pyright, Ruff and pytest. Retain LangSmith tracing and evaluation. No .NET agent rewrite, internal agent swarm, execution sandbox, MCP gateway or new message broker is needed for this change.

### Contract before cutover

Capture the manual platform's OpenAPI contract before wiring Otto into each feature. If a documented contract is already in use, start there. Keep a short log of additions and changes that Otto genuinely requires, with the use case and affected consumers. Give the human and service endpoints shared application handlers. Preserve existing browser URLs and payloads where practical. The following examples describe capabilities, not mandatory route renames.

| Capability | Suggested contract | Behaviour |
| --- | --- | --- |
| Read a case | `GET /api/v1/cases/{id}` | Scoped snapshot with current version, ownership, evidence time, visible messages, commitments, unresolved tasks and available actions |
| Check progress | `GET /api/v1/cases/{id}/tracking` and `…/delivery-options` | Return compact evidence and valid slot references. Supply freshness and provenance |
| Create or retire a promise | `POST …/follow-ups` and `POST …/follow-ups/{id}/cancel` | Persist condition, purpose, due time and generation. Return a receipt and new case version |
| Assist or supervise | `POST …/tasks`, `…/complete`, `…/decide`, `…/takeover` and `…/handback` | Check capability on each action. Only an authorised person can approve, claim ownership or return control |
| Send, book or resolve | `POST …/messages`, `…/redeliveries` and `…/resolve` | Check consent, slot, approval scope or delivery evidence. Distinguish queued, confirmed, failed and uncertain |
| Reconcile | `GET /api/v1/operations/{id}` or replay the same command key | Return the original operation and current result without performing the effect again |

Use an authenticated, narrowly scoped service identity for Otto, distinct from customer, operator and peer identities. Derive the actor on the server. Never accept an actor, role or recipient from model arguments. Limit service reads to assigned cases and authorised fields. Supply a scoped list of eligible case references for daily review. Keep private notes out of agent responses. A service identity cannot approve its own request or act as an operator.

**Worked failure case.** Otto submits a standard redelivery for OP-1047. The worker assigns a stable logical command key before the request, saves it across attempts and sends it with the expected case version. The slot and key below are illustrative.

```http
POST /api/v1/cases/OP-1047/redeliveries HTTP/1.1
If-Match: "17"
Idempotency-Key: OP-1047-redelivery-03
Content-Type: application/json

{"slotId":"tue-am","evidenceId":"depot-confirmation-9"}
```

1. Authenticate and authorise the caller. Check for an existing key scoped to the caller and operation. Compare a canonical payload fingerprint. A matching retry returns the same receipt even if the first call advanced the case version. Reject reuse for a different request.
2. For a new key, check current version, ownership, evidence and policy. On a stale version return a conflict or failed precondition. Otto must reread and reconsider. Use a uniqueness constraint to arbitrate concurrent submissions.
3. In one platform transaction save the booking intent, receipt, audit entry and outbox work. Return `202 Accepted` with an operation reference. Deliberately lose this response in a test.
4. Otto retries with the original key. Assert one durable intent and one simulated courier booking. Feed the eventual confirmation back as an event. An ambiguous external provider result is reconciled or referred to a person before retrying.
5. Recheck authority and relevance at dispatch. If ownership changes before submission, suppress stale automated work. If the courier already accepted it, let staff see the actual pending or confirmed operation.

### Events, recovery and handover

- Platform transactions append domain events to an outbox. A background sender delivers authenticated HTTP events to Otto's durable inbox, independently of web requests. Include stable event ID, type, schema version, case ID and version, occurrence time, actor kind, correlation and causation IDs. Include only the minimum payload. Propagate trace context across HTTP and link later work by case and event.
- Acknowledge after the inbox commit. Retry with bounded backoff, expose stalled deliveries and support replay after outages. Deduplicate by source and event ID. Process one writer per case with separate cases concurrent. Treat late events as prompts to read the current case. Outgoing Otto messages and ordinary receipts must not recursively trigger more replies.
- Platform events cover customer web/SMS, courier push, changed tracking from polling, due promises and human decisions. Python adds the fixed daily review and peer requests. Retain all seven triggers. Unchanged polls and repeated receipt notifications must produce zero model runs.
- No transaction spans both services. Python persists the batch and action keys independently of platform receipts. On recovery, reconcile accepted effects before continuing. Test crash points on either side of each commit. Preserve pending interrupt IDs, command keys and thread mappings during migration.
- Assistance ends the run and waits for an operator completion event. A premium action parks a native Deep Agents interrupt. Dispatch records a decision bound to the exact proposal, action version and expiry. Resume the matching thread and verify authority again in .NET. Takeover blocks further agent writes until an explicit handback. Mark superseded decisions visibly.
- Provide an operational disable switch on the platform as well as the ability to stop Otto. Keep human work and incoming messages available in both cases. With automation intentionally disabled, route new cases to Dispatch. On re-enable, require explicit assignment for manually owned cases. Show an overdue queue for any missed commitments.
- Use OpenTelemetry for the platform and HTTP boundary, LangSmith for Otto runs and evaluation. Show one investigation across both using opaque correlation IDs. Redact credentials, phone numbers, private notes and raw customer details. Do not require a telemetry backend to complete a delivery.

### Data, migration and deployment

1. Retain ordinary Postgres in Compose and Supabase Postgres as the hosted option. One instance with private `operations` and `otto` schemas is enough. Give each runtime a distinct login, search path, migration history and permissions. Prove Otto cannot read or write operational tables. No cross-schema joins, cross-service foreign keys or shared ORM classes.
2. Map existing data before changing schema ownership. Prefer a compatible mapping or non-destructive migration that keeps IDs and relationships intact. Keep existing migration history. Baseline EF carefully if it takes over existing tables. Never run competing migration systems against the same tables.
3. Rehearse on a disposable copy. Compare customer and shipment counts, case versions, open tasks, outstanding deadlines, message/receipt links and checkpoints before and after. Keep a rollback path. For empty fixture-only projects, document a fresh-start path. Do not discard existing data to simplify a migration.
4. Transfer one command family at a time. Keep one writer and one external dispatcher active per effect. Quiesce the old producer, reconcile pending work and switch routes before retiring duplicate code. A rollback must fence the replacement writer and account for actions already sent.
5. Build two Docker images and retain one local Compose entry point. Make manual-only startup work without Otto, model secrets, LangSmith or live vendor accounts. A named Compose profile for Otto is one option. Serve the built React app and role-filtered SSE from the platform or preserve an existing independent web host. Remove any Python dependency from the manual request path.
6. Share a deterministic demo time source via a controlled interface. Advancing it must exercise the actual due-work handlers. Use real time for leases and network deadlines. Default to simulated transports, keep live SMS opt-in and prevent bulk clock advances from sending real messages. Keep API, UI, test fixtures and CI free of secrets.
7. Update local and hosted instructions, service-specific examples, health checks, migrations, startup order and tests. Show how to stop, restart, replay, reconcile and roll back. Keep DigitalOcean App Platform as the example host. This task covers code and configuration. Do not provision paid infrastructure, deploy publicly or send a real text as part of validation.

## Implementation order and exit checks

| Increment | Exit test |
| --- | --- |
| 1 · Inventory and revised story | Baseline recorded, revised spec coherent, feature migration map visible |
| 2 · Manual vertical slice | Start .NET, React, Postgres and simulated dependencies with Python stopped. An operator handles OP-1047, sends a reply and schedules a follow-up. The customer sees the result |
| 3 · First Otto slice | Python reads the same case over HTTP and schedules a callback. Replace Otto before the deadline. The resulting event produces one appropriate simulated message |
| 4 · Port remaining implemented features | Existing portal flows and Python agent tests pass through the new boundary. One owner per table, timer and external effect. No operational SQL remains in Otto |
| 5 · Failure drills | Lose the booking response, replay events, stop Otto during human work, confirm delivery at 18:29 and test concurrent cases. Verify receipts, evidence, consent and ownership after restart |
| 6 · Package and document | New checkout instructions work, both images build, independent startup is verified, old single-service assumptions are removed and deferred work is explicit |

Run the repository's frontend checks, browser journey and integration tests against Postgres. Include `dotnet build`, `dotnet test`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` and `uv run pytest` in their respective projects. Add a contract test using Otto's real HTTP client against .NET. Test expired approval, private-note isolation, refusal of cross-customer reads and denial of direct database access. A scripted model and simulated providers are sufficient for CI. Identify anything that could not be exercised.

## Evidence for the articles and final report

Keep **Who wakes the agent?** as the accessible parcel story. Use **Otto Pilot** to trace one promise across technologies. Let the contract log answer the follow-up question, *How much of the delivery platform had to change?* Count endpoints reused, changed and added after the documented baseline. Separate work caused by moving languages from work required to integrate the agent. If no independent baseline existed, describe that limitation.

Return links to the revised spec, migration inventory, API contract and run instructions. Summarise what was reused, moved, retired and deferred. Include exact local commands to run the three scenes, test results and any blockers. Include a sanitised example timeline showing the operator and Otto using the same business capability. Report only results actually observed.

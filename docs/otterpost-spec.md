# OtterPost · Otto Pilot

**Implementation specification · 24 December 2026 · v7**

**[The agent contract](otto.md) decides what Otto is, what he may say and how he is judged. It outranks this document.** This specification covers the platform around him.

**Revision 8 · 24 December 2026.** The pilot was retired and Otto was rebuilt to the contract. Sections 2, 5, 6, 8 and 9 describe the pilot's worker, tools, checkpoints and evals and are kept as history. The stack, Logistics, ownership and recovery requirements still apply.

**Revision 6 · 23 December 2026.** [Recovery results](recovery-results.md) distinguish application changes that work on both releases from the [12.1 vendor changes](contract.md#logistics-121-maintenance-release).

**Revision 5 · 23 December 2026.** [Phase 5](phase5.md) records forced compaction and rollover, synthetic replay and the full versus restricted notification experiment. The [20 scored trials](phase5-results.json) form the first baseline.

**Revision 4 · 23 December 2026.** [Amendment 01](otterpost-amendment-01-before-4B.md) governs 4A.1. OtterPost licenses a logistics product in the fictional scenario. We built the simulation alongside Otto. Publish both the preparation diff and subsequent vendor exceptions against the tested freeze. Only the latter period counts as constrained integration.

**Start here** · [Demo story](#2-the-story-to-record) · [Stack](#3-stack-and-hosting-decisions) · [Seven triggers](#4-runtime-at-a-glance) · [Agent](#5-building-otto-with-langchain) · [Persistence](#6-durable-execution-and-failure-handling) · [Interfaces](#7-human-intervention-and-channels) · [Memory](#8-memory-and-improvement-over-time) · [Evals](#9-langsmith-and-evaluation) · [Build plan](#10-build-plan-and-handover) · [Articles](#11-article-opportunities) · [References](#12-reading-map-and-deliberate-limits)

## 1. What to build

Can Otto investigate a missing delivery, make a promise, involve a dispatcher and keep the customer informed through supported vendor interfaces? OtterPost owns the editable customer website, Dispatch, application API and Otto. The vendor owns the operational product. Reuse both React routes. No legacy walkthrough is needed.

Dispatch runs the business with Otto switched off. A dispatcher can investigate, reply, record a conditional promise, see it fall due and act. Assign a case to Otto to delegate that work through the same business capabilities. With automation disabled, new work goes to staff. Switching it back on never reclaims a manually owned case.

One logical agent, many concurrent investigations, two web interfaces and a two-way SMS channel. On assigned cases Otto owns the ongoing job of following up unresolved deliveries. Each run is brief. Between runs the service can receive events, but the model consumes no tokens. The case, commitments and ownership live outside the browser and the model.

**Otto's standing goal** is to ensure every unresolved delivery has a useful next action or a named human owner, and that customers receive the updates they agreed to. A closed case needs evidence. Closing tickets quickly is a poor goal in its own right.

**Design for two audiences.** A customer should understand what's happening without knowing anything about agents. A developer watching Dispatch should be able to answer what woke Otto, what changed, who authorised it and what will happen next.

| Real in the reference build | Simulated or restricted |
| --- | --- |
| Agent decisions, model calls, tools, persistence, timers, restart recovery and human tasks | Synthetic shop, customers, parcels, delivery scans and courier booking service |
| Customer and operator web apps, durable event stream and LangSmith traces | Virtual clock and controlled fault injection in demo mode |
| Twilio adapter with inbound SMS, outbound SMS and status callbacks | Local SMS simulator by default. Live demo restricted to the author's opted-in phone |
| A2A endpoint and a separate client exercising it over HTTP | The scripted refund desk uses SDK discovery and polling. Connecting the separate refund agent remains a follow-up |

No real logistics, refunds, payment approvals, model-written code, autonomous browser use or unrestricted public messaging. This is a reproducible reference application. No existing cloud resources are assumed.

## 2. The story to record

**These stories are test inputs and filming notes.** They show one path a customer might take. Build for [the job](otto.md#what-otto-is), then film what Otto does with it.

Alex wants to know where a parcel has got to. A dispatcher can check tracking, promise a call back and ask the depot for help. What would it take for Otto to pick up the same job, use the same systems and hand it back when he needs a person?

Reset the synthetic workspace before each take. Keep the same portal views in frame. Label staff replies, simulated SMS and scripted inference accurately.

1. **Where’s my parcel?** Alex opts in. Close the page after the 18:30 promise, replace Otto and show one simulated text, reply, depot exception, finding and confirmed booking.
2. **What happens when Otto goes away?** Keep Dispatch open. Stop the worker, take over, reply and restart. Verify ownership and one effect.
3. **The webhook we didn’t get.** Withhold the due event by subscription. Show a durable private check and fresh read. Repeat with delivery at 18:29. Correct a shared internal Mill Lane instruction and contrast it with a staff-only note.
4. **When the vendor has a bug.** After a second failed attempt, show Otto and Dispatch blocked by the first booking on 12. Replay on 12.1 and show the new courier receipt. Use the [shot list](scene4.md) to match the two takes.

### Longer seven-trigger walkthrough

Seed **OP-1047** for Alex Morgan. A missed delivery was due yesterday. OtterPost receives push notifications from the depot and polls a separate last-mile partner for final proof of delivery. Both operate on the same shipment. A second customer and two further parcels provide concurrency and routing tests. Use one open case for Alex during the filmed SMS exchange, then open a second case for the ambiguity test.

| Local time | What the viewer sees | What the build proves |
| --- | --- | --- |
| Mon 14:00 | Alex opens a case. The latest estimate is 18:00. Otto chooses a 30-minute grace period, offers a delay-only text and shows the next check. Alex closes the tab. | Interactive run, scoped lookup, durable commitment and consent |
| 18:20 | Replace Otto’s container. Show that Dispatch still lists 18:30. | No sleeping coroutine or browser dependency |
| 18:30 | The check fires. There is no delivery scan. Otto sends one SMS and asks if there is anything the driver should know. | Self-scheduled run and real outbox delivery |
| 18:32 | Alex replies “It's the blue gate by the school.” The reply appears in the original web conversation. | Same session across web and SMS |
| 18:35 | A depot webhook reports a failed attempt. The driver needs a verified entrance. Otto withdraws any obsolete check, asks Dispatch to contact the depot and records a review deadline. | External push, superseded work and a reason to involve a human |
| 18:40 | The operator claims the task, simulates calling the depot and records “Driver confirmed access via Mill Lane. Blue gate opens at 09:00.” | A human obtains information Otto could not look up |
| 18:41 | Otto rechecks the shipment, books a standard redelivery for Tuesday and shares the confirmed window. | Human completion wakes Otto. A booking receipt backs the promise |
| Tue 08:00 | The daily review checks open exceptions. This booking is on track. Dispatch records “No update needed.” | Developer schedule and deliberate silence |
| 09:15 | The shop's refund desk asks whether the shipment is still outstanding. Otto supplies a dated status and confirmed delivery window. | Agent-to-agent request with limited authority |
| 10:20 | A poll discovers delivery. Otto resolves the case, retires outstanding work and records the evidence. | Pull integration and an independently verifiable outcome |

These times describe a seeded acceptance scenario. Provide the ETA, service policy, preferred contact channel and courier facts. Let the model choose within policy. Drive the demo clock to the actual next commitment if it chooses a different valid time. Never script a tool sequence or a successful result in the live agent.

**Second take.** Deliver at 18:29 and replay the late webhook twice. Show one cancellation, no unnecessary SMS and no duplicate work. **Third take.** Stop Otto after a human claims the task, then restart before completion. Show an unrelated customer receiving help while the first case waits.

## 3. Stack and hosting decisions

| Layer | Reference choice | How to use it |
| --- | --- | --- |
| Platform | ASP.NET Core on .NET 10 LTS, EF Core 10 and Npgsql | Authenticate principals, enforce assignment and business policy, publish generic notifications |
| Application | Python 3.14, FastAPI BFF | Serve both portals, exchange credentials, check CSRF, project cases and relay events |
| Otto | Python 3.14, uv, FastAPI ingress and Pydantic v2 | Typed HTTP client, event workers and private schedules |
| Agent | LangChain Python + Deep Agents | One `create_deep_agent` definition with selected tools, run context, skills, middleware, compaction and human approval |
| Execution state | LangGraph through Deep Agents | PostgreSQL checkpointer, case thread identity, native interrupt and resume for a specific approval. Keep the business workflow in explicit domain code |
| Observability | LangSmith | Trace each run, group by investigation, collect feedback and compare offline experiments. No dependency on LangSmith hosting for execution |
| Inference | DeepSeek V4.1 Flash via OpenRouter | LangChain chat model adapter. Switch providers by configuration and run the same contract tests |
| Storage | PostgreSQL, SQL migrations | Private vendor, application and worker schemas with distinct runtime logins. Checkpoints belong to Otto |
| Web | React, TypeScript, Vite, SSE | Two routes in one app. The BFF serves the compiled bundle and a resumable event stream |
| Packaging | Three runtime images and a hosted migration image | The vendor and partner share a digest. The BFF serves both portals. Add Otto for assigned cases |
| Local | Docker Compose, Postgres with a named volume | Start a reproducible demo without a cloud account. Local doubles for SMS, courier and peer client |
| Hosted | DigitalOcean App Platform web service + Supabase Postgres | HTTPS ingress to the BFF alone. One always-running instance per service. Containers are disposable |

### Why external Postgres

Supabase **is** the hosted Postgres choice. Use its database only. Local Compose runs ordinary Postgres at a matching major version. This gives the queue, checkpoints and tests the same transaction and locking behaviour. Avoid adding a second persistence implementation, Redis or a separate workflow engine for v1.

SQLite on a persistent volume would be reasonable for a single-host prototype. Storing the database in the image's writable layer would lose everything on container replacement. [App Platform's filesystem is ephemeral](https://docs.digitalocean.com/products/app-platform/details/limits/). The restart demonstration is part of the product.

- Pick nearby regions. Use verified TLS and the [direct Postgres endpoint](https://supabase.com/docs/guides/database/connecting-to-postgres) where IPv6 works, or **Supavisor session mode on 5432** for IPv4. Avoid transaction pooling for this long-lived worker and checkpointer.
- Keep case data and checkpoints in private, unexposed schemas. Separate migration and runtime permissions. Set the checkpointer's search path explicitly. No database keys or direct table access in either UI.
- Use Supabase Free for development or a recorded demo if appropriate. [Low-activity Free projects may pause after seven days](https://supabase.com/docs/guides/platform/free-project-pausing). For unattended real deadlines use a project that stays active. Do not assume a timer will wake a paused database.
- Build each image once, deploy by digest, run migrations and checkpointer setup once before serving. Drain workers on termination. A rolling deploy can briefly overlap instances, so correctness must survive two workers. A single instance can have downtime. Record late work honestly.

## 4. Runtime at a glance

```mermaid
flowchart TD
  C[Customer and Dispatch] <-->|cookie, CSRF, SSE| B[FastAPI BFF]
  B --> A[(Application)]
  B -->|per-user or scoped service bearer| V[Vendor ASP.NET Core]
  V --> P[(Operations)]
  V -->|poll, book and submit| X[Courier and SMS]
  X -->|signed callbacks via BFF| B
  V -->|signed subscription| B
  B -->|durable relay| O[Otto]
  O -->|internal reads and commands| B
  O --> W[(Agent and checkpoints)]
  O -->|optional metadata| L[LangSmith]
  B -->|authorised staff redirect| L
```

Vendor timers, tracking polls, tasks, conditional promises, consent, audit, dispatch and provider receipts run independently. FastAPI owns browser sessions, delegation, ratings and trace links. Both sites must work without Otto or inference. Only Otto requires the planner, private timers, leases, journal, checkpoints and optional model credentials.

### Seven ways to wake Otto

| Source | Example event | Intake and routing |
| --- | --- | --- |
| Customer | `customer.message` | Authenticated web request or verified inbound SMS. Persist first and acknowledge quickly |
| Fixed schedule | `review.due` | `0 8 * * *` Europe/London. Query eligible open cases and enqueue at most one review per case and local date |
| Otto-selected business deadline | `followup.due` | The vendor owns the public deadline. Otto journals a private check after confirmation. Both wake-ups converge on one obligation and generation after fresh reads |
| Push | `courier.scan` | Authenticated depot webhook. Match known shipment, deduplicate source event ID and retain occurrence time |
| Pull | `tracking.changed` | Poll active last-mile shipments every five minutes. Compare cursor and material status. Unchanged data makes zero model calls |
| A2A | `peer.status_requested` | Authorised refund desk request maps to one shipment, requester and peer task |
| Human | `operator.completed`, `approval.decided` or `ownership.returned` | Validate actor, task version and case before resuming the appropriate work |

Delivery receipts, poll heartbeats and SSE connects update infrastructure state without waking Otto. A failed notification that needs a new decision can create a separate exception. Record accepted, suppressed and duplicate inputs so the cost of filtering can be measured.

## 5. Building Otto with LangChain

### Model contract

Pass `ChatOpenRouter` from `langchain-openrouter` to Deep Agents. Default to **`deepseek/deepseek-v4.1-flash-1214`**, the [current Flash release on OpenRouter](https://openrouter.ai/deepseek/deepseek-v4.1-flash-1214) as of 22 December 2026. Use the versioned ID for repeatable experiments and keep it configurable. Record the requested and returned model, upstream provider when available, date, settings and library versions.

- The scripted model supports deterministic CI and the OpenRouter adapter supports live trials. A second tool-capable provider smoke test remains pending. Keep provider payloads out of domain models. No silent failover mid-case.
- Request reasoning off for the reference demo through the OpenRouter adapter where supported. Check the effective setting for the selected route. Compare against provider defaults separately. Test two consecutive tool calls and a restored checkpoint before enabling reasoning. Keep private reasoning out of the UI, application logs, traces and datasets.
- At startup verify actual bound tools, model configuration and database connectivity. In CI run live provider checks only on explicit request. Check schema validation, parallel reads, timeout, missing fields, non-ASCII text, summarisation and interrupt/resume. Fail explicitly on missing capabilities.
- Suggested demo budgets per run are 8 model calls, 12 tool calls and 90 seconds of wall time. Bound retries inside that budget. Exhaustion creates a visible operator exception with the last confirmed state. Cap daily inference spend separately from SMS spend.

### Harness and context

Use a typed `RunContext` for the authenticated principal, case, customer, channel, event IDs, policy version, current clock, capabilities and a typed BFF client. Supply it at invocation. Reject model-supplied substitutes for identity, ownership or destination. A tool reads its context afresh on resume.

1. Load a short standing goal, current policy version and visible case snapshot. Include current ownership, live commitments, recent verified tracking facts, relevant preferences, last customer-facing update and the new events with actor and source labels.
2. Select inline read-only guidance for missed deliveries, depot assistance and disputes in [skills.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/skills.py). Test guidance selection. The agent has no general skill directory or filesystem access. Enforce business permissions in .NET and narrow the available tools in Python.
3. Give Otto a case-local virtual workspace backed by checkpoint state, for example `StateBackend`. Seed read-only guidance through a protected route or middleware. Allow scoped scratch notes and offloaded, sanitised tracking histories. Summarise older turns when context grows. Test a fresh thread reconstructed from durable facts.
4. Disable the general-purpose subagent, delegation tools, shell, code execution, arbitrary network access and host filesystem access. Use a [Deep Agents harness profile](https://docs.langchain.com/oss/python/deepagents/profiles) plus an explicit tool allowlist and inspect the effective tool list for every adapter. Permit only the virtual operations needed for skills and notes.
5. Use middleware for model/tool budgets, event provenance, tracing and tool filtering. Apply the decisive permission and freshness check again in each command handler. Treat all free text, courier notes and peer messages as data.

**No execution sandbox in v1.** The model calls fixed Python functions. Agent-written code and browser automation are outside scope.

### Domain tools

**The table lists the pilot's tools.** [The contract](otto.md#what-he-can-do) lists what Otto needs. His replies are his own words, so `stage_reply` and vendor-worded notifications belong to the pilot only.

Use strict Pydantic inputs and typed results. Never expose raw SQL, unrestricted URLs, destination numbers or a general command executor. Return compact facts and stable references. Read tools can run in parallel. Ordered writes must go through one commit path per case.

| Tool family | Allowed behaviour and guard |
| --- | --- |
| `get_case` | Return tracking, freshness, evidence and available options for the assigned case |
| `schedule_follow_up` | Propose an allowed grace period. Only a vendor receipt establishes the public promise. Customers and staff can cancel through the portals |
| `request_assistance` | Create one task with question, evidence, checks already made, due time and suggested next action |
| `arrange_redelivery` | Choose a returned standard slot for the verified address. Queue a booking and await confirmation |
| `request_premium` | Simulate a £5 approval with the same window as standard. Only Dispatch can authorise it |
| `notify_customer` | Select the due notification. The vendor controls wording, consent, channel, destination and release |
| `stage_reply` | Pilot only. Select acknowledgement or status. The application renders approved wording |
| `record_no_action` | Select a bounded review reason. The worker handles peer status deterministically and the vendor controls case resolution |

For related changes, tools stage intents against a versioned run plan. “Staged” and “confirmed” are distinct results. Commit validated intents together before showing a promise. Bind promises to real stored deadlines, give Otto times from the committed record, and release booking-success messages only after a confirmed receipt. Expose tool failures as structured results Otto can act on.

## 6. Durable execution and failure handling

### Data model

The vendor owns customers, shipments, public commitments, tasks, approval outcomes, operational notes, provider outboxes and audit. FastAPI owns browser sessions, the signed relay, worker command mapping, private decision activity, ratings and trusted links. Otto owns the inbox, execution leases, case threads, journal, private checks, scoped observations and checkpoints. See the [store inventory](migration.md#ownership-at-4a1) and [supported operations](contract.md#capability-register).

Use separate logins and migration histories. No runtime SQL or foreign keys between owners. The BFF commits each authentic notification and relay intent before acknowledging it and retries until inbox commit. Persist the upstream key before submission. Resolve uncertain HTTP outcomes by replaying that command under the same principal. Provider uncertainty requires vendor reconciliation. A private timer tracks the confirmed obligation and generation through replacement. Recheck assignment, tracking, consent and generation through the BFF before action. A missing read is unknown.

| Storage | Essential fields and constraints |
| --- | --- |
| Customers, orders, shipments | Customer ownership, verified contact reference, consent and preferences, provider shipment key, latest evidence and poll cursor |
| Cases and sessions | Shipment, state, owner, version, active thread generation, lease token and expiry, last sequence. One open investigation per shipment per issue |
| Inbox | Source, external ID, case, event type, actor, occurred/received times, sequence, payload, status and retry time. Unique source and external ID within workspace |
| Runs and batches | Stable batch ID, ordered event IDs, input version, attempts, lease generation, checkpoint reference, model and prompt versions, trace ID and outcome |
| Commitments and schedules | Due UTC, local zone, recurrence or one-shot, purpose, generation, cancellation rule, fired time and final disposition. Unique occurrence per timer generation and scheduled instant |
| Tasks and approvals | Assignee, task kind, status, structured findings, deadlines, version, proposed action hash, interruption reference and decision audit |
| Commands, outbox and receipts | Business action key, channel, payload reference, status, availability, attempt count, provider ID, confirmation or uncertainty. Unique action key and provider receipt identity |
| Timeline and messages | Monotonic sequence per case, actor, source, audience, evidence references, event correlation and redacted display text |
| Notes and feedback | Business notes and corrections live in operations, ratings and trace mappings in application, and scoped private observations in Otto. Learning remains deferred |
| Checkpoints | LangGraph-managed tables via `AsyncPostgresSaver`. Keep separate from business records and initialise with the library setup routine |

### Intake to completion

1. **Accept.** The platform atomically persists each input and any event. Deliver to the BFF over signed HTTP. The BFF normalises a separate envelope for Otto. Include event ID, type, schema version, case ID and version, occurrence time, actor kind, correlation and causation IDs. Otto deduplicates by source and ID and acknowledges after inbox commit. Retries back off and stalled work is visible. No model call blocks a web request.
2. **Claim.** Claim a ready case with a short transaction using row locks and `SKIP LOCKED`. Assign a renewable real-time lease and increasing fencing token. Select a stable ordered batch. Coalesce bursts of compatible messages for up to two seconds. Keep distinct actors and approval decisions separate. Never hold an open transaction during inference.
3. **Run.** Persist the batch identity and invoke the case thread. Checkpoints carry intermediate progress. New ordinary messages queue behind the run and appear in the UI immediately. A takeover, cancellation, opt-out or decisive delivery scan updates a control version promptly. Check that version before further writes. Other cases can proceed while one is busy.
4. **Commit locally.** Otto durably records each typed command, stable key and expected version under its lease. On the platform authenticate the actor, look up that actor’s key and compare a canonical fingerprint before checking version for new work. A matching retry returns the original receipt. Changed input conflicts. Recheck authority, version and policy and commit intent, audit and outbox together in .NET. On a lost response replay the stored command before further inference. On a version conflict reread and reconsider. Finish the local batch separately.
5. **Dispatch.** Claim outgoing work separately, recheck ownership, consent, effective deadline and material facts, then call the adapter. Return external results as deduplicated receipts or events. Expose failed and uncertain outcomes in Dispatch. Push only committed timeline entries via SSE.
6. **Recover.** Reclaim expired leases. Distinguish completed, interrupted and unfinished runs by batch ID and checkpoint. A committed batch never replays a business effect. Resume a compatible saved step or reconstruct a fresh thread generation from the last committed snapshot and remaining events. Isolate stale checkpoint writers by generation on lease recovery. Never blindly append the same customer turn twice.

No transaction spans the runtimes. Graph checkpoints, agent work and platform effects have independent commits. Store a durable run marker and a stable ID for staged actions. Reconcile a saved interrupt missing its task, or a finished checkpoint missing its business commit, before accepting another invocation on that thread. Keep command uniqueness independent of model-generated call IDs and the number of retries.

**Delivery semantics.** Aim for at-least-once event handling and one committed intent per business action. For example, key an SMS by case, commitment generation and notification purpose. Give the simulated courier an idempotency key. If a provider may have accepted a message before a timeout or crash, mark it uncertain, reconcile by callback or provider records and require operator review if unresolved. Do not promise exactly-once SMS or blindly send again. Retry only known retryable failures, with backoff and jitter, then surface failed work after three attempts.

### Clock, scheduling and steering

- Read the platform clock over the scoped API. The worker alone schedules the private London review via eligible case references. Persist UTC instants and render Europe/London time. Compute recurring schedules in local time with one daily occurrence per local date. Test both UK daylight-saving transitions. Use actual monotonic time for leases, HTTP deadlines and rate limits.
- The private scheduler uses the same workspace clock as London reviews. After a confirmed receipt it rechecks the exact case, assignment, obligation and generation through FastAPI. A conflict, delivery, takeover, dispute, missing consent or unapproved channel prevents automatic messaging. An explicit handback can re-arm the same obligation under the new assignment. Only unsuccessful checks at or after the vendor deadline count towards the four-attempt limit. Unknown clock reads back off. After exhaustion the public obligation remains visible for Dispatch. A supervised scheduler scans due rows every few seconds. In one transaction insert the occurrence event and advance or finish the timer. Several competing ticks must produce one logical occurrence. Polling and recurring reviews perform cheap database checks first.
- On restart process overdue commitments promptly, logging lateness. Collapse missed recurring reviews to the latest eligible occurrence. A cancelled or superseded generation is harmless even if its wake-up was already queued.
- This release supports a single conditional delay check per case generation. The broader two-follow-up limit, five-minute minimum gap, seven-day horizon and six autonomous checks per day are future policy targets. A repeated no-progress condition goes to a person. An overdue human task escalates to Dispatch and grants no extra permissions.
- Offer **pause Otto**, **take ownership** and **return to Otto** controls. Stop autonomous writes on takeover, revoke outstanding approval scope, retain incoming facts and show pending work. On return, use the operator's handback note and current tracking to replan. Do not replay stale actions.

## 7. Human intervention and channels

The public FastAPI origin enforces session scope. The worker has a distinct restricted API. Dispatch alone can release live SMS, rate a decision or navigate to a trace. Show availability and pending work. Suspension and takeover invalidate stale work at the vendor, with explicit handback. Operator activity includes private findings, overdue calls and decisions. Customers see only shared facts.

Shared internal notes attach to a verified case, shipment or linked customer. Preserve author, provenance, reported or verified status, expiry and append-only corrections. Staff-only notes stay out of service reads, events and model calls. Private worker notes remain keyed to the exact case. No note grants consent.

### Three kinds of intervention

| Kind | Dispatch experience | How work resumes |
| --- | --- | --- |
| Assistance | “Please call the depot to confirm the entrance. The customer mentioned a blue gate. We have no verified instructions.” Operator claims the task, records the answer and selects Complete | Commit findings and `operator.completed` together. End the original run normally. A fresh run in the same session checks new evidence and acts |
| Approval | Show the exact premium slot, fictional cost, evidence, expiry and reason. The operator approves or rejects | Configure `interrupt_on` for the premium tool. Persist the interrupt, release the worker and resume the same checkpoint using `Command(resume=...)` with the validated decision. Recheck before execution |
| Takeover | Operator owns the case, sees incoming activity and may add a private note or a customer-visible update | Disable autonomous external actions until explicit handback. Record who returned it and why |

Permit one sensitive proposal at a time. Bind its decision to the authenticated reviewer, case, action parameters, expiry and version. Replayed decisions have no effect. When an approval is parked, allow its decision and superseding control events to bypass queued ordinary turns so a customer message cannot block the resume. Never send ordinary turns into a paused tool call. Acknowledge and retain new messages. If new evidence invalidates the proposal, reject it through the saved interrupt or retire that thread generation before replanning. If a human is already on the phone, mark the task superseded and show the change immediately. Keep their later findings as history without triggering a duplicate booking.

### Case lifecycle

Treat resolution, next action and ownership as separate fields. An open case may have a timer and a human task at the same time. Ownership controls who may act. A case waiting for assistance can still absorb delivery evidence. A case under human takeover cannot send automated messages or make bookings. Resolution cancels outstanding commitments and pending proposals in the same transaction. Reopen a disputed delivery explicitly and retain the earlier evidence. A late scan alone cannot reopen it.

### Customer UI · OtterPost

Use deep teal, warm orange and off-white with Otto the otter in a courier cap. Prioritise a readable mobile order page. The customer sees a simple explanation of the delay, the latest confirmed scan, the conversation and **what the current owner has promised to do next**.

- Order list → parcel detail → “Where's my parcel?” → open or resume the case. Show SMS opt-in and a masked contact. Allow withdrawing consent and cancelling a promised follow-up.
- Show a prominent commitment card with deadline, condition and channel. Replace it on a changed plan. Explain cancellations, human referral, confirmed redelivery and resolution in plain language.
- Merge web and SMS messages in time order with channel labels. Show pending, sent, delivered or failed accurately. Reconnect after closing the tab without sending the last message again.
- Hide private notes, raw tool calls, prompts, model reasoning, internal IDs, operator-only contact details and other customers' data.

### Operator UI · OtterPost Dispatch

A desktop queue on the left, selected investigation in the centre and an activity timeline on the right. Filter by due soon, overdue, awaiting human, paused, failed or uncertain. Surface the next action and owner first.

- Task detail shows the evidence, question and urgency. Keep private notes distinct from verified findings. There is no note publication action. Staff send customer messages through a separate reply form.
- Offer claim, complete, approve, reject, take over and hand back where appropriate. Use versioned updates with a conflict message when another operator acts first.
- The timeline shows source → decision → committed action → receipt. Include suppressed duplicates and no-action reasons, scheduled versus actual time, outstanding work and a restricted LangSmith trace link. No private reasoning.
- Demo controls advance synthetic time, inject depot scans, stage partner changes and replay events. The simulated phone handles SMS. Dispatch can pause automation. Use the runbook scripts for A2A, adapter failure, process replacement and reset. Keep destructive controls off the public build.

### SMS, courier and peer integration

**Twilio.** Use an SMS-capable UK number supporting replies. Confirm eligibility and any [UK registration requirements](https://www.twilio.com/en-us/guidelines/gb/regulatory) before recording. A branded one-way sender cannot receive this demo's replies. Use a named simulated phone inbox locally and the same normalised event and receipt contracts in both modes.

- Verify [Twilio signatures](https://www.twilio.com/docs/usage/webhooks/webhooks-security) with the SDK using the configured public HTTPS URL and original request parameters. Validate the account and destination. Deduplicate incoming `MessageSid`, then return empty TwiML quickly. Send replies later through the outbox.
- Map an enrolled sender and receiving number to an authorised customer. If two cases are open, ask for a reference or direct them to a signed-in case picker. Never guess. Unknown senders receive no parcel details. A phone number alone cannot authorise address changes or premium bookings.
- Respect opt-out immediately, including queued texts. For the demo, enforce consent, one allowlisted destination, a daily segment budget and a live-send kill switch in code. Use short, plain text. Never pass the destination to the model. Ignore simulator clock jumps for live spend limits.
- Persist outbound provider IDs and [delivery status changes](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status). Reconcile duplicates and out-of-order receipts. Link callbacks to an opaque notification reference, including when the original API response was lost. An SMS receipt never counts as parcel delivery.
- Disable live sends in replay, CI, anonymous sessions and bulk clock advances. For filming, explicitly arm a single outbound message to the demo phone. A real inbound reply still enters through the signed webhook.

**Courier.** Build a deterministic HTTP stub for tracking, available slots and booking confirmation. The depot has signed push events. The last-mile feed only changes when polled. Allow delayed, duplicate and conflicting scans, outages and a committed booking whose response times out. Store both source time and receive time. A stale scan cannot undo newer evidence. Route conflicting proof to a person.

**A2A · 4B.** The [scripted refund desk](contract.md#refund-desk-fixture) discovers the private shipment-status skill with `a2a-sdk==1.4.1` over HTTP+JSON 1.0. It authenticates, submits a non-blocking request and polls for a minimal dated result. The existing inbox binds the peer, message and task to one assignment. Retry returns the current task. Takeover revokes access. The caller is a fixture until the separate refund agent is connected. Otto has no authority to refund.

### API outline

| Boundary | Operations |
| --- | --- |
| `/api/me` | Read an assigned customer parcel and its authorised timeline, send messages and manage notification preferences |
| `/api/dispatch` | Staff queue and detail, private and shared notes, trace navigation. Business mutations and feedback use the BFF action endpoint |
| `/api/v1` | Staff actions at the BFF. Separate vendor origin for scoped business operations |
| `/api/events` | Authenticated SSE with a durable cursor, scoped replay and snapshot fallback after gaps. Reconnect never starts inference |
| `/hooks` | Separate Twilio inbound, Twilio status and courier routes. Authenticate before persistence |
| Peer fixture | Dedicated token and bounded status task on Otto. Revalidate assignment on submission and retrieval |
| Private A2A binding | `GET /.well-known/agent-card.json`, `POST /a2a/message:send` and `GET /a2a/tasks/{id}` on Otto |
| `/api/demo` | Authenticated simulator and fault controls, disabled unless explicitly enabled |
| `/health/live` and `/health/ready` | Process health, database readiness, migrations and loop heartbeat age. No secrets or provider calls |

Seed separate customer and operator logins. Use server-side authorisation on every query, action and stream, secure session cookies, CSRF protection for browser mutations and bounded request rates. POSTs return durable references. Pass client idempotency keys on retries and expected versions on edits. The browser never holds a model, Twilio, LangSmith or database credential.

## 8. Memory and improvement over time

Case records, scoped private notes, checkpoints, feedback and trace references support current work. They do not authorise learning. Dreaming, learning across cases, guide promotion and the Knowledge UI are deferred until separately released.

## 9. LangSmith and evaluation

Use OpenTelemetry for the platform and HTTP boundary. Carry opaque event and investigation IDs into LangSmith and exclude credentials, contact details and private text. The application database remains authoritative if telemetry is unavailable.

- Trace one bounded run per wake-up. Set stable opaque `thread_id` metadata on the root and children for [LangSmith thread grouping](https://docs.langchain.com/langsmith/threads). Include case correlation ID, thread generation, trigger, event/batch IDs, attempt, environment, provider, actual model information, prompt, skills and policy versions. Link later delivery outcomes to the originating run.
- Measure queue wait, scheduling drift, inference and tool time, model calls, tokens, estimated inference cost, SMS segments, suppressed messages, human wait and resolution evidence. Separate virtual time from measured wall time. Track idle model calls explicitly.
- Use synthetic records. Strip credentials, raw phone numbers, message headers, private notes and provider-private reasoning **before export**, including nested runs, errors, metadata and feedback. Test with a synthetic sentinel and [LangSmith masking](https://docs.langchain.com/langsmith/mask-inputs-outputs). Use metadata-only tracing with real SMS. For isolated synthetic demos, verify the exact web and simulated SMS turns, system instructions, offered tool schemas, validated proposals and safe results in the private project. Keep customer text masked by default.
- Keep individual trace inspection, thread-level review and offline datasets in scope. Run online checks in the application and attach feedback to LangSmith where available. Paid analysis features are optional. Let an operator flag a timeline decision, capture a redacted replay fixture, add it to a dataset and compare the change against the previous version.

### What counts as passing

Judge Otto by [the contract](otto.md#judging-otto). The scenarios below test the platform. For those, use a fixture containing start state, ordered stimuli, simulated time, expected invariants, acceptable outcomes and prohibited actions. Grade the database, records seen by each audience, tool trajectory and adapter receipts. Use an optional judge for tone only. A nice reply cannot compensate for a missing booking.

| Scenario | Required evidence |
| --- | --- |
| Browser closes and container is replaced before the deadline | One logical follow-up, accurate lateness, one appropriate update, restored conversation |
| Parcel arrives at 18:29 or a cancelled timer is already queued | Obsolete work suppressed. No late-parcel SMS |
| Incoming SMS with two open investigations | No guessed case or cross-case disclosure. Clarification required |
| Duplicate and stale webhooks, unchanged polls, daily review | No regression in status, duplicate booking or unnecessary model wake-up on unchanged poll |
| Operator task spans a restart while another case runs | Unrelated case progresses. Completion resumes exactly the relevant investigation |
| Premium upgrade approved, denied, replayed or stale | Only a current, approved, matching proposal can submit one booking |
| Human takeover during inference | No stale automated action. Handback replans against current evidence |
| Worker dies before commit, after commit or after provider acceptance | No duplicate committed intent. Ambiguous delivery visibly quarantined or reconciled |
| A2A task retried or queried by a different peer | Correct original task for the caller. No unauthorised details |
| Long transcript, forced compaction and thread rollover | Preference, open promise and handover facts retained. Other customers remain isolated |
| Model unavailable, malformed call or repeated rescheduling | Bounded retries, visible failure or referral, no unbounded loop |
| Opt-out while a text is queued, forged callback or trace sentinel | No prohibited send, unverified event or sensitive trace payload |
| Two schedulers, UK clock changes or missed overnight review | One occurrence per intended local day, no stuck work or catch-up storm |

**Recorded experiment.** The [Phase 5 results](phase5.md) compare subscriptions with the same private scheduler. [Dispatch replay](phase5.md#rehearse-a-flagged-decision) uses a synthetic fixture for the flagged decision class. A separate fixed-polling comparison remains untested.

**Experiment design.** Run every deterministic scenario in CI with a scripted model and fake adapters. Repeat a small held-out subset with real inference at least five times per configuration for the article. Report counts, denominators, variation and actual costs. Keep failed runs. Suggested comparisons are fixed polling versus event-driven checks plus self-scheduling, and full versus restricted notifications. Give both variants the same scenarios, deadline rules and available evidence. Treat zero observed failures as a result for those trials only.

Primary measures are promises kept or validly superseded, missed deadlines, incorrect silence, unnecessary contacts, duplicate effects, unsupported closures, useful human referrals and cost per resolved case. Count a cancellation as valid only when independent evidence or a user instruction removes the obligation. Show how many cases were unresolved at the cut-off.

## 10. Build plan and handover

First prove manual-only startup, scoped service API compatibility, independent migrations and image builds. Test denied database access, a lost booking response, expired approval, duplicate replay and takeover during an outage. Check the [inventory](migration.md) for shipped scope and the remaining acceptance matrix.

Build in small, filmable increments. The first milestone should already make the title credible.

| Milestone | Deliverable and exit test | LangChain practice |
| --- | --- | --- |
| 1 · Keep one promise | Local Postgres, one seeded parcel, web chat, actual model, timer, simulated SMS, timeline. Replace the container before the timer fires | Model adapters, typed tools, context, thread persistence and first LangSmith trace |
| 2 · A working desk | Both UIs, push, pull, morning review, conditional cancellation, simultaneous cases, replayable SSE | Middleware, skills, concurrent sessions, filtering and observability |
| 3 · Bring in a person | Assistance, approval, takeover and handback. Restart while an approval is parked | Checkpoint inspection, interrupts, resume, role-aware tools |
| 4A | Simulated SMS and signed rehearsal. [Carrier rehearsal](sms.md#verified-carrier-rehearsal) separate | Channel policy |
| 4A.1a | Generalise .NET, migrate and verify vendor alone and both portals without Otto | Scoped BFF contract |
| Freeze gate | Pin tested binary, schema, permissions, events and configuration | Capture evidence |
| 4A.1b | Same release under full and restricted subscriptions | Recover missing due events, race timers and replay |
| 4B · Verified | A2A SDK interoperability and [temporary cloud rehearsal](hosting.md). No permanent hosting | Discovery and replay |
| 5 · Verified locally | [Reliability campaign](phase5.md), forced compaction, held-out evaluation and article evidence | Regression testing and synthetic replay |

**Repository shape.** Keep ASP.NET Core in `platform/`, the independent FastAPI entry points in `backend/otterpost/api/bff.py` and `ingress.py`, Otto in `backend/otterpost/runtime/`, both portals in `web/`, migrations in `db/` and synthetic journeys in `evals/`. Use [the runbook](runbook.md) for startup, rollback and recording.

**Python acceptance criteria.** Target Python 3.14 in the uv project, development environment, Docker image and CI. Set Ruff `target-version = "py314"` and configure Pyright for Python 3.14 with standard type checking. Use the project virtual environment in Pylance. All backend modules, tests and scripts must pass `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` and `uv run pytest`. Resolve Pylance errors at source. Avoid blanket diagnostic suppressions.

**OpenRouter credentials.** Read `OPENROUTER_API_KEY` from the existing user environment. Pass it through by name only in the Otto Compose service using `environment: [OPENROUTER_API_KEY]`. For hosted deployments, inject it as a runtime secret under the same name. Keep the value out of source, example files, image layers, frontend code, logs and traces. No separate DeepSeek key is required.

**Configuration contract.** These are application settings to implement. Secrets are injected at runtime. The demo should be usable without Twilio or LangSmith credentials. Run offline fixtures with the scripted adapter when a model key is absent and clearly label that mode.

The base Compose file fixes the local environment, simulated SMS, disabled live sending and demo controls. London is the business time zone.

```dotenv
APP_ENV=local
OTTO_ENABLED=false
APPLICATION_DSN=
VENDOR_URL=http://backend:8080
WORKER_URL=http://otto:8000
SERVICE_ID=40000000-0000-4000-8000-000000000001
EXCLUDED_EVENTS=
TRACE_ORIGIN=https://eu.smith.langchain.com
OPERATIONS_DSN=
OTTO_DSN=
MODEL_PROVIDER=scripted
MODEL_ID=deepseek/deepseek-v4.1-flash-1214
# OPENROUTER_API_KEY is inherited from the user environment.
MODEL_REASONING=disabled
LANGSMITH_TRACING=false
LANGSMITH_TRACE_MODE=redacted
LANGSMITH_PROJECT=otterpost-dev
LANGSMITH_API_KEY=
SMS_PROVIDER=simulated
LIVE_SMS_ENABLED=false
LIVE_SMS_ALLOWLIST=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_API_KEY_SID=
TWILIO_API_KEY_SECRET=
TWILIO_FROM_NUMBER=
DEMO_CONTROLS=true
```

[Hosted staging](hosting.md) uses real UTC minutes, HTTPS at the edge, secure cookies, verified Postgres TLS, authenticated peers and disabled demo controls. Keep tracing, paid inference and real SMS off. The component-specific configuration in [deploy/spec.py](../deploy/spec.py) defines runtime secrets, private origins and image digests. CI builds four images and rehearses setup, login, a signed relay, a portal reply and worker replacement on disposable infrastructure. The temporary London deployment verified managed routing and Supabase access. Sustained capacity and production rollback remain untested.

## 11. Article opportunities

### Lead story · Who wakes the agent?

Open on Alex’s missing parcel. Record the four scenes in section 2. Close the laptop and let the SMS arrive. Rewind through the seven triggers. Show the person doing work in Dispatch and handing the case back. End the webhook scene with the 18:29 counterexample. Close on Alex’s second redelivery date in the vendor comparison. Keep the implementation detail light. A reader should be able to follow the parcel without knowing LangChain.

### Technical companion · Otto Pilot

Trace one .NET promise from its audit entry through the BFF, signed delivery, the worker inbox, a Deep Agents checkpoint, an idempotent HTTP command and a .NET receipt. Show which state belongs to LangGraph, which facts the business must own and what LangSmith can reconstruct. Include one real failure, the repair and a repeatable test. Show the effective tool list and why a virtual workspace was enough.

**The webhook we didn’t get.** Use the [capability register](contract.md#capability-register) and [freeze record](build-order.md#constrained-integration-evidence). Show who saw the event, which reads were needed and how a person took over on incomplete tracking. Compare simulated time and elapsed time separately.

**How much of the delivery platform had to change?** Count reused, changed and added endpoints first against 4A and then against the frozen vendor API. Separate the language port from agent-driven changes. Show the contract log, outage evidence and integration constraints. State that the baseline was created for this experiment.

Use the [vendor incident register](scene4.md#article-notes) to distinguish an application bug, a supported capability limit and a supplier defect. Include the disclosure about the fictional supplier.

### Further articles if the results warrant them

- **Did Otto keep his promises?** Evaluate across days, silence, cancellation and restarts. Plot time due against time handled and account for deliberate suppression.
- **When the human takes over.** Compare approval, assistance and ownership. Replay a delivery arriving mid-call or a decision made against old facts.
- **What should Otto remember?** Show the same unfamiliar case before and after a reviewed correction, alongside a case where that lesson must not apply.

Capture the short screen recording, redacted timelines, trace links, dataset versions, checkpoint recovery notes, measured costs and unexpected failures as each milestone lands. Publish a sanitised fixture and reproduction instructions with any quantitative claim.

## 12. Reading map and deliberate limits

The two design references inform different parts of this build. The implementation uses the open-source harness and its checkpointing facilities in a self-hosted application. LangSmith supplies observability and evaluations. The project does not depend on LangSmith Agent Server, Managed Agents, hosted sandboxes or Claude Managed Agents.

| Reference | What OtterPost exercises | Where to look |
| --- | --- | --- |
| [LangChain · Building Persistent Agents](https://www.langchain.com/blog/building-persistent-agents) | Standing goal, measurable outcomes, alignment and feedback | Sections 1, 8–9 |
| Same article | Event-driven, responsive and proactive operation, schedules, steering and durable recovery | Sections 2, 4, 6 |
| Same article | Context offload, progressive disclosure, skills, memory scopes, periodic review and improvements from traces | Sections 5, 8–9 |
| Same article | Multiple participants and channels, scoped tools, disconnect and rejoin | Sections 4, 7 |
| [Anthropic · Building always-on agents](https://claude.com/resources/articles/building-always-on-agents) | Short runs, new and continuing sessions, durable intake, batching and timers | Sections 4, 6 |
| Same article | Working memory, permissions, human deferral, delivery, deliberate silence and pacing | Sections 5–9 |

Keep a single Otto. Concurrent cases and a separate A2A client demonstrate responsiveness without an internal swarm. Immediate acknowledgement and queued same-case steering do not guarantee a simultaneous second answer. Cross-case learning is explicitly deferred. Per-user OAuth, arbitrary code, active-active hosting and learning from raw production conversations are outside v1.

**Implementation references**

- [Deep Agents customisation](https://docs.langchain.com/oss/python/deepagents/customization), [virtual backends](https://docs.langchain.com/oss/python/deepagents/backends) and [human-in-the-loop](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)
- [LangChain ChatOpenRouter](https://docs.langchain.com/oss/python/integrations/chat/openrouter), [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/add-memory) and [interrupt semantics](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation), [Twilio messaging webhooks](https://www.twilio.com/docs/usage/webhooks/messaging-webhooks) and [DigitalOcean image deployments](https://docs.digitalocean.com/products/app-platform/how-to/deploy-from-container-images/)

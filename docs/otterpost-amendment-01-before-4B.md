# OtterPost amendment 01 · Generalise the vendor backend, then freeze it

**Revision 2 · 23 December 2026 · Coding agent instructions · After 4A, before 4B**

**This revision replaces the earlier instruction to freeze the 4A implementation as supplied.** Preserve 4A as the regression baseline. Remove the vendor’s dependencies on Otto, introduce a separately runnable FastAPI application layer, verify the generic .NET product and only then freeze it. Run the constrained integration exercise against that frozen build.

**Do this next.** Update the canonical specification and build order first. Then implement, migrate and test both parts of **4A.1** in the same assignment. Do not stop at a revised plan. Do not start 4B, deploy publicly, send real SMS or activate the separate **DO NOT START** memory project.

## 1. The engagement and the story

OtterPost is a fictional delivery company that licenses a parcel management product. The vendor owns the .NET backend, operational database and supported integration contracts. OtterPost owns its customer website, a new staff application called **OtterPost Dispatch**, its application API and Otto. The project can change both websites and everything on OtterPost’s side of the boundary.

> A customer reports a missing delivery. Can Otto investigate, make a promise, call on a dispatcher and keep the customer informed using only the interfaces the logistics vendor supports?

The existing customer website can gain chat, visible promises and SMS controls. Dispatch can be designed around people and Otto working together from the outset. Reuse the current React work. **No legacy website, before-and-after UI, replica vendor portal or pre-Otto UI walkthrough is required.** Demonstrate operational continuity by stopping the worker while the same screens stay open.

The article must distinguish the scenario from the build history. We created the vendor simulation alongside Otto. We then generalised it and froze a specific version. Only changes after that point count as changes during the constrained exercise. Publish the preparation work as well as the post-freeze result. Do not claim a real customer or an unmodified system from day one.

## 2. Protect the current implementation

Read repository instructions, current spec, `build-order.md`, `contract.md`, `migration.md`, `sms.md`, README, migrations and tests. Locate the canonical documents rather than adding duplicates named after uploaded copies. Preserve worktrees, unrelated edits and verified behaviour. Check what has already landed if work started against revision 1.

The inspected checkout was `codex/runtime` at `cee9e0d` with the 4A verification commit `61da0bd`. Confirm the actual starting revision and local differences. The supplied build order records 22 platform routes and schema 11. Capture the current contracts, relevant browser payloads, timeline behaviour, event samples, containers and baseline test results. **These are comparison points, not the final vendor contract.**

| Stage | Required status |
| --- | --- |
| 3A and 3B | Preserve assistance, approvals, handback, disputes, overdue work, ratings and recovery |
| 4A | Integrated. Keep simulated two-way SMS and signed offline rehearsals. Real carrier check remains pending and separate |
| 4A.1a | Revise documentation, separate responsibilities, migrate state, generalise the vendor and prove it works independently |
| Freeze gate | Capture and test the clean vendor release. Do not freeze the coupled 4A product |
| 4A.1b | Integrate through the restricted contract, exercise missing notifications, prove isolation and capture evidence |
| 4B | Unstarted. Retain A2A SDK interoperability and hosted deployment as subsequent work |
| 5 and deferred work | Retain compaction, reliability tests, held-out evaluation and article evidence. Dreaming, learning from other cases and the Knowledge UI require separate explicit release |

## 3. Revise the spec and build order before implementation

Update the actual instructions, diagrams, ownership tables, demo, tests and configuration examples. Preserve dated results rather than retroactively describing the new architecture as shipped.

| Where | Required edit |
| --- | --- |
| Spec sections 1–2 and 11 | Adopt the engagement above. Use the recording plan in section 10. Drop the requirement to show any old UI |
| Sections 3–4 | Introduce three runtime roles and three data owners. Show browser, webhook, command, callback and trace paths. Replace “manual operation without Python” with “manual operation without Otto or inference” |
| Sections 5–6 | Name the authoritative owner of each capability, API, job, effect and receipt. Move Otto-specific behaviour out of .NET. Document local transactions and recovery across services |
| Section 7 | Both sites are editable. Define the public FastAPI boundary, staff review, note visibility, takeover, consent, SMS release and the operator-only activity view |
| Sections 8–9 and 12 | Keep case records, private notes, feedback and traces distinct from the separately deferred learning feature |
| Section 10, build order and parallel work table | Insert 4A.1a, the freeze gate and 4A.1b before 4B. Update service names, credentials, readiness, migration ownership, test projects and worktree dependencies |
| Contract log, migration inventory, README and SMS runbook | Record old-to-new routes, pre-freeze cleanup, post-freeze constraints, upgrade and rollback, one-command local startup, failure rehearsals and outstanding checks |

## 4. Target architecture

```mermaid
flowchart TD
    C["Customer website"] --> B["FastAPI application API / BFF"]
    D["OtterPost Dispatch"] --> B
    B --> A[("Application data")]
    B -->|"Business API"| V["Generic .NET logistics API"]
    V --> P[("Operational data")]
    V -->|"Generic notifications"| B
    B -->|"Durable events"| O["Otto worker"]
    O -->|"Scoped commands and reads"| B
    O --> T[("Agent state")]
    V <--> X["Courier and SMS integrations"]
    O --> L["LangSmith"]
```

**Use FastAPI for the backend for frontend (BFF).** Provide a dedicated ASGI entry point, process, health checks, configuration and container. A common Python project, typed client package, lockfile or base image is fine. Keep deployment lifecycles independent. The web bundle may be served by the BFF or a same-origin static host. No extra gateway or broker is required.

| Runtime | Owns | Must keep working when another component stops |
| --- | --- | --- |
| Generic vendor product · ASP.NET Core 10 | Operational records, generic customer/staff/service identities and permissions, assignment, tracking, tasks, due commitments, notes, decisions, bookings, consent, delivery receipts, audit, supported webhooks | Core business operations via documented API without the BFF, Otto, LangSmith or model credentials |
| OtterPost application · FastAPI | Browser sessions, identity mapping, portal projections and SSE, delegation to Otto, pause controls, webhook translation, durable event relay, decision/receipt correlation, feedback, trace links and demo orchestration | Both websites and manual operations without the agent process or AI credentials |
| Otto · Python | LangChain, Deep Agents, private schedules, worker inbox and leases, tool journal, case threads, checkpoints, scoped private notes, model adapters, LangSmith and evals | Recovers from downtime through durable state. Never relies on a live browser |

**Runtime wiring.** Keep one public browser origin. Both React experiences call the BFF. The worker uses a separate authenticated internal API on the BFF, backed by the same typed vendor adapter. No worker access to browser sessions or arbitrary proxy routes. Never bypass the BFF’s delegation controls with a second direct vendor write path. Reuse the existing FastAPI ingress for the worker’s internal events if useful.

The existing `backend/otterpost/api/ingress.py` lifespan opens the planner and starts workers. Do not bolt the portal routes onto that lifespan. Starting the BFF must never instantiate `AgentSettings`, require checkpoints, launch inference workers or require `OPENROUTER_API_KEY`. A small independent relay can run with the BFF. Retain startup and readiness for the worker as a separate role.

## 5. Phase 4A.1a · Remove coupling at its source

Inspect each area against the working tree. The locations below are known examples from the 4A checkout. Find corresponding dependencies in tests, seed data, migrations, job filters, public DTOs, deployment and documentation. Avoid renaming “Otto” to “automation” while preserving a dedicated Otto branch.

| Current coupling | Generic vendor capability | Application or worker responsibility |
| --- | --- | --- |
| `db/migrations/002_access.sql` restricts owner to `otto` or `operator`. Later migrations change the default | Assignment to an ordinary principal or work queue, with a version and auditable changes | Map a provisioned service account to Otto by configuration. Show Otto’s name and availability in the portals |
| `platform/Integration.cs` constructs a fixed Otto actor and filters eligible cases by name | Authenticate the requesting principal. Expose assigned records through generic queries with permitted fields and pagination | Resolve the delegation, refresh the case, minimise context and construct planner inputs |
| `platform/Desk.cs` branches on `OTTO_ENABLED`. `Actions.cs`, `Jobs.cs` and `Assistance.cs` contain named-role checks | General permissions, assignment/version checks and revocable service authority at execution time | Own enablement, workflow routing, pause/resume, explicit handback, availability and failure messaging |
| `GET /api/v1/cases` and detail return Otto-specific projections and planner hints | Document reusable case, evidence, slot and permission APIs available to other authorised clients | Build Otto’s allowed tool list, compact history, redaction and planner-specific view from these facts |
| `POST /api/v1/cases/{reference}/actions` combines business work, internal agent commands and event handling | Keep valid business operations with actor-scoped idempotency, version checks and durable receipts | Move model reviews, failure handling, worker acknowledgements and restricted action mapping out of the vendor |
| Fixed `http://otto:8000/`, worker event acknowledgements and hardcoded consumer | Generic configurable authenticated webhook subscriptions, delivery log and retries per subscriber | Subscribe the BFF, normalise events, correlate cases and forward authorised work to the durable worker inbox |
| `timeline.trace_id`, `commitments.trace_id`, trace redirects and trace-bearing SMS events | Ordinary audit, stable actor, operation and receipt references. Vendor telemetry may carry standard correlation IDs | Maintain the mapping from decision to vendor receipt to LangSmith trace. Staff-only trace access in the BFF |
| `decision_feedback` and `operator.feedback` in `FollowThrough.cs` | No concept of model ratings or LangSmith | Application-owned private ratings, review eligibility and best-effort metadata-only feedback export |
| `Program.cs` serves the websites and `Sessions.cs` exposes browser-specific behaviour | Vendor API and ordinary authentication/authorisation only | Own public login, sessions, customer and Dispatch routes, user-facing errors, SSE and both React applications |
| Simulator controls, branded responses and agent-specific workflow text | Generic receipts and actual business state | Compose customer messaging and demo controls on the application side. Keep fixture-only controls out of the published vendor API |

**Generalisation test.** Provision a second service account with a different display name and limited permissions using normal configuration. It must be able to read its own assigned cases, create a permitted task and consume its own generic notifications without impersonating Otto, supplying a trace ID or knowing an agent event format. Deny access to another account’s cases and to approval outside its permissions.

### Keep business safeguards in the vendor

- A dispatcher and an authorised service use the same business operations. Generic policy still determines whether a promised check, booking, premium approval, escalation, dispute or customer message is valid. The BFF can further restrict access. It cannot grant rights that the vendor denied.
- Preserve generic conditional follow-ups because staff already use them. The vendor remains the single authority for the public deadline and its status. Otto chooses when to check. Python owns private follow-ups, the London review and recovery checks.
- Keep the working courier and SMS adapters, inbound verification, generic opt-out, notification outbox, one-time staff authorisation, segment accounting and receipt reconciliation under one operational owner. Move branding, agent correlation, filming controls and UI prompts to the BFF. A receipt must be usable without an Otto trace. Do not create a second sender.
- Do not move durable side-effect checks into a UI. On takeover, revoke or supersede the relevant generic assignment before further automated writes. For pause, use a vendor-supported principal or grant suspension with a version that invalidates queued work. Recheck at dispatch. A BFF flag alone cannot stop a previously accepted message or booking.
- The vendor can accept a configurable service account whose display name happens to be Otto. The business rules, contract and schema must work when that account is absent. Preserve truthful historic actor names and audit entries.

### Application contracts, identities and offline operation

Preserve public browser paths and response shapes at the BFF where practical to minimise UI churn. Update callers and tests together where contracts change. Document each route’s caller, authority, upstream operation and failure behaviour.

- **Customer and Dispatch.** Keep the existing login, own-parcel, staff queue, operator action, feedback, trace and event-stream flows working. Reuse the current frontend. The customer sees confirmed facts and commitments. Dispatch can show agent status, why a task was referred, what is pending and the original decision that led to a review.
- **Identity.** Give browsers secure sessions and CSRF protection for mutations. Exchange or delegate the signed-in user’s authority through a supported vendor mechanism. Bind tenant, principal and resource on the server. Never run every browser request as one privileged account. Reject actor IDs supplied by the browser, model or peer as authority. Keep staff, customer, integration and worker credentials distinct.
- **Service commands.** The worker supplies a stable logical command ID, resource reference and expected version. The BFF verifies assignment, pause state, capabilities and generation, then uses a scoped vendor identity. Record the mapping to the upstream idempotency key before submission. A lost HTTP response must reconcile against the original receipt. Do not generate a new key on each hop.
- **Events.** Verify vendor notification authenticity, persist and deduplicate before acknowledging. Write the application event and relay intent atomically. Retry forwarding with stable IDs until the worker commits its inbox entry. Keep browser updates independent of worker acknowledgements. Reload current facts before acting on delayed work. Treat the vendor’s assignment as authoritative when application state lags.
- **Ratings and traces.** Preserve 3B’s one rating per eligible decision, including closed cases. Accept a private staff comment, store it only in the application layer and keep it out of planner context. Send only trace reference, rating and a stable feedback receipt for the existing export. A rating cannot alter case authority. Authorise trace navigation against the case and construct links from trusted host configuration. Avoid a live worker dependency to view decision history.
- **Manual operation.** When the worker stops, show accurate availability and keep login, tracking, task queue, staff replies, staff notes, follow-ups, cancellation, takeover, dispute and reconciliation usable. A dispatcher can take over an existing case. No stale job may reclaim it on restart. With automation disabled, route new work to people. Simulate loss of the vendor separately. Display unavailable or pending state rather than claiming a successful write.
- **Real-time UI.** Merge authorised business facts and application activity into a resumable SSE view with stable cursors. Reconnect must not start inference. Private findings and feedback must never reach the customer stream. Do not let an agent outage stall the browser’s HTTP response.

### Operational notes belong in this correction

Implement a conventional notes capability **before the vendor freeze**. The current `/api/dispatch/parcels/{reference}/notes` records a private operator timeline entry. Keep existing entries staff-only. Never reinterpret them as shared notes. Do not overload `review`, feedback, customer chat or assistance tasks to store them.

| Scope | Owner and access |
| --- | --- |
| Customer, delivery or investigation · shared internally | Generic vendor read and append operations for authorised staff and service principals. Staff see the actual author, including Otto, through Dispatch |
| Staff-only | Vendor enforces staff-only visibility on every query and event. Exclude from service responses, notes summaries, model calls and traces |
| Otto-only | Agent-owned durable notes for later runs. Separate from temporary checkpoint scratch space. No agent-specific visibility flag in the vendor |

Use stable opaque references and verify case access, subject and relationship on each read and write. Default to case scope. Permit customer-level reuse only with an authorised link to that customer. Revalidate after a transfer or thread rollover. Never match by name, phone or address. Store author, source case, timestamps, evidence reference, whether the text is reported or verified, optional expiry and supersession. Corrections append history. Keep notes out of customer and peer projections.

For example, a verified Mill Lane entrance instruction may be attached to this delivery. A dispatcher can correct it. Otto can use the correction on a later run, but cannot convert it into permanent consent or apply it to a different customer. Show this on screen. No cross-customer generalisation.

### Storage, migration and rollback

Use the existing Postgres instance if convenient. Separate the **vendor**, **application** and **agent** schemas, runtime logins, migration histories and secrets. Keep the current operational schema name where practical. The application role has no access to vendor or agent tables. The worker owns its inbox and checkpoints. No runtime joins, ORM navigation or database foreign keys across owners. Use opaque IDs and supported HTTP contracts.

1. Inventory migration ownership, including the historical split in `008_platform.sql`, feedback in 009 and SMS in 010–011. Preserve applied migrations. Add forward migrations and an independent install path for a clean vendor database. Do not rewrite migration history to conceal prior integration.
2. Build a dry-run transfer for existing identities, ownership, assignments, timeline/decision links, private ratings, trace mappings, commitments, tasks, receipts and outstanding events. A one-time restricted migration tool may export/import across stores. Runtime services cannot. Rehearse with populated disposable copies, preserve IDs and confidentiality, and verify counts and referential mappings.
3. Replace worker-event-specific vendor fields with generic references. Keep original operational history, including historical display text. Verify access to old trace links and ratings without depending on removed columns. Do not drop the old source until the new owner has been reconciled and a rollback is available.
4. Stop old writers during cutover. Drain or reconcile outstanding sends, bookings and unacknowledged events. Switch one owner at a time. Backfill stable command IDs, obsolete old leases and ensure neither delivery path can dispatch twice. Retain pending approvals, STOP, spent segments, armed or consumed releases and provider deduplication evidence.
5. Split readiness checks so each service validates its own schema and dependencies. A new install of the generic vendor must not create an `otto` schema, seed a required Otto account, load planner secrets or wait for another service. Preserve an upgrade route from schema 11. Verify older supported upgrade fixtures through the cutover.
6. Document rollback before removing obsolete writers. A rollback must fence new writers and reconcile real-world effects. Never restore an old database snapshot over newer receipts or retry uncertain submissions.

## 6. Freeze gate · Only after generalisation

Capture two comparisons. **4A → generic release** records every vendor change made to prepare the exercise. **Generic release → constrained integration** records every subsequent exception. Include changes to operations, permissions, fields, event payloads, configuration and schema, not just endpoint counts.

Before freezing, obtain the following evidence:

- Build and start the vendor alone with ordinary service and staff fixtures. Verify permissions, notes, tasks, bookings, notifications and audit without the BFF or Otto. Automated HTTP checks suffice. There is no need to build an independent vendor website.
- Inspect current vendor code, effective schema, API descriptions, configuration, outbound traffic and deployment dependencies. No hardcoded Otto identity, role, callback host, LangSmith concept, agent feedback table, planner hint or agent-enabled switch remains. Historical migrations and preserved audit text are allowed. Document exceptions rather than hiding strings.
- Start vendor plus FastAPI BFF with the worker absent, agent database inaccessible and no OpenRouter or LangSmith credentials. Prove both portals work. Start the worker separately and rehearse an assigned case, takeover, approval, opt-out, disputed delivery and recovery.
- Prove the generic principal test and populated upgrade. Record the vendor commit, image digest or reproducible image identity, contract snapshot, event samples, permissions and configuration manifest. Keep web assets out of the vendor image.

**At this point freeze the vendor binary, database schema and public contracts. The customer website, Dispatch, FastAPI BFF and Otto remain editable.** Use supported configuration for accounts and webhook subscriptions. Do not add vendor fields, routes, privileged SQL, mock-only bypasses or hidden admin capabilities during 4A.1b. Record any unavoidable enhancement as a separate vendor request with justification and impact. Never silently reset the baseline.

## 7. Phase 4A.1b · Prove the constraint is real

Build a capability register from the frozen release. Record each operation or notification, required identity, visible fields, supported guarantees, actual test evidence, fallback and limitation. Identify what a different vendor would need to support for the same result.

Use the same integration code in a full-contract regression and a restricted exercise. Enforce the restricted subscription outside the vendor through supported configuration or an external test transport. Demonstrate a missing notification without modifying the frozen image. Record the simulated constraint honestly.

### The webhook we didn’t get

1. Withhold the generic follow-up-due notification from the OtterPost application. Confirm the vendor still fires its staff-visible commitment. The omitted notification must never enter the BFF inbox or worker. If filtering in the test transport, absorb it without generating a retry storm. Never use its contents to trigger recovery.
2. On confirmation of the original 18:30 promise, have Otto record a private check keyed by workspace, case, obligation and generation. Recover a crash between vendor commit and local save by replaying the stable command and receipt through the BFF. Use the existing application clock abstraction for the rehearsal. Do not create a second public promise.
3. Replace the worker. At the deadline the private scheduler checks the current assigned state via the BFF. Only fresh, eligible obligations may enter the existing decision path. Respect assignment, supersession, current tracking, disputes, consent and approved channels. If a read fails, treat the state as unknown, retry within limits and surface unresolved work.
4. On an outstanding parcel, show exactly one appropriate simulated update and its receipt. On a second take record delivery at 18:29. No stale text. Repeat with a takeover and a stale notification. Race a timer against a delayed event under two workers and prove one logical effect. Deduplicate by business obligation, not only event ID.
5. If the vendor cannot support an action safely, show a genuine manual fallback and preserve the limitation. Do not invent an approval, fabricate evidence, bypass the vendor or rely on a local journal as proof an external operation succeeded.

Keep the other wake-up sources intact, including interactive chat, developer cron, self-scheduling, courier push and pull, human completion and the existing peer fixture. Record which system actually receives each event. A vendor tracking poll and an Otto reconciliation check are different activities.

## 8. Verification and safeguards

Use disposable Compose projects, isolated ports, synthetic identities and provider doubles. Keep the .NET product, BFF and worker independently buildable and restartable. Preserve separate roles for existing partner and peer fixtures. A worker restart must not restart the portals.

| Drill | Required result |
| --- | --- |
| Independent vendor | A new account and webhook subscriber work without recompiling .NET. No calls to named Otto hosts |
| Worker absent | Customer and Dispatch journeys work via FastAPI. No agent dependencies in BFF readiness or manual code paths |
| Boundary failure | Stop the BFF after vendor commit and before its response. Restart and reconcile the receipt. No duplicate booking, note, promise or SMS |
| Authority | Test staff-only notes, another customer, limited service account, takeover during inference, invalid approval, stale controls and a body attempting to spoof an operator |
| Events | Signed intake, duplicate events, out-of-order messages, missing webhook, failed relay, stale assignment, delayed receipts and SSE reconnect |
| 3A and 3B | Assistance, rejection, approval, late finding, overdue escalation, disputed proof, private ratings and trace navigation remain correct |
| 4A | Ambiguous SMS reply, signed callback, STOP, duplicate SID, staff-only one-shot release and uncertain submission all retain their guarantees |
| Storage | Cross-role SQL denied, populated upgrade, pending work retained, rollback rehearsed and historical audit intact |
| Freeze | Use identical vendor release for both integration profiles. Show the post-freeze contract diff and any explicit exceptions |

Retain 4A’s signed webhook verification, TwiML acknowledgement, single enrolled destination, masked contacts, one-use operator release, real UTC spend limits, provider deduplication and callback reconciliation. An SMS receipt does not prove parcel delivery. An ambiguous submission must never be automatically resent. Clock advances, replay, Otto and the BFF scheduler cannot authorise live SMS.

Run .NET tests and build, the Python 3.14 suites with uv, Ruff, Pyright and pytest, TypeScript and production builds, browser tests, contract and upgrade rehearsals. Adapt the existing `evals/test_recording.py`, `evals/test_dispatch.py`, `evals/test_twilio.py` and portal journeys to the new entry points. Test real HTTP across the runtime boundaries. Keep all historical scenarios or document a specific replacement with equivalent assertions.

The supplied 4A results were 52 .NET tests, 92 offline Python tests, 22 recording scenarios, three Dispatch scenarios, two simulated SMS scenarios, a signed rehearsal and eight browser journeys. Record fresh results and skips. Preserve existing OpenRouter and Deep Agents configuration in the worker. Do not require paid inference, carrier activity or external telemetry for the deterministic checks.

## 9. Delivery sequence and project ownership

- **Integration owner** captures baseline, revises docs, controls the shared contracts, migration transfer, Compose, failure drills and freeze evidence.
- **Vendor owner** generalises .NET, adds generic note visibility, removes client-specific assumptions and verifies independent operation. After the freeze, work on contract tests and documentation only.
- **Application and agent owner** separates the BFF entry point and worker, moves feedback and trace ownership, adapts HTTP clients, implements recovery and verifies isolation.
- **Web owner** keeps the two existing React experiences, changes their API origin and adds Otto-aware status, note visibility and fallback states. No parallel legacy views.

Follow existing repo practices for sequencing work. Give one owner to each contract, migration and external effect. Document public and private URLs, which component owns each credential, local startup with and without the worker, simulator and recording commands, rollout and rollback. Keep hosted deployment and A2A SDK discovery for 4B.

## 10. Demo, article and final report

1. **Where’s my parcel?** Open on Alex’s current customer page. Otto commits to the check. Close the tab. Replace the worker. Show the text and reply, a depot exception, the dispatcher’s finding and a confirmed booking.
2. **What happens when Otto goes away?** Leave the same Dispatch page open, stop the worker and let a person take over and continue. Restart Otto. Show that the agent honours ownership and does not repeat the human action.
3. **The webhook we didn’t get.** Show the restricted subscription, the private timer, fresh vendor read and result. Repeat with delivery at 18:29. Include one shared delivery note that both Otto and a dispatcher can use and one staff-only note that Otto cannot see.

Keep **Who wakes the agent?** as the accessible story. Use **Otto Pilot** to follow one promise through the BFF, vendor API, worker and receipts. Separate user-facing behaviour from what each system can actually observe. Measure additional reads, detection delay, avoided duplicate actions, handoffs and unsupported capabilities. State what was simulated and when the freeze occurred.

**Return to Spencer** the revised spec and plan, responsibility and contract diffs, migration and rollback evidence, frozen vendor identifier, capability register, test results, unresolved limitations and commands to reproduce all three scenes. Confirm which components still depend on the worker, whether there were post-freeze vendor changes and what remains pending. Leave 4B unstarted and the deferred learning brief untouched.

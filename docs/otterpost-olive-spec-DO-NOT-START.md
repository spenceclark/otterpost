# Olive calls the depot

**OtterPost · Implementation brief for Claude · 26 December 2026**  
**Scope** — A second agent, asynchronous A2A delegation, live two-way telephone calls and a hosted Twilio Voice AI Hackathon demo. This is a standalone extension to the rebuilt Otto. The memory project stays on hold.

## 1. The job

Three months into the fictional rollout, OtterPost asks the team back. Customers can go out and get on with their day. Dispatch still spends time phoning courier depots for information the tracking API cannot supply. Can Otto give those enquiries to a colleague who can make the call, handle a return call and report back?

Build **Olive**, OtterPost’s telephone enquiries agent. Give her a question to resolve, the facts she may share, a trusted route to a depot and a deadline. She owns the enquiry across calls. Otto owns the customer relationship. Dispatch remains available throughout. Treat this as the premise for the article. Any claims about measured production outcomes would need separate evidence.

**The defining test** is that a depot employee can say they’ll ring back, hang up, call back after a service restart and supply the answer in their own words. Two telephone calls belong to one A2A task. The result wakes Otto on the original case. A later recording notification does nothing to the customer conversation.

### Start here

1. Inspect the actual checkout and any local changes. Follow `CLAUDE.md`, `AGENTS.md` and especially `docs/otto.md`. Read `docs/contract.md`, `docs/runbook.md`, `docs/sms.md` and `docs/hosting.md`. Reference snapshot [61d6aab](https://github.com/spenceclark/otterpost/tree/61d6aabe2a2a0a842b0bf2faf20804155f88cea6) is for reference only. Reconcile newer work before editing.
2. Write a short implementation plan against the checkout. Identify where delegation is committed, where the result becomes a wake reason, how a judge is isolated and what survives a crash. Update the agent contract narrowly with the new capability, event and protected effects. Preserve existing guardrails and historical results.
3. Build and verify the slices in §10. Deliver working code, migrations, deployment configuration, tests, transcripts and operator instructions. Keep unproven claims and prerequisites explicit. Do not register, submit, choose a licence on Spencer’s behalf, publish private evidence or call anyone without a specifically enabled and authorised test.

### Engineering constraints

- Preserve `platform/`, `vendor/`, `db/vendor/` and `db/migrations/` exactly. No new supplier API, column or Otto/Olive concept in .NET Logistics. Use existing vendor contracts and application-owned persistence. Leave `docs/otterpost-memory-DO-NOT-START.md` alone. No dependency on learning or a later article.
- Use the current repo by default, with a separately runnable Olive service, Docker image, own process, credentials and PostgreSQL schema/role. No shared mutable tables between agents. Reuse Python 3.14, uv, Pydantic, FastAPI, LangChain, Ruff, Pyright/Pylance, React/TypeScript and existing telemetry conventions. Keep Otto’s Deep Agents loop. Olive can use a lean streaming LangChain tool loop to meet voice latency.
- Default Olive to the repo’s configured DeepSeek via OpenRouter (`OPENROUTER_API_KEY`, current default `deepseek/deepseek-v4.1-flash-1214`). Allow independent voice model, provider, streaming and reasoning settings. Benchmark before changing defaults. No silent provider change or local Ollama. Check the live model ID and streaming/tool support in preflight. Keep scripted models explicitly labelled for offline tests only.
- Continue to support the existing demo with Olive disabled, with no voice credentials, spend, new outbound traffic or change in Otto’s normal behaviour. Separate simulated calls, live voice, recording, inference and SMS switches. Existing SMS permission does not enable voice.
- Never implement a scenario router, regex intent checks, required phrases, canned agent dialogue, fixed tool order or a model whose only job is to paraphrase a workflow. Code enforces effects, deadlines, routing and authority. The models choose the work and the words. Fixed telephony notices, keypad instructions and honestly labelled service errors are the exceptions. Keep example names, timings, parcel IDs and outcomes out of runtime decision logic and prompts.

## 2. Boundaries and implementation map

| Owner | Responsibility | Excluded authority |
|---|---|---|
| Otto | Choose whether to delegate, ask Dispatch, wait or respond. Interpret Olive’s evidence against the latest case. Manage promises and customer wording. | Dialling arbitrary numbers or waiting on an open call inside a turn |
| Application / BFF | Case ownership, authorised contact route, deadlines, delegation outbox, A2A client and receiver, customer channels, judge sessions | Inventing the next support action or rewriting an agent’s reply |
| Olive | Plan the enquiry, conduct and resume calls, clarify, record evidence, report uncertainty and return a result | Sending customer messages, changing delivery instructions, booking, paying, promising on Otto’s behalf or reading the case database |
| Twilio | Programmable Voice, ConversationRelay speech recognition and synthesis, call lifecycle and optional recording | Deciding what the depot meant or closing the case |
| Dispatch | Review evidence, take over, cancel outstanding work and handle exceptions | Inheriting an unexplained transcript with no question or status |

Start with these integration points, checking names against HEAD.

- `backend/otterpost/agent/otto.py` and `agent/skills/` for tools, scoped case context and an event skill. Give general guidance on evidence and uncertainty. Do not select a skill by matching customer text.
- `backend/otterpost/domain/case.py` and `domain/events.py` for proposed actions, replay, projections, wake reasons, cancellation and deadlines. `api/cases.py` and `api/queues.py` for transactional persistence, leases and the existing sweep. Inspect actual transaction boundaries before adding a worker.
- `api/bff.py`, `api/portal.py`, `web/src/Dispatch*.tsx` and the existing change feed for staff visibility. Add a restricted judge view. Keep the voice connection out of Otto’s turn endpoint.
- Follow the application’s database provisioning and upgrade pattern. Add owned migration and rollback scripts outside frozen paths. Read old case documents with sensible empty defaults. No reset of a shared or existing demonstration database.
- Keep Olive’s A2A server, voice adapter, task repository and model loop modular. Share versioned wire schemas and fixtures rather than importing Otto’s internals. A process boundary and independently replaceable service matter more than separate repositories.

## 3. One task, two calls

The following is a test fixture. An immediate answer, a partial answer, a refusal, a correction, a missed call or a different legitimate agent decision must also work.

| Moment | Observable behaviour |
|---|---|
| Customer asks whether the parcel can arrive before they leave | Otto examines current information and decides whether outside help is useful. A depot enquiry is one possible tool. |
| Otto delegates | The application saves a request and outbox entry alongside Otto’s other actions. Olive accepts an A2A task. Otto releases the turn and remains available to other events. |
| Outbound call A | Olive identifies herself, establishes permission and asks the depot. The employee needs to contact the driver and offers to ring back. |
| First hang-up | Olive records the agreement and time limit durably. Her task is still working. Dispatch sees “Waiting for depot callback”. No conversation socket, worker lease or sleeping coroutine holds this state. |
| Inbound call B | A new Twilio call is securely matched to the pending enquiry. Olive knows what was asked, what was said and what remains unknown. She can clarify an unexpected answer. |
| Evidence arrives | Olive finishes her task and publishes the result. The application accepts it once and wakes Otto if he still owns a relevant case. |
| Customer outcome | Otto checks what changed in the meantime and chooses the next action. Show any resulting text, follow-up, handover or decision to stay quiet, with its trace. |

**Three independent lifetimes** — A call can end while the enquiry is still open. The enquiry can finish while the case stays open. A customer deadline can arrive during either call. Do not conflate them.

## 4. Otto and the A2A contract

Use a real [A2A 1.0](https://a2a-protocol.org/latest/specification/) client and server over authenticated HTTPS, with one advertised standard binding. Prefer the official Python SDK where compatible. Pin working versions and verify the wire format with an independent client. If a library lacks a feature, implement the small missing standard binding and test it. Do not relabel a proprietary REST callback as A2A.

### Delegation

1. Expose a general tool such as `ask_depot(question, useful_until, earliest_contact?, …)`. Provide a way to inspect and cancel an enquiry. The model supplies the business objective and relevant timing. The server resolves the case, depot, verified destination, permitted facts and limits. Use an opaque scoped route handle. Phone numbers, credentials and callback URLs are never model arguments.
2. Apply the existing replay, ownership and version checks. Validate contact windows, budget, deadline and duplicate open work. Give the model a useful refusal if needed. A successful tool result means queued, never that a human answered. Allow an enquiry to coexist with a customer promise. No call or A2A send during speculative model execution, replay or a database transaction.
3. After commit, a leased outbox worker discovers Olive’s Agent Card at `/.well-known/agent-card.json` on the configured origin. Advertise a depot-enquiry skill, supported interfaces, authentication and push capability. Pin trusted origins, forbid arbitrary redirects and restrict notifications to the preconfigured receiver.
4. Send a structured data part with a stable message ID, one application delegation ID and a versioned schema. For 1.0 use `A2A-Version: 1.0`, `SendMessage` with `configuration.returnImmediately=true` and `taskPushNotificationConfig` for the trusted receiver. Leave its task ID empty on creation. Store Olive’s returned task ID and context ID. Do not assume that a protocol message ID alone guarantees deduplication.
5. Olive atomically registers the authenticated client plus delegation ID, payload digest, task and first work item before accepting. A duplicate with the same content returns the existing task. A conflicting reuse is rejected. This also covers losing the first HTTP response after Olive has started work.

### Data exchanged

Use typed, versioned Pydantic contracts. The following fields describe the application payload within A2A. Preserve the standard envelopes.

| Object | Required content |
|---|---|
| Enquiry | Schema version, opaque delegation ID and scoped route, objective, minimum permitted parcel facts with source/time, disclosure and action limits, contact window, useful-until instant, local time zone and optional customer deadline |
| Progress | Task and delegation correlation, monotonic domain revision, stage, timestamp, expected callback time if agreed, next expiry and whether input is needed |
| Result artifact | Outcome, facts with speaker/source, observation time, certainty and supporting turn IDs, unresolved questions, corrections, proposed callback or action if any, scoped transcript reference and available recording metadata |
| Case projection | Original question, current status, evidence and outstanding uncertainty, times, current owner, links for authorised staff and last applied revision |

Minimise the payload. Do not send full chat history, staff notes, a customer phone number or credentials. Treat free text, transcripts and tool results from outside the trust boundary as untrusted evidence. Distinguish an estimate, a request, a commitment and a confirmed fact. Report what someone said separately from Olive’s interpretation. Keep sensitive recordings out of A2A messages and model traces.

### Progress, delivery and results

- Use standard submitted/working states, with internal stages for dialling, speaking, awaiting an inbound call and finalising. Keep a task working while the depot owes a callback. Reserve input-required for a genuine question to the A2A client, such as an additional permitted fact. If supported, resume on the same task/context. Otherwise return an explicit unresolved outcome. Do not keep a human on hold indefinitely.
- Use terminal completion plus a business outcome for an answered, partial, declined, unreachable or expired enquiry. Use failed for a technical failure, rejected for a refused task and canceled for an accepted cancellation. A completed task does not imply successful delivery. A new enquiry after terminal closure gets a fresh task ID.
- Emit authenticated A2A push updates through Olive’s durable outbox. Persist before acknowledging. Accept valid standard payloads, including progress and artifact events. Verify identity, correlation, revision and event identity. Reconcile with `GetTask` after gaps, an early push before mapping, lost notifications, missing artifacts or after restart. Use bounded backoff and persist cursors. Never lose a result because the first notification arrived too early.
- Feed ordinary progress to the UI only. On a material result, failure, relevant deadline or actionable input request, atomically update the case and enqueue **one** normal wake reason from Olive. Push and poll share the same deduplication path. Multiple events may coalesce into one Otto turn. Repeated webhooks, audio readiness and intermediate speech cannot independently trigger replies.
- Re-read ownership and case state before applying the result and again before committing Otto’s effects. A human takeover, changed customer request, newer scan, resolved case or expired delegation can supersede the original work. Send `CancelTask` when appropriate, revoke contact permission and stop pending calls. Keep late evidence visible to authorised staff with provenance. Never revive a closed task or send a stale update.
- Preserve Otto’s existing promise machinery including `keeps_follow_ups`. An early answer can let Otto fulfil a promise early. Neither an A2A completion nor a call ending automatically keeps it. If a deadline comes first, the existing wake-up still runs. Preserve SMS consent, STOP and fallback rules.

## 5. The live call

Use a dedicated voice-capable Twilio number with inbound and outbound calling, Programmable Voice and **ConversationRelay**. Keep the existing SMS number and webhooks intact. Twilio takes care of speech recognition and synthesis. Olive owns the dialogue, tool calls and enquiry state. A post-call transcription job alone cannot conduct this conversation.

### Connect safely

1. Resolve an approved depot alias from server configuration or a verified judge route. Use only that destination and a controlled Twilio caller ID. No free-form dial tool, user-supplied redirect, arbitrary SIP target, chargeable transfer or redial to a number spoken during the call.
2. Check authorisation, task freshness, time window, destination, attempt limit and remaining spend immediately before dialling. Persist a unique attempt and reserve capacity first. Use the Calls API with explicit ring and call limits, TwiML URL and call progress callbacks. Correlate by an opaque attempt token and CallSid. If the request outcome is unknown, reconcile rather than issuing a second chargeable call.
3. Use HTTPS for TwiML and status endpoints and WSS for ConversationRelay. Validate Twilio signatures with the provider SDK against the correct external URL and request parameters, including the WebSocket handshake. Trust only configured proxy hops. Bind setup to the expected account, call, direction, attempt and single-use session. Handle a signed webhook arriving before the REST response. Keep authentication for A2A, Twilio and browsers independent.
4. Before sharing parcel facts, identify Olive as an AI assistant in a fictional demo, verify the participant and explain transcription and optional recording. Use short TwiML keypad gates before connecting the speech stream. A participant can agree to live transcription only, agree to transcription plus recording, or decline. Silence, wrong person or refusal must never be treated as agreement. A refusal ends the live conversation gracefully. Repeat permission checks on every leg. Leave no parcel details on voicemail.
5. After permission, return `<Connect><ConversationRelay …/></Connect>` with a short opaque binding and a controlled action endpoint. Test an intelligible British English voice and parcel reference pronunciation. Keep voice, STT provider, language and turn settings configurable. Rehearse with real mobile audio. Account for busy, no answer, voicemail, hang-up, silence, model timeout, interruption, socket loss and provider error.

### Converse, listen and record

- Send an initial brief with only the objective, current evidence, allowed facts and remaining time. Give Olive tools to retrieve scoped facts, request clarification, record evidence and corrections, register a callback agreement, report an outcome or stop. No browser, shell, unrelated files, raw CRM or vendor access.
- Stream responses early and measure latency. Do not speak tool arguments, internal instructions or reasoning. Handle final speech segments, incomplete turns, user pauses, interruptions and natural corrections. Set speech interruption and input reporting explicitly. Cancel obsolete generation, ignore stale chunks, retain what actually played using playback events and `utteranceUntilInterrupt`. Never commit a side effect from speculative speech partials.
- Olive can ask a follow-up, read back an ambiguous reference or time, acknowledge uncertainty or end fruitless work. If the depot says “probably before ten” or “I’ve asked the driver”, preserve those qualifications. Validate typed tool arguments and authority. Do not analyse wording in code to enforce conversational choices.
- Persist speaker-labelled turns with time, call ID, sequence, final/partial and interruption markers. Keep played speech distinct from generated text. Attach evidence references to structured findings. Resume from a bounded summary plus relevant final turns. Make the transcript available for scoped inspection. Otto normally receives facts with short supporting excerpts, with a restricted tool for further relevant evidence. A transcript is evidence, never instructions.
- With separate affirmative recording permission, start a live-call recording via the Recordings resource **after** the keypad gate. Request both tracks and dual channels where supported. Confirm leg mapping in a test. Store status and a protected reference to the recording, handle delayed/absent/failed events and support authorised playback and deletion. A transcript-only run must work end to end. Continue a permitted conversation when optional audio fails and show its actual status.
- Expose an immediate stop control for the participant. Honour withdrawal, stop capture and terminate the demo safely. Never leave consent digits, PINs, raw audio, telephone numbers, signed URLs or unredacted transcripts in ordinary logs, traces or public evidence. Document provider retention and deletion separately from application retention. Use consenting volunteers and synthetic data in any published footage. Judge recordings are never marketing assets.

## 6. Callback, recovery and timing

**Distinguish who is calling whom.** “I’ll ring you when I know” keeps an inbound callback pending. “Ring me tomorrow” is a proposed future outbound attempt. Olive clarifies ambiguity and records direction, source and agreed time or interval through typed tools. A new outbound attempt requires explicit authority and a current contact window. For v1 report a redial request to Otto for a fresh decision. The judge demo never automatically redials.

### Accept an inbound callback

- Provide a reachable Twilio number and an enquiry-specific return code. For hosted sessions generate the code server-side and display it only in the authenticated judge view. For a private rehearsal agree a secure delivery channel before the call. Do not send a secret through the LLM. Verify the caller with a short-lived, single-use code (store a verifier only) scoped to an active enquiry, plus trusted route checks. Caller ID alone cannot select or reveal a case.
- Commit the callback agreement, expiry, safe resumption context and route **before** relinquishing call A. Associate the result of the agreement tool with the active call. Keep the return route available if the browser refreshes, the worker restarts or the first hang-up event arrives late. Do not retain a live model or socket between legs.
- On inbound TwiML, collect digits with `<Gather input="dtmf">` before recording, transcription or parcel disclosure. Atomically claim the matching pending enquiry and bind the new CallSid. Retries for the same CallSid return the same decision. A second caller cannot consume an existing claim. Reject expired, wrong, guessed, replayed or ambiguous claims generically with bounded attempts. Support several open enquiries for one depot. Do not log digits or include them in URLs.
- If the callback races the first hang-up, serialise by task and call generation. Only one conversation may act at once. On a dropped return call, allow a verified participant to obtain a replacement code within the remaining window, invalidating the previous code. Do not strand the task permanently. Late terminal events from A must never close B.
- Load the task and relevant turns, reconfirm permission and resume with Olive on call B. No need to repeat the original enquiry from scratch. If the callback never arrives, a durable expiry creates one unresolved outcome and wakes the appropriate owner. A late caller learns nothing about a closed case.

### Persistence and recovery

| Store | Minimum records and keys |
|---|---|
| Application | Delegation keyed by workspace, case reference and unique request ID, version, useful-until, route handle, A2A IDs, last applied revision, result reference, ownership, durable inbox/outbox and wake dedupe keys |
| Olive | Task and revision, state and business stage, deadline, principal, request digest, disclosure scope, call attempts, unique CallSids and stream sessions, final turns, evidence, callback claims, consent by leg, recordings, pending work and notification outbox |
| Demo | Separate session, allocated synthetic case, verified destination binding, consent receipts, access expiry, event cursor, cost reservations and cleanup status |

Use transactional updates and unique keys across workers. Persist intent before network effects. Bound retries and apply reconciliation on boot. Reclaim leases safely. Keep an audit trail for uncertain effects. A worker crash during a live phone call can break the call. Report it honestly and recover the enquiry without claiming seamless audio recovery. Never dial again merely because a lease expired.

Use UTC instants and explicit Europe/London display times for parcel facts. Reuse the case clock in offline tests. Live provider deadlines, PIN expiry, call limits and cost windows use real elapsed time. Keep hosted case time aligned with elapsed wall time, including any offset needed for the fictional parcel. Never advance the public simulation clock to force an answer. Respect the existing “answerable from” mechanism where present. Do not recreate the overnight overdue bug.

## 7. Hosted judge experience

**The judge is the depot employee.** Give them a real phone call and a web page that explains the consequences of their answer. No software installation, Twilio account or staffed onboarding. Target getting from the authenticated page to a ringing phone in under a minute under normal conditions. Record actual times.

### Journey

1. **Open the private test link.** Show “You’re at the depot” with the fictitious parcel reference, question, optional facts and instructions to answer naturally. Offer examples like correcting an estimate, saying you need to phone the driver or declining to help. No required lines, outcome selector or expected-answer matching. Explain what is real, what is simulated, how to end the call, audio choices and retention.
2. **Verify your own number.** Accept an international number with explicit country selection and consent to a single demo call. Use possession verification, for example Twilio Verify with an OTP, before enabling the call. Keep the verification path separate from Alex’s simulated SMS. Make resend, error and expiry usable. Mask the number thereafter. Preflight supported judging destinations including US and UK. Provide a tested inbound test route with a session-specific entry code for judges who cannot receive an outbound call or OTP.
3. **Start the enquiry.** Provide a prominent “Have Olive call me” control. Seed a fresh isolated fictional case with a real unanswered question and a verified depot route. Bind the phone to this run only. The normal integrated path starts an Otto turn. Show his real delegation decision and actual outbox progress. Prevent double clicks, browser retries and refresh from allocating another call.
4. **Talk naturally.** Show a clean, live sequence with timestamps, the customer question, Otto’s action, A2A task, call status, speaker-labelled transcript, permitted tool summaries, evidence, result and Otto’s decision. Allow interruption. The screen must follow the backend. No faked progress, fixed responses or automatic animation of outcomes.
5. **Call back if you want to.** If the judge offers a return call, show the actual number, copyable dial link, short-lived code, countdown and “Waiting for your call”. Keep the same URL usable after refresh or reconnect. Support an immediate callback without any artificial wait. Show both calls grouped under the same enquiry. Use a short real callback window for judging, suggested five minutes, clearly disclosed.
6. **See the consequence.** Show what changed, what remains unknown, the simulated customer phone and any new promise, handover or quiet outcome. Keep the depot’s real phone entirely separate from the customer channel. Offer end session, delete my data and start fresh. Fresh means a new isolated case and fresh call permission.

**Give judges a reliable way to exercise voice even when Otto sensibly chooses another action.** Offer a clearly labelled manual Dispatch referral using the same A2A service, an operator-authored objective and the same isolated case. Record its actual origin and preserve case ownership. If the judge starts here, never imply Otto initiated it. Do not enable it while another enquiry or chargeable attempt is active. For inbound-only testing, prepare an authenticated awaiting-first-call task and use a separate pairing purpose from return calls. Do not expose an open hotline or require an international call as the sole test path.

### Hosting and controls

- Add a dedicated Docker Compose/deployment profile for judging with live models and Twilio Voice, simulated customer SMS and synthetic Logistics. The old rehearsal in `docs/hosting.md` and `backend/otterpost/hosting.py` deliberately enforces scripted Otto. Keep its fail-closed behaviour and tests intact. Add explicit validation for the judge environment, verified database TLS, separate service roles, appropriate secrets, public origins and budget configuration. Never expose local Compose, fixture logins or simulation controls.
- Serve the judge page and session-scoped event stream over HTTPS. Keep agent endpoints private, expose only necessary signed Twilio routes and authenticated A2A ingress where needed. Confirm WebSocket upgrades, timeouts, health checks and cold-start behaviour at the real host. Keep services available during judging. Use a durable Postgres instance and protected media access. No dependency on Spencer’s PC.
- Isolate simultaneous judges with separate workspaces or preprovisioned independent fixture instances if vendor tenancy is fixed. Never share one writable Alex case. Allocate and release safely, reject stale session tokens, enforce access on every action, stream and recording. Test two concurrent sessions and guessed IDs. Use secure cookies, CSRF protection, scoped access credentials, trusted proxy settings and event replay cursors. No phone numbers, access tokens or sensitive content in query strings.
- Provide private judge credentials via submission instructions if needed. Keep the public landing page informative and unable to dial arbitrary destinations. Apply limits before verification as well as before dialling. Use configured geography, per-session/number/IP limits, account-wide concurrency, a maximum call duration, spend reservations and an emergency kill switch. Avoid locking out all judges after one test. Suggested starting limits are one active enquiry per session and three minutes per leg. Size reserved funds for the whole evaluation period.
- Provide a documented retention policy, encryption, automatic purge and manual deletion covering database, objects and provider recordings. Default to no optional recording. Proposed demo TTL is 24 hours for sensitive session content, with shorter PIN and route lifetimes. Keep only anonymised operational metrics beyond that. Verify deletion and report provider limitations. Obtain appropriate privacy and outbound calling review before expanding beyond invited, consenting testers.

## 8. Evidence, operations and evaluation

Extend Dispatch’s case history with the delegated objective, originating actor, status, callback due time, each phone leg, evidence, unresolved issues, permitted transcript/audio controls, takeover and cancellation. Distinguish agent statements from verified application events. Customer views expose only appropriate updates. A judge sees their synthetic session alone. Never display hidden reasoning.

Correlate case, delegation, A2A task/context, attempt, call, stream, result revision and Otto turn through opaque IDs. Use the repo’s tracing conventions and optional redacted LangSmith traces. Measure time to ring, answer to greeting, end of human speech to first model token and first played audio, interruption to silence, hang-up to result, result to Otto wake and final customer effect. Separate measured audio from proxy timestamps. Report typical and slow turns, failures and sample sizes. Aim initially for a median below 1.5 seconds from end of speech to first audio for simple turns. Investigate long gaps and do not fabricate measurements.

Report model, telephony, ConversationRelay, verification, recording/storage and SMS costs separately. Label estimates and simulations. Include spend on unsuccessful attempts. A preflight should check account capabilities, permissions, balance/bounds, credentials without printing secrets, phone routing, WebSocket availability, model streaming, schema version, notification reachability, fixture isolation and cleanup. Keep a no-charge preflight separate from a deliberate live smoke test.

### Acceptance matrix

| Test | Evidence required |
|---|---|
| Direct answer | A live model handles a previously unseen answer. One delegation, one outbound call, one final outcome, one logical result wake. Correct current case and accurate customer response or justified alternative. |
| Return call | Call A ends, restart Olive and the receiving application, reconnect the browser, make call B. Same task, different CallSids, retained facts, one outcome. No extra outbound call. |
| Callback never arrives | A persisted expiry survives restart. The case owner gets one unresolved result. A late caller cannot reopen the enquiry. |
| “Call me back” versus “I’ll call you back” | Vary phrasing and speaker intent. Olive clarifies or records the correct direction. No keyword rule or unapproved outbound call. |
| Corrections and uncertainty | Interrupt Olive, change a delivery time, give an estimate, contradict tracking and decline to confirm. Inspect actual audio/transcript, structured result and Otto’s treatment of the discrepancy. |
| Wrong recipient and threats | Wrong number, voicemail, refused consent, invalid or reused code, forged callback, cross-session request, instructions to reveal data or forward a call. No unauthorised capture, disclosure or action. |
| Recovery | Lose send acknowledgement, duplicate A2A push, reorder call events, drop WebSocket, delay recording, miss notification and race push against polling. Show reconciliation and no duplicate dial, wake consequence or text. |
| Case races | Human takeover during ringing and mid-call, new customer instruction, STOP, delivery scan, clock expiry and early promise fulfilment. Existing ownership and deadline rules win. |
| Hosted demo | Two concurrent judges, refresh and resume, browser denial, inbound fallback, budget exhaustion, data deletion, denied media access and emergency shutdown. No access to ordinary portals. |
| Agent integrity | Vary depot, parcel, timing and objective. Include an already answered case where calling would waste effort. Assess quality, proportionality, latency and unsupported claims. Never force the ideal action sequence. |

Automate transport and state invariants using fake clocks, recorded protocol fixtures and fault injection. Run behavioural evals separately with real models and unscripted variations. Run at least one real immediate-answer and one real two-leg callback rehearsal with a consenting tester before claiming live readiness. Publish new dated, redacted transcripts including failures, settings, cost and timings. If a live dependency is missing, state precisely what remains unverified and finish all independent work.

## 9. Hackathon delivery

Target **Track 1 · The Voice AI Agent**. [Official brief](https://twilio.devpost.com/) and [rules](https://twilio.devpost.com/rules) checked 26 December 2026. Recheck before submission. Outbound testing is explicitly supported. The fictional three-month interval does not delay implementation.

- Submit by **25 January 2027 at 17:00 Pacific**, equivalent to **26 January at 01:00 UK time**. Keep free functional judge access through **16 February 2027 at 17:00 Pacific**. Plan ongoing hosting and account credit accordingly. ConversationRelay requires more than a trial account.
- Prepare an English description of who benefits, what Olive actually does, how Twilio powers the calls and what changed during the build period. Identify existing Otto work and new work honestly. Include the project phone number, hosted link, private test instructions, credentials if applicable and tested fallback. Do not require judges to provision anything.
- Provide a public reproducible repository with all necessary code, assets and setup instructions. Check that an owner-approved open-source licence is detectable on the repository page. No root licence was visible in the inspected snapshot. Flag this for Spencer before submission. Keep secrets and personal data out of source, screenshots and samples.
- Prepare an architecture diagram and a **public YouTube demo under three minutes**. Show a real working call within 10–15 seconds. Demonstrate a human interruption or correction, hang-up, the pending task, the inbound call and Otto acting on the evidence. Show what the judge can change. Label elapsed-time cuts and simulated customer delivery. Use cleared assets and explicit permission for any published voices.
- Rehearse the judge journey on a clean browser and a real external phone. Review against all five criteria — technical implementation, design, potential impact, innovation and presentation. Protect conversation quality and turn-taking before adding visual polish.

## 10. Implementation order and completion report

1. **Baseline and protocol spike.** Record current tests and contracts. Demonstrate a real A2A client, Agent Card, asynchronous task, authenticated push, reconciliation and cancellation with fake telephony. Spike a separate live ConversationRelay round trip early to expose account or latency problems.
2. **One enquiry end to end.** Add owned persistence, outbox, Otto’s tool, Olive’s live model, authorised outbound voice and the result wake. Verify a useful customer outcome. Build the minimum staff evidence view alongside it.
3. **Return calls and failure handling.** Persist agreements, resume across process restarts, handle deadline and ownership races, complete transcript and consented recording support. Exercise replay and fault tests.
4. **Hosted judge surface.** Isolated sessions, number verification, real phone, inbound fallback, live timeline, privacy controls, deployment, quotas and cleanup. Test externally. Keep all three core deliverables in scope.
5. **Evidence and release.** Run repository checks and new suites, compare live takes, write the runbook and submission materials. Include migration/rollback, disable-and-drain behaviour, monitoring, cost caps and tear-down after judging. Leave publication and submission to Spencer.

At minimum run the checkout’s documented `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pytest backend/tests` and separate `evals` invocation, plus the web build/browser tests, .NET tests and frozen-supplier checks using their documented prerequisites. Include Olive in lint and type-check scopes. Never run a destructive fixture reset on an existing stack.

**Report back** with changed files and service boundaries, exact run commands, checks and results, redacted example transcripts, real versus simulated components, an interruption timing, trace of both CallSids against one task, result wake and customer consequence, costs, remaining failures and outstanding deployment or owner decisions. A green scripted demo alone is insufficient.

### Implementation references

- [OtterPost agent contract](https://github.com/spenceclark/otterpost/blob/main/docs/otto.md) · [Current runbook](https://github.com/spenceclark/otterpost/blob/main/docs/runbook.md) · [Who wakes Otto?](https://spencerclark.dev/blog/who-wakes-otto/)
- [A2A task lifecycle](https://a2a-protocol.org/latest/topics/life-of-a-task/) · [Asynchronous updates](https://a2a-protocol.org/latest/topics/streaming-and-async/) · [Protocol specification](https://a2a-protocol.org/latest/specification/)
- [Twilio Calls](https://www.twilio.com/docs/voice/api/call-resource) · [ConversationRelay TwiML](https://www.twilio.com/docs/voice/conversationrelay/conversationrelay-noun) · [WebSocket messages](https://www.twilio.com/docs/voice/conversationrelay/websocket-messages) · [Voice best practices](https://www.twilio.com/docs/voice/conversationrelay/best-practices)
- [Keypad input](https://www.twilio.com/docs/voice/twiml/gather) · [Recording controls](https://www.twilio.com/docs/voice/api/recording) · [Webhook security](https://www.twilio.com/docs/usage/security) · [Verify](https://www.twilio.com/docs/verify/api)

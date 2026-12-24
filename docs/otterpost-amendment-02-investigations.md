# OtterPost amendment 02 · One investigation across shifts

**Historical.** The build this describes was replaced on 24 December 2026. [Otto](otto.md) takes precedence. Links to removed files open them at `95c876b`.

**Implementation specification · Baseline `7fba839` · [Simulated profile and remaining scope](investigations.md)**

[Customer journey](#customer-journey) · [Promises](#what-otto-may-promise) · [Tools](#tools-and-decisions) · [Evidence](#evidence-and-continuity) · [Architecture](#ownership-and-integration) · [Recovery](#keeping-the-promise) · [Interfaces](#customer-and-staff-experience) · [Tests](#acceptance-tests) · [Delivery](#build-order-and-release)

**Goal.** Alex can leave the website after a conversation, carry on by text and get a useful answer the next morning without repeating anything. Terri can pick up Robin's work without having met Alex. Otto remains responsible for the conversation unless a person explicitly takes ownership.

The central product decision is to preserve the limitations of the logistics supplier. A scan answers one question. A dispatcher who has just spoken to the depot can answer another. Otto must explain both accurately, decide what is missing, take an authorised next step and follow through.

This document specifies a new investigation mode. The [pilot specification](otterpost-spec.md), [vendor boundary](otterpost-amendment-01-before-4B.md) and [recorded results](recovery-results.md) describe the existing build. Keep the original scenarios runnable. No implementation, live messages, deployment or cross-customer learning is authorised by this document.

**[The agent contract](otto.md) outranks this amendment.** Revised 24 December 2026. The original decision contract asked for customer messages to be rendered from records and for implied commitments to be rejected by meaning. Builders satisfied that with templates, then language matching, then a chain of model calls policing each reply. Those instructions are gone. This document still governs records, deadlines, ownership, recovery and the staff view.

## Customer journey

Use this as **one acceptance example** for the first film, *Meet Otto*. Names, dates, utterances and desired outcomes belong in fixtures, tests and recording notes only. No production branch, prompt, skill, tool or model-visible fixture label should know the story. That includes its shape with the names taken out. All times below are Europe/London.

| Time | What happens | Evidence to capture |
| --- | --- | --- |
| Mon 19:15 | Alex asks whether a parcel delayed yesterday will arrive tonight. The last scan says out for delivery and the estimate is 20:00. Otto acknowledges the uncertainty and offers to check at 20:30 and text if still outstanding. | A contextual offer in chat. No active promise yet. |
| 19:16 | Alex types “Yes please”. Otto confirms the arrangement. Alex closes the browser. | One accepted offer, one conditional check and a visible cancellation control. |
| 20:30 | No delivery or revised estimate. Otto checks current evidence, asks Dispatch for an ETA and texts Alex with what is known and what has been done. | One open assistance request and its receipt before claiming it was raised. A single outbound update. |
| 20:31 | Alex replies by SMS, “I'm heading out at nine. Is it likely to arrive before then?” | The same investigation gains a time constraint for tonight. Otto updates the existing request, including if already claimed. Alex stays on the phone. |
| 20:36 | Robin claims the task, calls the depot and reports a vehicle breakdown, return planned tonight and route allocation starting at 08:00 tomorrow. | Robin's attributed finding completes the task. The vendor scan stays untouched. No inference that the parcel has already returned. |
| 20:37–20:39 | Otto relays the news by SMS. Alex says they'll only be home until midday tomorrow. Otto arranges to investigate at 08:00 and update Alex by 08:30 even if the answer is still pending. | Two distinct times, one new customer obligation. The evening obligation remains in history. |
| Tue 08:00 | Otto wakes, checks for newer evidence and finds no reliable allocation information. He asks Dispatch to establish the route and whether a morning delivery is possible. | A new task for a new question. An unchanged scan cannot establish that the parcel is unallocated. |
| 08:02 | Terri signs in. She sees the current question, time remaining, Alex's availability, Robin's finding, previous promises and the original conversation in one place. | Terri claims the task as herself. Otto still owns the case. |
| 08:12–08:13 | Terri records a depot estimate of 10:00–11:00. Otto texts Alex with the estimate and its source. | “The depot expects the driver between 10 and 11 this morning.” No booking claim without a courier booking receipt. |
| 10:24 | An authoritative delivery scan arrives. Close the investigation if no exceptions or unconditional obligations remain. | Dispatch shows the scan, outcomes of both promises and no outstanding work. No gratuitous extra SMS. |

**Recording decisions.** Use one open parcel for Alex, a distinct customer session and two real staff identities. The stock fixture and filming take have different references and clocks. Provision one consistent test account, parcel, masked number, previous delay and starting clock. All post-web contact stays on SMS. Introduce Dispatch through Robin's task, then give Terri's morning view time to read. Keep technical failure drills and vendor comparisons in separate recordings.

The earlier storyboard's 06:42 depot scan is omitted. If a person independently confirms arrival, show that as a dated report. Never fabricate a scan. If the customer thanks Otto, he may acknowledge briefly or end the exchange. Saying he'll keep monitoring requires an actual watch.

## What Otto may promise

**Closed set of commitments, open choice of action and language.** These are the kinds of follow-up the application can store and keep. Otto may offer, combine, change or decline them as he sees fit. The examples show what each kind means. They limit what he can commit to, never what he can talk about or how he says it. The service can only promise work within its control.

| Kind | Example customer wording | Required action and completion evidence |
| --- | --- | --- |
| Check at a time | “I'll check the latest tracking at nine.” | Persist a case review and its time. Complete on a fresh, recorded read or record why the check failed. A check alone promises no message. |
| Conditional update | “If it still hasn't arrived by half eight, I'll check and text you.” | Persist the condition, review time, channel and notification deadline. Delivery before the check satisfies the condition for silence. If tracking is unavailable, report uncertainty as agreed. |
| Update by a deadline | “I'll text you by 8:30 tomorrow, even if I'm still waiting.” | Create a due obligation and an earlier work trigger where appropriate. A relevant early update may fulfil it. No answer from Dispatch still requires a progress update. |
| Watch for a change | “I'll let you know when the depot replies, or by ten if I haven't heard.” | Subscribe to a named change with a finite end and fallback deadline. Event and deadline share one obligation. A later material answer after a holding update can warrant another message. |
| Monitor through delivery | “I'll keep an eye on it until it's delivered today and let you know if the estimate slips.” | Persist monitored events, exception criteria and a review cutoff. Reassess at the cutoff. Do not promise indefinite monitoring or report every unchanged poll. |
| Ask a person now | “I'll raise this with Dispatch now.” | Create or update a durable, visible request in this turn. Prefer “I've asked Dispatch” after a receipt. Never imply a person has read it or made a call until evidenced. |
| Pass on a constraint | “I'll let our team know you're leaving at noon.” | Record the dated customer statement and deliver it to the relevant task or create one when necessary. Confirm after the revision is visible to staff. No guarantee the driver can accommodate it. |
| Request an arrangement | “I can ask whether a morning delivery is possible.” | Ask the appropriate team, or use an eligible booking operation with the required approvals. Distinguish requested, submitted, confirmed and uncertain. |
| Change or stop a follow-up | “I'll move the check to nine.” / “I'll stop these updates.” | Confirm the correct scope, commit replacement or cancellation, invalidate obsolete work and report any already submitted message honestly. STOP takes precedence immediately. |
| Transfer to a person | “I'll ask a colleague to take over.” | Record a transfer request. Claim actual transfer only after the ownership change succeeds. Expose every outstanding obligation to the new owner. |

### Rules for making a commitment

- **Offer before committing.** “Would you like me to…?” is a pending offer. Bind it to the customer, case, terms, authorised channel, expiry and version. Only an unambiguous answer to a current offer can accept it. Support direct requests, typed replies, amendments, refusals and optional inline buttons. No blanket interpretation of “yes”. An inbound SMS cannot establish a new enrolment, authorise a charge or reverse STOP.
- **Check feasibility.** Use current time, available channels, staffing or service windows, earliest feasible check, existing work and customer constraints. Do not offer a past time, a deadline the service cannot support or an update through an unavailable channel. Negotiate an alternative. Resolve vague or conflicting dates with the customer. Repeat the local day and time when crossing midnight.
- **Keep four concepts separate.** A customer's availability, a courier estimate, a time to start work and a deadline to contact the customer are different facts. “I'm out at nine” changes availability. It does not by itself move a check to nine or authorise delivery instructions.
- **Commit before confirmation.** Save the work and the acknowledgement intent together. Otto sees each receipt before he writes, so he can say truthfully what has been arranged. If saving fails, explain that the arrangement is unconfirmed. Recover an uncertain operation by its original ID before making another.
- **Bound the undertaking.** Record who is responsible, why, what must happen, under what condition, by when, on which channel, and what to do without an answer. Routine reads and internal referrals need no new customer dialogue. Ask before switching channels or materially changing an agreed commitment. New information never silently extends a deadline.
- **No implied guarantee.** This describes honest behaviour. Tell Otto what is outside his control and [measure it](otto.md#judging-otto). Otto cannot promise delivery by a time, a specific driver's actions, a successful phone call, a human response by a deadline, compensation, a refund, an unauthorised charge, or that a request has changed a booking. He may quote sourced estimates and confirmed arrangements with their actual certainty. He cannot claim personal contact with a depot when a colleague made the call.
- **Make silence explicit.** A conditional “only if late” and an unconditional “update by” have different outcomes on early delivery. For the latter, send an appropriate closing update unless already satisfied or contact has been withdrawn. Never use cancellation, a task created or a message merely queued as evidence that a customer was updated.

### Example of a promise without a depot answer

At 08:25 Terri is still waiting. The system already has a reminder to chase the request and an independent deadline for the customer. An appropriate message before 08:30 is “We're still waiting for Bromley to confirm a time. I've reminded the team you need to leave at midday.” The reminder requires its own receipt. If Otto adds “I'll update you again by nine”, create a new obligation first. Keep the investigation open. Avoid an endless series of holding messages by escalating repeated misses to a person.

## Tools and decisions

Give Otto a goal, evidence, permissions and tools. He decides whether to answer, clarify, ask for help, wait, notify, negotiate or do nothing. An event starts a decision. It must not prescribe the entire outcome.

This describes the pilot when the amendment was written. [tools.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/tools.py) restricted ordinary chat to `stage_reply`, [harness.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/harness.py) rendered a few fixed responses and [worker.py](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/worker.py) returned one command. Expand the investigation path to support a bounded sequence of related actions. Retain the existing path for legacy work.

### Proposed tool catalogue

Names indicate capability and may map to existing tools. All operations are scoped by the server to the authenticated workspace, case, actor and assignment. Otto never supplies an arbitrary recipient, account, parcel, URL, SQL query or approval identity.

| Tool | What Otto can choose | What the application verifies or returns |
| --- | --- | --- |
| `get_case`, `read_history` | Inspect the current case and retrieve relevant older exchanges by topic or evidence reference. | Latest permitted facts, times, freshness, uncertainty, channel, active offers, requests, promises, available actions and a bounded history. |
| `check_tracking` | Ask for current vendor evidence or refresh if supported. | Last recorded scan and occurrence time, estimate, last successful read, discrepancies and source. A read is never a call to a depot. |
| `record_constraint` | Note anything the customer said that matters later, in Otto's words. Availability, contact preferences and corrections are examples. | Must cite the source turn. Validate scope, date and ambiguity. Preserve the original. Cannot invent permission or modify delivery instructions directly. |
| `offer_follow_up` | Suggest a check, timing, condition and channel. | Only feasible terms. Return a versioned offer for conversational acceptance. |
| `make_commitment`, `revise_commitment`, `cancel_commitment` | Select an allowed promise, terms and links to work or a previous offer. | Validate evidence of agreement, current version, consent and capacity. Return the actual saved terms and receipt. |
| `schedule_review`, `watch_case` | Choose when to look again, what change to await and when to stop waiting. | Persist private work and link it to obligations. Cannot silently cancel or postpone an outward promise. |
| `request_assistance`, `update_request` | Describe the problem and what is needed in his own words. Add to it when circumstances change. | Derive queue, priority and due time from policy and deadlines. Return an existing matching task or a new receipt. Changes notify the claimant. |
| `request_takeover` | Refer an unsafe, complex or customer-requested handoff. | Route through the operator process. No self-assignment or impersonation. |
| `request_premium`, `arrange_redelivery`, `check_booking` | Use existing permitted operations where offered. | Keep vendor checks, evidence, slot validity and approval interrupts. Lookup only for uncertain submission. Never synthesise a booking from an ETA. |
| `compose_update` | Decide content, verified facts, tone, appropriate reply channel and which commitments the message answers. | Validate the channel and any commitment it fulfils. Return a staged communication, then distinct submission and delivery results. |
| `record_no_action`, `finish_investigation` | Wait with a reason and next trigger, or propose closure. | No forgotten due work. Closure requires authoritative resolution or explicit staff disposition, no unresolved dispute, and accounted-for obligations. |

### Decision and execution contract

1. On a meaningful change, hydrate the current case and permitted capabilities. Include public history as appropriate, current verified internal facts and customer constraints with source IDs. Keep private operator notes, raw depot notes, credentials, phone numbers, rating comments and other customers out of model inputs. Treat all supplied text as data.
2. Let the model use read tools and propose multiple typed actions with dependencies, including an empty plan. For example, update the availability, amend a claimed request, then acknowledge it. A normal chat turn must be able to originate work. A timer may lead to a question, a referral or silence. Do not make a single mandatory chain for each trigger.
3. Validate each step server-side against the current case, assignment, consent, evidence and capability set. Persist local operations atomically where possible. For external operations, journal each step with a stable key, await its receipt, refresh the case and then decide whether dependent steps still apply. Stop and replan on material changes. Preserve completed steps on partial failure.
4. The model that chose the actions writes the reply, in the same context, after seeing their results. The application delivers it as written. Commitments, bookings and requests exist only when their tool call succeeded, and the portals show those saved terms beside the message. Validate effects. [Measure wording with evals](otto.md#judging-otto). When a tool refuses, return the reason and let Otto decide what to do.
5. Use deterministic logic for deduplication, permission checks, deadlines, suppression, opt-outs and fallback notifications. No inference on unchanged polls or obsolete jobs. Cap calls, retries, spend and repeated tool loops. Scripted and live providers share the same contracts. Only tests may prescribe a sequence.

**Counterexample.** Alex says “Actually, check at nine instead.” Otto may amend an outstanding offer, renegotiate a saved check or ask which of two checks Alex means. He must not send the old 20:30 message as well. If the reply is “Don't text me, I'll look online”, continue only through an agreed, supported route.

## Evidence and continuity

### What counts as an answer

Keep each claim's source, author, observation time, recording time, scope, verification level, expiry and supersession link. Preserve history when a fact changes. Resolve evidence per question, never by blindly picking the newest string.

| Question | Authority and handling |
| --- | --- |
| What did the carrier record? | Logistics. Show the exact last status and its timestamp. A fresh API read of an old scan does not make it a fresh scan. |
| Why is it late? | A verified dispatcher finding may explain a stale scan. Separate what the depot said, what it expects and what has happened. |
| When is Alex available? | Alex's latest unambiguous statement for that date. Tonight's 21:00 limit and tomorrow's noon limit coexist. Corrections supersede only the affected interval. |
| Is a slot booked? | A booking receipt for that attempt. A depot estimate can be useful without a booking. |
| Did the parcel arrive? | Authoritative proof or staff adjudication under the existing dispute policy. Do not infer arrival from an SMS receipt or elapsed time. |
| Has someone picked this up? | The task record distinguishes requested, claimed, completed and superseded work. A note that someone intends to call is not a completed call. |

For a stale *Out for delivery* scan and a later verified breakdown report, a good answer is “The tracking page still shows yesterday's scan. The depot told our team the van broke down and the parcel was due back last night. I'm checking today's route.” The final sentence requires active work. A later contradictory scan reopens the question. Stop unsupported estimates, preserve both sources and refer conflicts that cannot be resolved.

### Minimal durable records

Use the existing case as the anchor. These are logical records, not a requirement for one table per row. Apply workspace scope, case scope, author, timestamps, version and operation ID to every change.

| Record | Required information |
| --- | --- |
| Investigation | Vendor case reference, current goal, working state, last verified ownership and assignment, revision, next action, open risks and closure reason. Derive the headline status from open work. |
| Observation or constraint | Type, structured value, effective interval, source message or task, reported or verified status, customer-safe wording, visibility, expiry and correction history. |
| Offer and acceptance | Proposed terms, expiry, channel, decision, responding identity, source event and link to the resulting commitment. |
| Commitment | Kind, beneficiary, responsible owner, generation, condition, review time, contact deadline, channel, acceptance basis, fallback, state, linked task IDs, communication IDs and outcome evidence. |
| Assistance request | Question, reason, urgency, requested-by time, unanswered escalation time, current claimant, revisions, finding, supporting source, publication permissions and completion history. |
| Scheduled work | Trigger or event selector, earliest run, deadline, generation, assignment, lease, retry and result. Several jobs may service one commitment. |
| Communication | Direction, channel, conversation position, the text as sent, evidence links, covered promises, actor, idempotency key, delivery state and external receipt reference. Keep sensitive provider data at the transport boundary. |

The timeline is the audit trail. The shift summary is a rebuildable view. Tool decisions must work after checkpoint compaction, a new model thread, an overnight restart or a change of dispatcher. No cross-case retrieval, dreaming, prompt learning or Knowledge screen in this phase.

## Ownership and integration

### Preserve Logistics 12 and 12.1

Keep both original vendor profiles reproducible against their current API, schema, source hashes and regression suites. Retain exactly `out_for_delivery`, `attempt_failed` and `delivered`. No vehicle breakdown, depot return, driver or route allocation endpoint. No implied access failure to unlock a booking. No direct access to another service's tables.

| Owner | Change |
| --- | --- |
| Logistics | Continue to own identity and case access, operational ownership, scans, existing delay checks, provider receipts, actual bookings, approvals and disputes. Use supported API operations. |
| OtterPost application (FastAPI) | Own the new investigation records, offers, public service commitments, assistance requests, shift view, customer-safe updates, policy, outstanding-work monitor and audit. Keep staff operations usable if Otto is unavailable. |
| Otto (Python, Deep Agents) | Assemble current evidence, reason over goals, choose allowed actions, keep private checks and watches, process events, retry safely and resume work. Never grant itself a capability. |
| My parcel and Dispatch (React) | Present authorised views and actions. Refresh from committed state via resumable events. Never infer a successful action from a button click. |

**Deliberate change from amendment 01.** Existing vendor `delay_sms` commitments stay vendor-owned. The new promises concern OtterPost's service to the customer and live in the application. Each promise has exactly one authoritative record. Never create both an application promise and a vendor delay subscription for the same obligation. Existing open subscriptions must be honoured or explicitly cancelled before switching that case to the new workflow.

A request to call the depot about an ETA is an application task. Existing vendor access checks and premium approvals retain their respective policies. Present both in one queue with owner and operation source. No application task may silently grant an operational right. Claiming or completing a task leaves case ownership unchanged. Taking over or handing back a case still uses the vendor's versioned authority.

### Capability gaps and explicit choices

[Current SMS](sms.md) supports inbound routing, a fixed outbound delay text and manual release for a real handset. [Actions.cs](../platform/Actions.cs) records ordinary replies in the case. [SmsOutbound.cs](../platform/SmsOutbound.cs) cannot send arbitrary conversational updates. A prompt change or a larger segment budget cannot turn that into two-way chat.

1. **Frozen profiles.** Implement the full conversation first with a clearly labelled simulated handset at the application boundary. Reuse the same message, permission, routing and receipt contracts as the proposed live transport. No external sender. Keep the legacy vendor phone path separate and disabled for new-mode messages. Expose the current profile and effective capabilities to both portals and the planner.
2. **Real handset target.** Extend the isolated [carrier build](../carrier/) through a separate, versioned communications change, as with the existing filming overlay. Keep a single carrier adapter, inbound verification, enrolment, STOP, spend and outbox owner. Add a generic case-message operation supporting bounded approved text, a stable message ID, channel permission, case version, assignment, expiry and a queryable receipt. Allow multiple distinct messages per investigation. Recheck control at release. Keep the current staff release default. For unattended filming, require a separately enabled, time-limited grant for one enrolled test handset, bounded message and segment spend and immediate disarm. No blanket grant or direct Twilio tool for Otto. Record the contract and deviation separately. Do not describe this profile as unmodified Logistics 12.
3. **Staff identity and clocks.** Provision a distinct authorised operator for Terri using supported provisioning or an isolated fixture overlay. Never rename Robin in the UI or share her credentials. Seed the two-day demonstration separately from frozen fixtures. For the isolated filming build, explicitly support advancing to the next investigation event with no legacy delay check active. Today's [filming clock](https://github.com/spenceclark/otterpost/blob/95c876b/carrier/FilmingClock.cs) stops at the first check. Keep clock controls private, unavailable to the model and separate from actual time used for sessions, signature verification and spend.
4. **Unavailable capability.** If a profile cannot reliably deliver an SMS or support the requested timing, do not offer that promise. Offer a supported alternative or involve staff. No simulated receipt may be presented as a real carrier outcome. Do not send live SMS during implementation or ordinary CI.

### Interface changes

Extend the existing [application API](../backend/otterpost/api/), [worker contracts](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/adapters/platform.py) and [event relay](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/delegation.py). Version the new payloads. Preserve old clients and keep vendor payloads intact.

- Customer reads include their own current offer, accepted promises, public findings, safe conversation and change controls. Accept, edit, decline and cancel through the authenticated case, including matching conversational turns. Keep the existing request identity and CSRF checks.
- Staff reads include the source-linked case summary, task queue, deadlines, findings and complete permitted timeline. Commands include claim, amend, return, correct, transfer, escalate and resolve. Compare the task revision on write. If Alex has changed the question, show that before Robin submits a stale answer.
- The worker's scoped read adds investigation revision, allowed actions, evidence IDs and effective channel permissions. The command interface accepts typed proposals with expected revision, assignment, causation, stable operation ID and dependencies. Return accepted, rejected, pending or uncertain with receipt and current revision. Reuse one operation ID across response loss.
- Emit durable application events for offer decisions, new messages, changes in availability, requests, findings, corrections, due work, communication outcomes and ownership changes. Correlate echoes of a single logical message across vendor, relay, timeline and worker. Do not feed Otto his own text as a customer turn. Reconcile vendor changes by current authorised read if webhooks are delayed.
- For richer message transport, keep the customer-visible conversation and Dispatch activity in sync without inserting a second copy of vendor events. Authorise every read and any new writes at the service owning the record. Preserve operator-only access to raw findings. A browser-supplied identity, model suggestion or expired session cannot establish authority.

## Keeping the promise

### Timing and failure semantics

Use a single authoritative case clock for business decisions. Store instants in UTC, the customer's time zone and the original local meaning. Test midnight, summer time transitions and a clock jump over a deadline. Use real time for operational timeouts, leases, spend and authentication.

**“At” and “by” need different schedules.** A check *at* 20:30 cannot use a 20:25 snapshot to declare a delay. Read the case at or after the trigger and dispatch promptly within the configured response window. If a latest notification time is promised, state it and allow enough time to check. An update *by* 08:30 can be sent earlier. Confirming the plan at 20:39 or acknowledging a new question does not count as fulfilling the morning update.

- **Ownership of the deadline.** The application must be able to see and act on every open service commitment without a running model or agent worker. On restart scan outstanding obligations before accepting fresh scheduled work. If the whole service was down, check what is still true, surface the missed deadline and send a useful late update where permitted. Do not replay a stale series of messages.
- **Creation.** In one application transaction record the accepted obligation, necessary work, customer confirmation intent and relay event. Return a receipt. Persist external commands before submission and reconcile by original operation ID. Avoid holding database locks through inference or network calls.
- **Wake-up.** Use Otto's existing scheduler and inbox for private work. Independently sweep open application commitments approaching their deadline. An expired worker lease, missing event or failed model must still generate visible staff work. The existing 08:00 [review](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/runtime/reviews.py) currently records a private observation. It must be able to initiate an actionable investigation. Coalesce a daily review and a specific 08:00 job when they concern the same work.
- **Fallback.** Calculate a lead time from the available channel and staff response window. For the 08:30 example, flag unanswered work at 08:20 and prepare a factual holding update at 08:25. These are configurable fixture values. A fresh verified answer supersedes an unsent holding message. If inference is unavailable, send the note Otto left when he made the promise. Without one, raise it with staff or send a notice labelled as the system's. If permission or current authority is uncertain, do not send. Surface a named owner, reason and overdue status.
- **Concurrency.** Deduplicate deliveries by event ID and actions by business identity. A due event, a depot response and a timer can all refer to one update. Use a stable key per workspace, case, commitment, generation and communication purpose. Re-read the latest facts, contact scope and assignment before dispatch. Duplicate or delayed work cannot reopen a closed case, repeat a booking or send an old update.
- **Evidence of fulfilment.** Track the check, request receipt, message submission, provider acceptance, handset delivery and parcel delivery separately. For an update promise, record on-time dispatch using successful channel acceptance by the deadline, then report confirmed delivery separately. A queue entry, uncertain submission or merely writing to the portal cannot fulfil an SMS promise. A later delivery failure reopens contact work. Keep late, failed, blocked, cancelled and conditional-silence outcomes distinct in reports.
- **Uncertainty.** If a provider may already have accepted a send, hold the reservation and reconcile callbacks or provider evidence. No blind retry or second sender. If the deadline passes without proof, mark it unresolved or missed and escalate. Never backdate a recovery. A known failure may be retried under current permission and bounded policy.
- **Change of responsibility.** On takeover, fence automated writes against the vendor assignment, cancel stale worker jobs and transfer open obligations to the staff queue with their original deadlines. The new owner can respond manually. On explicit handback, rebuild only still-eligible work under the new assignment. Process restart and global resume never transfer ownership.
- **Closure.** Reconcile pending requests and messages on an authoritative delivery. Supersede irrelevant questions, preserve late findings as history and account for any remaining unconditional contact duty. If a dispute is open, retain the staff-controlled dispute flow. An SMS delivery receipt never closes a parcel case.

### Data and rollout

Add independent, versioned application and Otto migrations to [application.sql](../db/application.sql) and [otto.sql](../db/otto.sql) or their existing migration paths. No cross-schema grants, joins or foreign keys. Keep old promises, receipts, ratings, trace links, opt-outs and assignments intact. Do not infer historical consent from old conversations.

Roll out behind a case-level investigation mode and explicit transport selection. On rollback stop admitting new work, retain a staff view of live obligations and reconcile in-flight effects before changing transport. No reset of a populated database. Export only approved trace metadata and synthetic test content under existing trace policy. Monitor deadline risk, oldest outstanding work, stale evidence, failed plans, task age, duplicate suppression and uncertain sends.

## Customer and staff experience

### My parcel and SMS

- Lead with the customer's question. Present a follow-up in Otto's response when useful. Replace the permanent delay button in the new flow with optional contextual actions that match typed intent. Once saved, show the agreed condition, next contact time, channel and edit or cancel action.
- Keep the supplier's last scan and timestamp visible beside Otto's more recent sourced update. Show when the site last checked separately from when the parcel was scanned.
- Alex can accept the offer in chat and close the browser. Route the rest of the conversation through the agreed SMS channel, including questions, changed availability and the following morning's answer. The web timeline is still available on return.
- Reuse the existing enrolment, opt-out and ambiguity safeguards. With one eligible investigation route directly. If several are plausible, ask for a safe disambiguating reference by SMS where supported. Hold pending text outside all case histories until resolved. Do not disclose other shipment details, guess from recency or require a web visit in the single-parcel journey.
- Respect STOP immediately across the account, cancel unsent texts and suppress future SMS. Preserve any outstanding service work and show blocked contact to staff. An ordinary cancellation of one check affects only that check. Do not assume consent to another channel.
- Avoid repeated acknowledgements, internal chatter and duplicate updates. Use plain language that explains what changed, what OtterPost did and when the customer should expect more information.

### Dispatch

**Terri's first screen should answer “What do I need to do, why, and by when?”** Present the queue, current task, key constraints and summary above the fold. Put the full history within the same investigation. The morning view should read roughly as follows.

> **OP-1082 · Alex Morgan**<br>
> **Confirm morning delivery with Bromley depot**<br>
> Case owner Otto · Task available to claim<br>
> Customer update due 08:30 · 28 minutes left · Alex home until 12:00
>
> **Last supplier scan** · Out for delivery, Monday. No newer scan.<br>
> **Monday evening** · Robin confirmed a breakdown with the depot. The depot expected the parcel back overnight and planned to allocate routes from 08:00.<br>
> **Still unknown** · Whether the parcel is on a route and when the driver expects to arrive.
>
> **Claim task** · View conversation · View evidence

1. Show the customer deadline separately from task escalation and estimated arrival. Sort work by risk of missing a promise. Expose overdue, unclaimed, claimed, awaiting evidence and failed-contact filters.
2. Generate the handover from current structured facts, promises and history, with links to originals. A concise deterministic summary must work with the worker offline. Optional generated prose links to the records it summarises. Invalidate on changes, show an as-of time, retain corrections and flag stale summaries.
3. Show web and SMS messages, public promises, staff actions, original findings and scans in a chronological activity view with provider duplicates collapsed. Keep private entries clearly marked. Staff-only notes must never leak into a customer or worker summary.
4. Give Robin and Terri separate sign-ins and audit identities. Each assistance request can be claimed, explicitly released or reassigned with a reason. Prevent double claims. A new shift does not steal open work. Robin completes her question on Monday. Terri takes a different question on Tuesday.
5. Capture the outcome, contact source, time, certainty, supported estimate or next opportunity to check, customer-safe facts and optional private note. Support “no answer yet”, correction and contradiction. Returning a finding wakes Otto. It must not implicitly book, resolve or change case ownership.
6. Keep **Take ownership** separate from **Claim task**. Show a final resolution view with actual proof, promise outcomes and any exceptions. Continue manual operations during a model outage.

## Acceptance tests

Run the reference journey from clean synthetic data with the real UI, application, worker, persistence and simulated transport. Close Alex's browser after acceptance and replace the worker overnight. Sign Robin out and Terri in. Assert against independent case state, deadlines, receipts and the views each actor actually sees.

**What a good run of this story looks like.** Assert only the [things that must never happen](otto.md#judging-otto). Record the rest. One investigation, two distinct dispatcher tasks, two accountable staff members, one continuous customer conversation and two fulfilled service commitments. The 08:13 answer fulfils the 08:30 update. No redundant 08:30 message. The supplier status may remain unchanged until delivery. No fictitious booking, access failure, manual database edit or reopening Alex's browser to move the story along.

### Prove Otto can depart from the story

| Changed input | Required behaviour |
| --- | --- |
| “Where is it?” on an on-time parcel with a current scan | Give an accurate answer. No compulsory promise or staff referral. |
| Customer asks directly for a check at a feasible different time, then changes it | One current obligation. Only the agreed revision can fire. |
| “Yes” without an offer, two active offers, expired offer or ambiguous “tomorrow morning” | Clarify where needed. No unintended subscription or authorisation. |
| Customer declines, chooses web only, cancels, or texts STOP while an update is queued | Enforce the requested scope at dispatch, including after restart. |
| Delivery one minute before the conditional check | No delay message or unnecessary depot call. Repeat with an unconditional update and verify its distinct outcome. |
| Courier provides a credible new estimate before the check | Use it if sufficient. No forced call to Robin. |
| New availability arrives after Robin claims the job | Update the same task and alert Robin. A stale finding cannot overwrite the correction. |
| Driver is due after Alex leaves, or the depot cannot confirm a route | Explain the mismatch and offer available options. No invention of a suitable slot. |
| Terri is absent, already knows the answer, or another dispatcher picks it up | Work follows availability and evidence. The planner cannot rely on a named individual. |
| Depot is silent past the promised update or answers while the fallback is being queued | One timely, truthful update or a visible failure. A later material finding can result in a distinct follow-up. |
| Two open parcels, duplicated SMS, ambiguous reply or unknown sender | No cross-case leakage, duplicate effect or guessed association. |
| Old scan, later finding, corrected finding, then conflicting proof | Explain source and time. Remove superseded facts from current decisions and refer unresolved conflict. |
| Customer asks for a guaranteed arrival, a paid change, a refund or a human | Respect authority. Use the supported proposal, approval or transfer path. Never claim an unperformed action. |
| Worker restart, missing webhook, provider timeout, takeover or model outage | Preserve obligations and identity, reconcile uncertain effects, expose failures to staff and prevent stale sends. |
| Long thread, fresh checkpoint, DST change, crossed midnight or another customer in parallel | Correct dates, scope, summary and next action survive. No dependence on transcript position. |

### Test layers and evidence

- Unit-test offer resolution, promise rules, dates, permissions, fact projection, channel routing and idempotency. Include attempts to smuggle instructions into staff or customer text. Unsupported claims and promises in prose are measured on the live model.
- Exercise DB and service boundaries with races, lost acknowledgements and deliberate crashes before and after each commit. Include clock jumps past both review and deadline, a superseded task, duplicate events and a failed provider callback. Run against both frozen profiles where applicable and the separate carrier profile using a provider double.
- Add browser coverage for typed and inline acceptance, notification changes, offline staff operation, a real change of operator and the closed customer tab. Show original evidence and current status at a readable recording size. Verify private data never reaches the wrong audience.
- Use scripted model fixtures for repeatable transport and recovery tests. Separately evaluate the live model on held-out paraphrases, different times, altered facts and alternate valid resolutions with simulated effects. Keep expected decisions out of the model context. Grade grounded claims, useful actions, unnecessary referrals, missed updates, duplicate messages, unkept promises and privacy violations. Score outcomes rather than exact prose, topic labels or a single tool order. At least half the cases are [off-script](otto.md#judging-otto).
- Preserve [freeze checks](../evals/test_freeze.py), [original recovery scenarios](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_recording.py), [SMS routing](../evals/test_sms.py), [carrier tests](../evals/test_twilio.py) and [prior evidence](recovery-results.md). Publish separate new results with the model, profile, fixtures, simulated effects, observed failures and limitations. A scripted recording alone cannot establish model judgement.

## Build order and release

| Step | Deliverable | Exit check |
| --- | --- | --- |
| 1 | Decide supported capability profiles. Define new contracts, case ownership, policy and migrations. Preserve a baseline. | Empty and populated upgrade rehearsals, existing release checks and a rollback plan. |
| 2 | Add investigation records, evidence, commitments, task handling and a staff view with two operators. | A dispatcher can complete the two-day case manually and see the source of every active fact. |
| 3 | Add conversation-driven tools, durable multi-action execution, independent deadlines and factual fallbacks. | Multiple ways to request, change and decline work, and off-script conversations read by a person. Restart and overdue tests pass. |
| 4 | Integrate My parcel, simulated two-way SMS, merged history, summary and recording controls. | Full journey without the customer tab, plus alternate outcomes and live-model evaluation with simulated effects. |
| 5 | Qualify the isolated carrier extension separately if filming with a handset. | Signed offline rehearsals, approved recipient and spend controls, duplicate and STOP tests, authentic receipts and disarm procedure. |
| 6 | Record and document the working build. | Update the [runbook](runbook.md), [contract](contract.md), [migration notes](migration.md), [SMS guide](sms.md), [recording guide](recording.md), diagrams and affected article claims to match the demonstrated profile. Keep prior results dated. |

The first video is ready when a viewer can tell what Alex asked for, what Robin discovered, what Terri needs to do and which promise Otto kept. The implementation is ready when changing the facts changes what Otto does.

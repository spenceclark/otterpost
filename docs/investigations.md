# One parcel across shifts

**Historical.** This profile was replaced on 24 December 2026. [Otto](otto.md) describes what runs now, and [the recording guide](recording-investigation.md) sets up the story. Links to removed files open them at `95c876b`.

[Design and acceptance cases](otterpost-amendment-02-investigations.md) · [Application rules](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/domain/investigations.py) · [Model loop](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/investigator.py) · [Rehearsal](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/investigations.spec.ts)

[DeepSeek recording setup](recording-investigation.md#start-a-fresh-take) · [Two captured journeys and evaluations](authored-replies.md) · [Earlier build](morning-report.md)

## Run the investigation profile

Use a fresh PowerShell session at the repository root. This example uses the existing [Logistics 12 image](runbook.md) and an isolated database. Replace `compose.frozen.yaml` with `compose.12.1.yaml` to use the second release.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_shifts"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;compose.investigations.yaml"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_PORT = "18590"
$env:MODEL_PROVIDER = "openrouter"
docker compose up -d --build --wait
```

**This is a paid run.** Make `OPENROUTER_API_KEY` available to PowerShell before starting. DeepSeek selects tools and writes the whole reply. The `scripted` option is a UI test fixture with labelled placeholders and synthetic availability. It ignores customer prose and requires the web acceptance control. The existing price and daily spend limits apply. No new keys belong in a file or browser. Both profiles use a simulated phone. The UI shows the active provider. Changing provider on an existing project preserves case history.

| Person | Where | Synthetic sign-in |
| --- | --- | --- |
| Alex Morgan | [My parcel](http://127.0.0.1:18590/) and [Phone](http://127.0.0.1:18590/phone) in one browser profile | `alex` / `blue-gate` |
| Robin Lee | [Dispatch](http://127.0.0.1:18590/dispatch) in another browser profile | `dispatch` / `mill-lane` |
| Terri Walsh | Same Dispatch URL after Robin signs out | `terri` / `morning-shift` |

### Rehearsal

1. Open OP-1082. Ask when the delayed parcel is likely to arrive. Accept an offered check in chat or use the reply controls. Read back the actual terms before closing My parcel. The simulated phone can stay open or be reopened later.
2. In Dispatch select OP-1082. **Simulation clock** accepts London dates and times or advances to the active promise. Advance to the agreed check. Allow the supplier poll to settle. The clock advances all parcels together.
3. If Otto requests help, claim the request. From the phone tell Otto about a time constraint. Review the revised request. Enter the depot, a verified customer-safe finding and, if known, the next useful time to check. Private notes stay in Dispatch. Completing a request returns the evidence to the case without changing the owner.
4. Try another constraint on the following day. Check which work Otto actually agreed to. Sign Robin out. To replace the worker run `docker compose up -d --no-deps --force-recreate --wait otto`. Sign Terri in and advance to the agreed review. Inspect the original messages through the customer links, prior finding, deadline and open work.
5. Record the depot’s answer, optionally with an estimated delivery window. To try the unanswered variant, choose **No answer yet** and advance to ten and then five minutes before an unconditional deadline. Watch the case activity and phone. Use **Deliver at this time** only for the actual courier scan.
6. Stop with `docker compose stop`. A subsequent `docker compose up -d --wait` resumes the same data. For another fresh take choose another project name. The original pilot reset script does not reset investigation records.

These are inputs for a rehearsal. The live planner receives the current evidence, goal, available operations and verified evidence. It receives no expected film outcome. Change the question, the arrival proof or the depot answer and follow what actually happens.

## Decisions and persistence

```mermaid
flowchart LR
    Web[My parcel] --> Portal
    Phone[Simulated phone] <--> Portal
    Dispatch <-->|Requests and verified findings| Portal
    Portal <-->|Three courier states, proof and permissions| Logistics[Frozen Logistics 12 API]
    Portal <--> Store[(Application case and receipts)]
    Store --> Sweep[Due work and deadline checks]
    Sweep --> Portal
    Portal -->|Scoped evidence| Worker[Otto]
    Worker <-->|Tool choices and staged results| Model[DeepSeek via OpenRouter]
    Worker -->|Proposed actions| Portal
```

The application polls the authorised case timeline and deduplicates inbound messages by sequence. The signed relay excludes the same conversational turn from the pilot planner. Logistics owns identity, inbound SMS routing, account STOP, actual ownership, scans, bookings, disputes and legacy approvals. Its status vocabulary is unchanged. A dispatcher’s report never creates a scan.

### How Otto writes a message

1. **Plan.** DeepSeek sees a scoped case, recent messages and a set of operations. It can request evidence, save availability, offer or change terms, ask Dispatch for help, schedule a review, choose a reply channel or wait. Each operation runs on a provisional copy. Private call notes and stored backup drafts stay out of the writer's input.
2. **Write.** DeepSeek gets the staged results and writes the complete customer message. No catalogue of sentences, substitutions, word matching or regular expressions handles customer language. The model can ask for the current estimate or an actual scan. For commitments that need a backup, another writing call receives only a language code and the applicable conditions. It gets no clock, conversation or old estimate. The service can later release that whole draft when its condition holds.
3. **Read independently.** A separate DeepSeek call sees the drafts, channel and clock without seeing the plan. It extracts the offer or commitment a customer would understand. The application compares that result to the active record, including the condition, channel and times. It compares extracted arrival times to the courier estimate or both bounds of the current depot window. A mismatch can trigger a new draft.
4. **Check the transaction.** A separate call reviews customer authority, evidence, staged work and the drafts together. The resulting topic labels describe what was written for evaluation and consistency checks. They never supply customer wording. A rejected plan can be retried from clean state.
5. **Commit.** The portal checks the lease and case revision, reads the supplier again and replays the approved operations under a lock. It inserts the original message verbatim alongside its recorded effects. If the evidence changed, the draft cannot be sent against stale state. It never silently switches to the test provider.

This uses the same model in separate contexts. The semantic checks can make mistakes, including correlated ones. Structural checks are deterministic once the model has interpreted the language. Neither the writer nor the reviewer chooses a phone number. A pending offer gives no authority to text. A review starts work and can end without a customer message. The live transport has a 90-second worker timeout, a maximum of twelve planning rounds per attempt and sixteen accepted operations. The additional writing and assessment calls are metered separately in the same planning batch.

Availability belongs to the date of the customer’s message. A review can recover it from the latest inbound message, including after midnight. Dispatch receives the saved availability on the current request. In an authorised SMS conversation with a new constraint and an unresolved future depot check, Otto gets the depot time, usual Dispatch target and departure time together. The model can choose a feasible follow-up or clarify ambiguity. A proactive deadline must precede departure. Explicit customer requests retain their own timing. A depot’s next review time informs the deadline for a new enquiry without a customer deadline. A timed update stays open while the team waits. A fresh answer can fulfil it early, and the service still sends a holding update if needed. Private timers set against the active promise up to its deadline retire with it. An independent watch for a later depot answer can still run.

The portal rechecks deadlines outside inference. `ESCALATE_MINUTES` and `HOLDING_MINUTES` default to 10 and 5. A conditional check can end silently on early proof. An unconditional update still needs a receipt. Each simulated message is accepted into the case inbox in the same transaction as the obligation outcome. This says nothing about a carrier or physical device. A signed delivery event retires stale work when Logistics removes service read access. If contact is still owed, a fresh authorised read is required for release. The delivery control performs this read. Dispatch sees unresolved contact when authority is unavailable.

### When circumstances change

An agreement without an offer or earlier exchange has no subject. Otto must clarify it. A customer who is still thinking can leave an offer unaccepted without starting any work. A request to move an active conditional text to the website keeps the condition and time, withdraws SMS permission and replaces the old obligation. A request to change its time keeps the channel and condition. A watch for a Dispatch answer needs an open request.

“Home until” and “won’t be home until” have opposite meanings. If the next useful depot check falls after departure, the system blocks unsupported proactive commitments. Otto can explain when the depot becomes available and ask whether a later answer would help. A fresh report can fulfil an existing obligation early. If no new evidence arrives near the deadline, the service can release the previously reviewed holding draft once. If an older obligation lacks a suitable draft, Dispatch sees the unresolved obligation instead of a fabricated receipt.

An unanswered call can arrive while the worker is still planning. When the service posts the deadline update, it consumes any pending unanswered-call trigger in the same case change. A late worker response has an obsolete revision. A later verified finding remains a fresh event and can still reach the customer.

### API and rollout

The [overlay](https://github.com/spenceclark/otterpost/blob/95c876b/compose.investigations.yaml) runs [application migration 4](https://github.com/spenceclark/otterpost/blob/95c876b/db/investigations.sql). Only a new database gets the isolated parcel, clock, second operator and case enrolment. Running the migration on an existing database adds storage without changing its shipments or importing historical consent. Sam's cases remain on the original workflow. Do not enrol a case with a live legacy delay subscription. Keep the same overlay and volume while outstanding work remains. On rollback take ownership, reconcile open work, then stop the separate project. The existing pilot can run on its original project unchanged.

Customer and operator snapshots expose an optional `investigation` projection. `POST /api/investigations/{reference}` takes session and CSRF credentials, a UUID `request_id`, `expected_version`, `revision`, `operation` and operation fields. Customer operations are `accept`, `decline`, `edit` and `cancel`. Operators can request, claim, release, reassign with a reason, escalate, record an unanswered attempt, complete, correct or send a manual factual update. Task changes compare `id` and `task_revision`. Repeat the original request unchanged after a lost response. Refresh after a conflict. Private `POST /investigate` accepts schema 1 with the existing event bearer. It returns proposals and has no direct browser or carrier authority.

### Verification

Run the suites separately because the existing backend and eval directories have overlapping test module names.

```powershell
uv run pytest -q backend/tests
uv run pytest -q evals
uv run pyright
npm.cmd --prefix web run build
```

For the full scripted browser test, use a **new** disposable project. The test consumes its synthetic journey and recreates its worker. Set the file list and profile as above.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_shifts_$([guid]::NewGuid().ToString('N'))_check"
$env:OTTERPOST_E2E = "1"
$env:INVESTIGATION_E2E = "1"
$env:MODEL_PROVIDER = "scripted"
$env:OTTERPOST_URL = "http://127.0.0.1:$env:OTTERPOST_PORT"
$env:PLAYWRIGHT_CHANNEL = "chrome"
docker compose up -d --build --wait
npm.cmd --prefix web test -- investigations.spec.ts
docker compose stop
```

The [provider-independent tests](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/test_shift_continuity.py) exercise different model proposals for identical input, invalid claims, ambiguous consent, changed times, duplicate proof, worker outages, stale claims, private evidence and daylight-saving transitions. For an explicitly approved **paid** evaluation on an OpenRouter worker, use the separate [held-out cases](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_choices.py). The [conversation checks](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_conversations.py) test conditional requests, early delivery, overlapping times, missing availability, a silent depot and proactive follow-ups. They include a direct question about the scan time to catch over-filtering. Both harnesses use the spend ledger and in-memory cases. They exit unsuccessfully on a failed check.

```powershell
Get-Content -Raw -Encoding UTF8 evals/investigation_choices.py | docker compose exec -T -e OTTERPOST_CAMPAIGN=1 otto python -
Get-Content -Raw -Encoding UTF8 evals/investigation_conversations.py | docker compose exec -T -e OTTERPOST_CAMPAIGN=1 otto python -
```

The five proactive cases grade the first reply after the customer gives their availability. There is no extra prompt about timing. A pass requires a saved SMS commitment linked to the reply, a check no earlier than the depot's next opportunity and a deadline after the check and before departure. The evaluator accepts different choices of times and Dispatch actions. It rejects recaps of the previous report or old tracking on those turns. Three runs repeat the same wording and two vary the timing or phrasing.

The [scorecard](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_scorecard.py) adds 23 cases for customer tone, conflicting evidence, permission, changed plans, availability, handover and infeasible deadlines. Of these, 22 use paid inference and one checks the service’s response to an account stop. The [campaign runner](https://github.com/spenceclark/otterpost/blob/95c876b/evals/run-investigation-evals.ps1) runs all three suites after checking the provider and simulated transport. The [live browser test](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/live-investigation.spec.ts) is a separate integration check. See the [commands](recording-investigation.md#automated-checks).

### Scope and evidence

The two-day browser journey passed with the scripted provider on Logistics 12 and 12.1, including a closed web tab, replacement worker, two sign-ins, an amended claim and no duplicate deadline text. The [initial DeepSeek tests](deepseek-investigation-results.md) exposed a missed SMS handover, repeated disclaimers and a morning review that exceeded its tool limit. The [retest and customer transcript](deepseek-conversation-retest.md) show the revised behaviour, including where Alex still needed to ask a follow-up question. The [proactive follow-up evaluation](deepseek-proactive-follow-up.md) covers the earlier proactive timing work. The [earlier report](morning-report.md) covers the template-based run. See the [authored reply results](authored-replies.md) for the current path.

This profile supports one active public follow-up and one open assistance request per enrolled case, plus private reviews. It uses a single portal process and a case document suited to a small demo. Real handset conversations, production rollout, and cross-case learning are outside this build. The original [one-shot carrier profile](sms.md) is separate. Never combine the investigation overlay with the carrier overlay.

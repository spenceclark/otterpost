# OtterPost build order

Start with the observable outcomes in [the recording story](../otterpost-spec.md#2-the-story-to-record). Each milestone keeps earlier scenarios green. Section 10 of the spec defines completion.

## Starting point

The local build seeds one case for Alex and two for Sam. The customer's opt-in authorises one check. The scripted model prefers ETA + 30 minutes. OpenRouter can choose from the intervals allowed by the current clock. One Postgres transaction queues a due text, another rechecks eligibility and records a simulated receipt. The customer and Dispatch pages subscribe to separate, authorised event streams. Replacing the API preserves the sessions, clock and timeline.

**Phase 2B is implemented.** [Otto's graph](../backend/otterpost/agent/langchain/README.md) runs with a scripted model by default or DeepSeek through OpenRouter. The [typed contracts](../backend/otterpost/domain/contracts.py) define principal, case, event, plan and receipt fields. The [snapshot](../backend/otterpost/domain/promise.py) includes a control version. The local accounts and deadline policy are synthetic. Keep the demo on loopback.

### Current interfaces

- `GET /api/session` returns the signed-in role, visible references and CSRF token. Resolve customer requests through `/api/me/parcels/{reference}` and operator requests through `/api/dispatch/parcels/{reference}`. Mutations require the session token in `X-CSRF-Token`. Consent and demo commands require the last observed `expected_version`.
- `POST /api/me/parcels/{reference}/messages` accepts `request_id` and `body`. One transaction stores the request receipt, shared timeline entry and pending inbox event. The server-generated receipt ID doubles as the event ID. Retry identical content under the same request ID to recover that receipt. A conflicting reuse returns HTTP 409.
- Dispatch notes are stored only in the restricted timeline and have no inbox event. Build agent context from shared entries and authorised facts. Keep the full operator snapshot out of prompts.
- The customer and Dispatch views refresh their snapshots when the stream changes. The `pending_messages` count includes queued and claimed web messages. Both pages show committed updates. Delivered cases accept private notes and close the customer composer.

### Phase 2A · Live queue and depot push

- [Dispatch queue](../backend/otterpost/adapters/queue.py) ranks cases using current delivery evidence, commitments, ownership and queued or failed work. A failed attempt asks Dispatch to check access. Claiming or returning a human task belongs to Phase 3.
- [Event stream](../backend/otterpost/api/events.py) serves `GET /api/events`. Transactional triggers assign a cursor per account. Reconnecting with `Last-Event-ID` replays up to 128 entries. Initial connections, missing history and invalid or distant cursors get a `snapshot` signal. The browser reads fresh state without repeating any writes. The server rechecks the session on each read and releases the database connection before waiting.
- [Depot intake](../backend/otterpost/adapters/courier.py) records the occurrence and arrival times, decisions and duplicate counts. A verified scan takes the same case lock as the outbox. Delivery cancels pending commitments, suppresses queued texts and retires obsolete work. A late event cannot reopen the case.
- [Disposable checks](../README.md#disposable-integration-checks) cover signed requests, replay after replacement, customer isolation, logout, cancellation after queueing and browser updates.

### Phase 2B · Last-mile polling and morning review

- [Partner service](../backend/otterpost/simulation/partner.py) serves the latest revision over internal HTTP. Dispatch can stage proof without changing the shipment. The [poller](../backend/otterpost/runtime/tracking.py) leases due shipments in Postgres, performs HTTP outside the transaction and rechecks its token before advancing the cursor. The same evidence rules handle depot pushes and partner pulls. Material partner changes are recorded as `tracking.changed`.
- [SMS dispatch](../backend/otterpost/runtime/timers.py) waits for due tracking checks. A failed poll retries twice on real time. After that, Dispatch sees an outage and the next simulated five-minute tick can recover the shipment.
- [Morning reviews](../backend/otterpost/runtime/reviews.py) enqueue one `review.due` per eligible case and London date. The [schedule functions](../db/migrations/007_tracking.sql) select the latest 08:00 occurrence since case opening. Obsolete batches are superseded. Reviews use committed facts and leave a private decision without inference or customer contact.

### Durable processing in 1C

1. [Claim](../backend/otterpost/runtime/batches.py) selects one unlocked case with eligible work. The first web message opens a two-second window. Group at most 16 contiguous messages from that actor, stopping before a timer or consent request. Persist membership, a thread ID and a run marker before releasing the transaction.
2. [Two workers](../backend/otterpost/runtime/worker.py) run the [planner](../backend/otterpost/agent/langchain/planner.py) outside the business transaction. The graph has its own Postgres checkpoint pool. Each worker renews a 15-second lease every five seconds during a long call. The harness projects tracking facts and stages an acknowledgement or a proposed check time, with limits of eight model turns, twelve tool calls and 90 seconds.
3. [Commit](../backend/otterpost/runtime/commit.py) rechecks authority, expiry, lease generation, batch, control version and ordered event IDs. A reply or outbox intent and its completion markers commit together. Retries preserve the batch and start a fresh thread generation. Three failed planner attempts leave a Dispatch-only review entry.
4. [Timer and outbox](../backend/otterpost/runtime/timers.py) work is separate from chat. A single occurrence per commitment generation enters the inbox. Cancelling and opting back in increments the generation. Dispatch checks consent, ownership, delivery and deadline again before writing a simulated receipt.

The [recovery probe](../evals/runtime_probe.py) runs with the test API stopped. One container exits after checkpointing Alex’s proposal and committing Sam’s. Another forces lease expiry and recovers the completed proposal without rerunning the model. The normal stack stays running. The probe also checks failed plans, interrupted commits, stale occurrences and withdrawal after queueing.

## Recommended sequence

| Order | Build | Evidence before moving on |
| --- | --- | --- |
| 1A · Case and authority | Add customer and operator logins, server-side scope, CSRF and rate limits. Define event envelopes, actor, audience, evidence references, control version, stable batch and action keys. Agree the read snapshot, proposed changes and receipt shapes. Split case access from the fixed demo IDs. | A second customer cannot see Alex’s shipment. Retrying a web message returns its original reference. A private note cannot enter the customer projection. |
| 1B · Durable processing | Add inbox, case sessions, run markers, ordered batches, renewable leases and generation fencing. Commit validated intents, timeline and outbox in one transaction. Schedule by commitment generation. Keep provider calls outside database transactions. | Two workers compete. A killed worker can be reclaimed and the stale one cannot commit. Withdraw consent between queue and dispatch. Restart before and after commit. |
| 1C · First real run | Connect chat to the inbox. Add the allowlisted Deep Agents harness, scoped tools, OpenRouter adapter, isolated Postgres checkpointer, bounded retries, scripted test model and redacted LangSmith tracing. Reconcile checkpoints with batch markers before retry. Keep the fixture adapter available for CI. | The live model picks a valid time. Close the tab, replace the container, restore the thread, send one simulated delay text and find its trace. Advance to the stored deadline even if it differs from 18:30. |
| 2 · Working desk | Add multiple cases, authorised SSE with replay, real Dispatch queue, signed courier push, five-minute poll and London daily review. Let fresh delivery evidence supersede queued work. | Replay the 18:29 delivery and duplicate stale scans. No text, no reopened case, no inference on unchanged polls. Check both UK clock changes and concurrent schedulers. |
| 3 · Human intervention | Add assistance tasks and findings first. Then bind one premium booking proposal to a native interrupt and reviewer. Add ownership transfer, handback, booking receipts and conflicting evidence handling. | Restart during a claim and an approval. Another case progresses. A stale decision or takeover during inference cannot trigger a booking. |
| 4 · External channels | Harden hosted settings and migration permissions, deploy the image by digest, verify TLS and recovery. Add signed Twilio callbacks and opt-out, ambiguity handling, allowlist and spend caps. Build the separate A2A refund desk client. | One explicitly armed text and a routed reply. No guess with two cases. Reconcile uncertain receipts without a blind retry. Check peer isolation over HTTP. |
| 5 · Evidence and memory | Complete the failure matrix, force context compaction and rollover, add reviewed guidance changes, replay held-out cases and compare outcomes. | Record the denominators, costs, failures and unresolved cases. Publish only reviewed changes with passing regression checks. |

## Parallel work for the next iteration

**Next up is Phase 3A.** Start with Dispatch assistance requests and findings. Keep ownership transfer and premium booking approval separate until task claims and returns survive worker replacement.

| Stream | Can start independently | Integration dependency | Suggested ownership |
| --- | --- | --- | --- |
| Runtime | Task states, claim expiry and idempotent findings | Shared task and event contracts | `db/`, `runtime/`, Postgres adapter |
| Agent | Define the evidence required to request help and resume with a finding | Commit checks and task references | `agent/`, `skills/`, agent tests |
| API and web | Claim and return actions, private findings and pending states | Task contracts and operator authorisation | `api/`, `web/`, browser tests |
| Courier | Extend the internal fixture with slots and booking receipts | Agreed booking and reconciliation fields | `simulation/`, `adapters/` |
| Evaluation | Competing claims, stale returns, restart during assistance and unrelated case progress | Running task implementation | `evals/`, scenario tests |

Paths in the table for Python packages are relative to `backend/otterpost/`. One integrator should own shared domain types, migration numbers, Compose and dependency updates. Merge interface changes first, then producers and consumers. Regenerate lockfiles after combining dependency edits.

## One checkout or multiple worktrees

**One checkout** works for disjoint edits such as guidance, a new courier stub, a browser component and a scenario fixture. Share one running stack for read-only checks. Run state-changing scenarios serially. The views live in `web/src/Customer.tsx` and `web/src/Dispatch.tsx`.

**Separate worktrees** help when developing the runtime and the agent with different Python dependencies or running competing replacement tests. The current workspace uses the root checkout for `codex/runtime` and isolated `.worktrees/agent` and `.worktrees/web` checkouts for the two feature branches. They were created from the 1A baseline and integrated into `codex/runtime`. Update the feature branches from the integrated baseline before starting work that depends on 1C.

For a fresh clone with no existing feature branches, equivalent sibling worktrees can be created as follows.

```powershell
git worktree add -b codex/runtime ../otterpost-runtime HEAD
git worktree add -b codex/agent ../otterpost-agent HEAD
git worktree add -b codex/web ../otterpost-web HEAD
```

In each checkout run `uv sync --locked` and `npm ci --prefix web`. Use separate Compose project names for separate volumes and ports for separate listeners. Example for the runtime checkout:

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_runtime"
$env:OTTERPOST_PORT = "8011"
$env:OTTERPOST_URL = "http://127.0.0.1:8011"
docker compose up --build --wait
```

Use `otterpost_agent` on 8012 and `otterpost_web` on 8013. Set the matching `OTTERPOST_URL` for Vite and Playwright. Run destructive recording checks only on the separate disposable projects described in the [README](../README.md). Worktrees isolate files. They share the Docker daemon and any external accounts.

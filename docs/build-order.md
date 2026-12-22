# OtterPost build order

Start with the observable outcomes in [the recording story](../otterpost-spec.md#2-the-story-to-record). Each milestone keeps earlier scenarios green. Section 10 of the spec defines completion.

## Starting point

The local build seeds an open case each for Alex and Sam. A scripted opt-in stores one check at ETA + 30 minutes. One Postgres transaction queues a due text, another rechecks eligibility and records a simulated receipt. The customer and Dispatch pages poll distinct views. Replacing the API preserves the sessions, clock and timeline.

**Phase 1A is in place for the local demo.** The [typed contracts](../backend/otterpost/domain/contracts.py) define principal, case, event, plan and receipt fields. The [snapshot](../backend/otterpost/domain/promise.py) includes a control version. The local accounts and deadline policy are synthetic. Keep the demo on loopback.

### Handoff to 1B

- `GET /api/session` returns the signed-in role, visible references and CSRF token. Resolve customer requests through `/api/me/parcels/{reference}` and operator requests through `/api/dispatch/parcels/{reference}`. Mutations require the session token in `X-CSRF-Token`. Consent and demo commands require the last observed `expected_version`.
- `POST /api/me/parcels/{reference}/messages` accepts `request_id` and `body`. One transaction stores the request receipt, shared timeline entry and pending inbox event. The server-generated receipt ID doubles as the event ID. Retry identical content under the same request ID to recover that receipt. A conflicting reuse returns HTTP 409.
- Dispatch notes are stored only in the restricted timeline and have no inbox event. Build agent context from shared entries and authorised facts. Keep the full operator snapshot out of prompts.
- Start the next worker with pending events ordered by case sequence. Persist a stable batch ID before inference and validate the control version and lease generation on commit. The existing simulator processes only due texts. The plan and receipt types are contracts for the next worker, with no model invocation or checkpoint storage yet.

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

**Start 1B next.** Runtime owns the critical path. The agent and UI can develop against the 1A contracts and tests while the worker is being built. Wire up 1C only after the fenced commit exists.

| Stream | Can start independently | Integration dependency | Suggested ownership |
| --- | --- | --- | --- |
| Runtime | Design the crash tests and batch state transitions now | 1A identifiers and control version | `db/`, `runtime/`, Postgres adapter, migration test data |
| Agent | Scripted tool contract, provider capability test, guidance, trace redaction now | 1A snapshot and proposed changes, then 1B commit and recovery | `agent/`, `skills/`, model adapter, agent tests |
| API and web | Separate the two page components now. Build login, chat and queue against fixture responses | 1A actor and read contracts, then inbox and timeline | `api/`, `web/`, browser tests |
| Courier and SMS | Build deterministic HTTP doubles and inject duplicate scans and uncertain sends now | Event and receipt shapes, then 1B intake and outbox | New adapter modules and `simulation/` subpackages |
| Evaluation | Add ordered stories and graders for crashes, silence and customer isolation now | Real runner and channel receipts for full replay | `evals/`, scenario-specific tests, CI |

Paths in the table for Python packages are relative to `backend/otterpost/`. One integrator should own shared domain types, migration numbers, Compose and dependency updates. Merge interface changes first, then producers and consumers. Regenerate lockfiles after combining dependency edits.

## One checkout or multiple worktrees

**One checkout** works for disjoint edits such as guidance, a new courier stub, a browser component and a scenario fixture. Share one running stack for read-only checks. Run state-changing scenarios serially. Split `web/src/main.tsx` into customer and Dispatch files before two people edit the views.

**Separate worktrees** help when developing the runtime and the agent with different Python dependencies or running competing replacement tests. A worktree starts at a commit. Include the scaffold, spec revisions and referenced artwork in the shared baseline before branching. From the root of that baseline, for example:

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

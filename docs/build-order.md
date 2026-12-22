# OtterPost build order

Start with the [three recording scenes](otterpost-spec.md#2-the-story-to-record) and [local runbook](../README.md). The [migration inventory](migration.md) maps the prior Python prototype to the split implementation. [The API change log](contract.md) separates the language port from changes to integrate Otto.

## Integrated baseline

1. **The independent desk.** ASP.NET Core serves React, signs in customers and operators, scopes snapshots and event streams, checks consent, records staff replies, fires conditional checks and owns the operational outboxes. The manual browser test must work with no Python process.
2. **Otto through HTTP.** An authenticated subscriber commits incoming events. Two workers take leases by case. A typed client reads current assigned facts and submits durable, versioned commands. The platform alone publishes a customer promise. Replace Otto before the deadline and check for one simulated receipt.
3. **Working queue.** Signed depot events and five-minute tracking polls share the same locked evidence handler. New proof can cancel queued texts. Otto owns the 08:00 London review. Staff can claim assistance, return a finding, approve a specific proposal, take ownership and explicitly return it.
4. **Failure drills.** Exercise expired claims, lost responses, interrupted premium review, missed schedules, changing authority, customer isolation, replay and no direct operational SQL. Run the upgrade test before moving populated databases.

## Next parallel work

| Stream | Can start independently | Depends on |
| --- | --- | --- |
| Platform | Reconciliation console for uncertain courier results, operator feedback and overdue escalation | Stable receipt IDs and assigned case API |
| Channels | Twilio signature verification, STOP, ambiguity, segment budget and a single armed destination | Dedicated staging account and explicit live-send gate before delivery |
| Otto | Versioned guidance, context rollover and reviewed memory | Held-out evaluation fixtures before promoting any change |
| Peer | Extend the scoped refund fixture with Agent Card discovery and SDK interoperability | Pin the A2A binding and test a second peer identity |
| Hosting | Harden both images and migrations for private networking, TLS and rotation | Disable simulator controls, remove fixed fixture credentials and verify backup restore |
| Evaluation | Add long transcripts, referral quality, live comparisons and repeated recovery campaigns | Publish measured results only after collecting denominators |

Keep one owner for each migration number, API schema and external effect. Separate worktrees are useful for the .NET platform, Python harness and web changes. Use a distinct Compose project, host port and test URL for each. Existing 1B worktrees predate the split. Update from the integrated branch before relying on them.

For a fresh clone with no existing feature branches, equivalent sibling worktrees can be created as follows.

```powershell
git worktree add -b codex/runtime ../otterpost-runtime HEAD
git worktree add -b codex/agent ../otterpost-agent HEAD
git worktree add -b codex/web ../otterpost-web HEAD
```

In each checkout use .NET 10 and run `uv sync --locked` and `npm ci --prefix web`. Use separate Compose project names for separate volumes and ports for separate listeners. Example for the runtime checkout.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_runtime"
$env:OTTERPOST_PORT = "8011"
$env:OTTERPOST_URL = "http://127.0.0.1:8011"
docker compose up --build --wait
```

Use `otterpost_agent` on 8012 and `otterpost_web` on 8013. Set the matching `OTTERPOST_URL` for Vite and Playwright. Run destructive recording checks only on the separate disposable projects described in the [README](../README.md). Worktrees isolate files. They share the Docker daemon and any external accounts.

# Migration inventory

The independent platform is an experiment built alongside Otto. Baseline commit 3a5455c includes the 2B implementation and the relocated product brief. See the [legacy OpenAPI capture](phase2b-openapi.json), [spec](otterpost-spec.md) and [runbook](../README.md). Paths below refer to that baseline in Git.

| Feature and previous code | Characterisation | Target owner and action |
| --- | --- | --- |
| React portals, art and Dispatch queue in web/src | web/tests/demo.spec.ts, 390 and 1280px | React **keep**, add manual work and outage controls |
| api/auth, cases, events and adapters/postgres | authority, intake, scoped queue, stream and browser tests | Platform **port** cookie, CSRF, limits, snapshots, SSE and notes |
| adapters/courier, runtime/tracking and simulation | signed replay, stale scans, outages, same-tick proof | Platform **port** webhook and poller plus separate HTTP fixture |
| runtime/timers, commitments and simulated SMS | restart, silence, replacement and consent | Platform **port** public deadlines, outbox, consent and receipts |
| agent/langchain, agent/harness and adapters/spend | planner, graph, limits, tracing and recovery | Otto **keep**, **wrap** projections and effects with HTTP |
| runtime/batches, worker and reviews | contention, UK clock and stale generations | Otto **port** to private state, preserve checkpoints and leases |
| api/main, runtime/commit and operational SQL inside Python | replacement and recovery probes | **retire after parity** with .NET handlers and local command journal |
| db/migrations/001–007, accounts and seed | seeded references, versions, receipts and threads | **keep** SQL lineage and IDs. Move agent tables without cross-store constraints |
| Staff replies, conditional promises, takeover, depot findings and bookings | manual UI, service contract and outage drills | Platform **port** shared effects, add missing staff operations |
| Live Twilio, signed inbound routing, A2A, governed learning, hosted rollout | longer walkthrough | **planned** after the split |

The old API exposed session, snapshot, queue, trace, command, note, message, webhook, SSE and health routes. The session supplied model mode, name, role, CSRF and references. Snapshots included parcel facts, control version, pending count and audience-filtered entries. Writes returned request and receipt IDs. SSE used snapshot, timeline, clock and expired with account-specific numeric positions. OP-1047 started at sequence 1 on 21 Dec 2026 at 14:00 UTC with the shared Depot entry “Your parcel is back out for delivery after yesterday’s delay.”

## Evidence from the split

A separate [HTTP refund fixture](contract.md#refund-desk-fixture) exercises peer intake. The port, wrappers and retirement above are complete for the 2B features. The Python portal handlers, simulated courier host, tracking worker, operational SQL and public timer were removed. The [contract comparison](contract.md) separates manual functionality from Otto-specific changes. There was no independent legacy vendor API.

| Check | Before | After |
| --- | --- | --- |
| Fast tests | 49 Python | 41 Python and 6 .NET |
| Compose and Postgres | 10 checks | 17 checks including real HTTP from the Otto client |
| Chrome | 3 journeys | Same 3 journeys plus [the desk with Python absent](manual-desk.png) |

Both builds, Ruff checks, Pyright and the frontend build passed locally. The recorded tests use synthetic identities, an accelerated London clock, simulated SMS and a simulated courier. The automation suite covers worker competition, process replacement, direct database denial, private notes, cross-account reads, expired approval, interrupted premium review, lost booking response and repeat delivery. A lost response produced one booking and one courier receipt.

### OP-1047 on 21 December 2026

The following combines separate fixture resets. Times reflect the simulator. The later SMS conversation and booking happened without advancing the clock again.

| London | Manual desk | Scripted Otto |
| --- | --- | --- |
| 14:00 | Alex asked where the parcel was. Robin Lee replied that the depot expected delivery by 18:00. | Alex opted in to a conditional delay text. |
| 14:00 | After Alex opted in, Robin chose 18:30. | Otto chose 18:30. |
| 18:30 | The check became due. Robin queued the text. One simulated receipt followed. | The due event led to one simulated text. Alex replied about the blue gate. |
| 18:30 | | A failed attempt opened a depot call. Staff returned verified access instructions. The courier confirmed Tuesday 22 December, 09:00–12:00. |

The same platform action recorded “I’ll check again at 18:30 and text you if it still hasn’t arrived. You can close this window.” The author changed from Robin Lee to Otto. Dispatch retained the finding privately.

In the outage drill, Robin took over and replied while Python was stopped. Delivery at 18:29 cancelled the check. The clock passed 18:30. After restart and two replays there was one original request in the inbox, zero simulated texts and ownership remained with the operator. A separate overdue drill left the parcel undelivered and the work visible to staff.

## Upgrade and rollback

[010](../db/migrations/010_sms.sql) retains existing outbox generations as simulated and adds notification IDs, provider receipts and a separate spend ledger. [011](../db/migrations/011_inbound.sql) adds inbound deduplication, pending replies and account opt-outs. The matched platform requires schema 11. Keep outbound disabled during migration. Existing simulator consent cannot authorise the new channel.

For a filming stack, preserve the database and avoid resetting fixtures while messages are outstanding. A reset retains provider intake keys, real opt-outs and spend, but removes case history and callback targets. Before a rollback, stop sends and reconcile provider activity since the backup. Restoring a snapshot can also roll back opt-outs, authorisations and spend. Restore these protections before enabling outbound again.

For an empty demo use a new Compose project and the [runbook](../README.md#start-locally). The recording reset is destructive to its fixture. Never use it as an upgrade step.

**Storage map.** Keep the existing operations schema name `otterpost` and SQL history 001–007. EF maps existing accounts. SQL remains the sole schema owner. [008](../db/migrations/008_platform.sql) moves the inbox, batches, runs, case sessions and inference ledger into `otto`, removes cross-service constraints, carries over lease generations, backfills trace references and mirrors outstanding inbox work as already delivered. Checkpoint rows stay in `checkpoints`. Otto's [own history](../db/otto.sql) starts at 1. There were no v7 approval tasks or pending native interrupts to transfer.

[009](../db/migrations/009_dispatch.sql) adds the dispute fields, task escalation time and decision feedback. Existing deliveries stay closed. On a disposable v8 database, the upgrade preserved the open task ID, status and deadline. The v7 rehearsal below also passes through 009. Use the matched platform and Otto builds so the subscriber can recognise feedback. A previous build cannot enforce the reopened dispute workflow. Reconcile open reviews and retain private feedback before any rollback.

**Rehearsals.** In a fresh shell, on an unused volume, run the following once.

```powershell
$env:COMPOSE_PROJECT_NAME = "otterpost_upgrade_check"
$env:OTTO_ENABLED = "true"
docker compose up --wait db
docker compose run --rm --no-deps migrate /db/rehearse.sql
```

The [rehearsal](../db/rehearse.sql) retained three thread IDs, case version 17, three timeline entries and the same generation 3 deadline at 18:30 UTC. No tasks appeared. Schema privilege checks passed. A separate populated v7 stack and the main idle demo gave these comparisons. Each value matched on both sides of its upgrade.

| Measurement | Populated rehearsal | Main demo |
| --- | --- | --- |
| Accounts / shipments | 3 / 3 | 3 / 3 |
| Case versions ordered by ID | 5, 4, 3 | 1, 1, 1 |
| Timeline entries / linked receipt IDs | 31 / 6 | 3 / 0 |
| Outstanding deadlines / simulated receipts | 0 / 1 | 0 / 0 |
| Checkpoint rows / thread mappings | 70 / 3 | 0 / 0 |

**Cutover.** In a fresh shell use the existing project name. Build first. Quiesce the old API, worker and courier fixture. Check pending inbox batches, due checks and SMS work with the migration login. Reconcile in-flight work against receipts before switching writers. Save the pre-upgrade totals above and take a private backup with a unique name.

```powershell
docker compose --profile otto build backend otto
docker compose stop backend partner
New-Item -ItemType Directory -Force .local-backups
docker compose exec -T db pg_dump -U otterpost -Fc -f /tmp/v7.dump otterpost
docker compose exec -T db pg_restore --list /tmp/v7.dump
docker compose cp db:/tmp/v7.dump .local-backups/pre-dotnet-v7.dump
$env:COMPOSE_PROFILES = "otto"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "scripted"
$env:LANGSMITH_TRACING = "false"
docker compose up --wait --wait-timeout 120
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health/ready
```

Compare the saved totals again before reopening traffic. The owner job runs [local.sql](../db/local.sql) then [otto.sql](../db/otto.sql) and creates two private credentials in the keys volume. Only the platform and Otto mount these read-only. An independent peer volume contains the refund fixture token. The partner starts after migration. The platform starts after the partner. The optional Python service also waits for checkpoint setup. Starting in manual mode deliberately transfers unresolved automated cases to staff and advances their versions. Explicit handback is then required.

**Recovery.** Keep one platform dispatcher active. Stop or replace Otto with the [scene commands](../README.md#3-pull-the-plug). Staff can take over at any time. Check the due queue, pending events and timeline before replay. For a lost command response retry the identical request ID and body. For an ambiguous courier response the platform looks up the booking ID. If marked uncertain, staff must check the provider record before arranging another delivery. Never resubmit with a fresh key just to clear a timeout.

**Rollback.** Fence both new applications and the partner, retain the upgraded volume and export any post-cutover receipts and customer updates. Restore the v7 archive into a **new** database. The following assumes the backup name above and a free project name.

```powershell
docker compose --profile otto stop otto backend partner
$archive = (Resolve-Path .local-backups/pre-dotnet-v7.dump).Path
git worktree add --detach ../otterpost-v7 3a5455c
Push-Location ../otterpost-v7
docker compose -p otterpost_rollback up --wait db
docker compose -p otterpost_rollback cp $archive db:/tmp/v7.dump
docker compose -p otterpost_rollback exec -T db pg_restore -U otterpost -d otterpost --exit-on-error --no-owner --no-privileges /tmp/v7.dump
docker compose -p otterpost_rollback exec -T db psql -U otterpost -Atc "SELECT max(version) FROM otterpost.migrations"
```

A separate restore of the main archive returned version 7, three accounts and three timeline rows. Reconcile post-backup changes with provider receipts and suppress already delivered work before starting the old stack. If a booking or decision cannot be represented safely, keep dispatch fenced and recover forward. Only after reconciliation run `docker compose -p otterpost_rollback up --build --wait` in the old checkout, then `Pop-Location`. The full reverse cutover was not performed.

## Hosted deployment plan

DigitalOcean App Platform and Supabase Postgres remain the intended example. This build is local only. It deliberately guards the demo environment and simulated SMS. Before hosting, replace fixture accounts and local credentials, remove public demo controls, enforce HTTPS, review logging and trace redaction, configure protected service addresses and rotate separate HTTP tokens. Keep database schemas private and require verified TLS. Use deployment jobs for the two SQL histories and a checkpoint-only setup login. Supply `OPERATIONS_DSN` to the platform and a separate restricted DSN to the simulator. Give only Otto `OTTO_DSN`, model configuration and tracing keys. Probe each service's own `/health/ready`. Route public traffic only to the platform. Test recovery with a private staging copy first.

Real SMS, live inbound routing and opt-outs, A2A SDK interoperability, reviewed long-term learning, hosted rollout and longer evaluations remain planned. No infrastructure was provisioned and no real text was sent.

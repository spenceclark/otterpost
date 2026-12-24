# Migration inventory

The [investigation overlay](investigations.md#api-and-rollout) adds application migration 4 and seeds its separate case only on a fresh installation.

## Upgrade and rollback

### Recovery upgrade and conditional rollback

Keep the original database, key volumes, command journal and partner receipts together. Back up each store and rehearse on a copy first. Fence new writes, stop Otto and the BFF, then stop the backend and partner. Verify the outcome of any in-flight SMS, approval or booking before reopening traffic. Start the matching Compose project with its original automation settings. The owner jobs apply [application 3](../db/application.sql) and [Otto 4](../db/otto.sql) on **either** vendor release. Rebuild both Python services together.

- Application 3 retains operation IDs, payloads, approval handles and receipts. It adds correlation parking, reconciliation times, rejection markers, trace context and failure resolution. Existing undelivered rows get a migration-time age estimate. A legacy orphan can be reconciled with its original key after the case changes. Review unresolved work in Dispatch before issuing another action.
- Otto 4 preserves timer IDs, generations, assignments and historical read totals. It replaces the private timer and inbox occurrence keys to include assignment. Claim versions, due attempts and successive unknown reads start at zero. A pre-upgrade superseded timer stays historical. For a stranded public promise check the timeline and provider outcome, take ownership and explicitly hand back if still appropriate. A handback recreates the private check from current facts.
- The [12.1 overlay](../compose.12.1.yaml) also installs the [partner table](../vendor/12.1/partner.sql) before partner startup. Only the partner runtime can read and insert the closed operation IDs. The vendor's effective schema stays at 12. There is no data rewrite of old failed deliveries. Escalate historical ambiguities for manual review.

**Returning to 12** keeps application 3 and Otto 4 in place. Stop writers again and reconcile pending effects by their original IDs. Check for `courier.closed_operations`, spent bookings, open conflicts, unresolved disputes and 12.1-only receipts. The [switch drill](https://github.com/spenceclark/otterpost/blob/95c876b/evals/test_release_switch.py) covers one scheduled promise, no pending submission, no SMS and no booking. For that compatible state switch both backend and partner to the [frozen overlay](../compose.frozen.yaml), restart the BFF and worker, verify the same commitment and check the staff controls disappear. Keep the partner ledger. If a closure, spent attempt or other incompatible state exists, keep the compatible binaries and recover forward. An older partner cannot enforce a closure. Never restore a stale snapshot over new effects. See the [results and commands](recovery-results.md).

### Ownership at 4A.1

| Store | History and runtime | Authority |
| --- | --- | --- |
| otterpost | 001–007 prototype, 008 first split, 009 Dispatch, 010–011 SMS, 012 generalisation. otterpost_app | Accounts and bearer grants, versioned work, operational notes, audit, signed deliveries, provider outboxes, receipts, STOP and spend. otterpost_partner is limited to tracking feed reads and courier acknowledgements |
| application | application.sql versions 1–2, portal_app | Session tokens, activity and traces, private ratings, pending approvals, command bindings, relay and attempts |
| otto and checkpoints | otto.sql and native checkpointer history. otto_setup performs DDL only on checkpoints. otto_app runs the worker | 008 transferred batches and spend. Version 1 journal and inbox, version 2 scoped case notes, version 3 private checks derived from confirmed schedule receipts. No vendor login or application tables |

The standalone installer [vendor/install.sql](../db/vendor/install.sql) uses a PostgreSQL 17 snapshot of the effective vendor schema and records version 12. No agent schema, worker provisioning, subscription or client build is required. Use [service.sql](../db/vendor/service.sql) under the provisioning login for an ordinary service, scope and subscription. The independent [example](../evals/vendor.sql) uses different credentials and rights. The integrated bootstrap preserves the original migrations for upgrades, including the original v7 and v8 paths.

### Fenced cutover from 4A

1. Stop intake and old writers on the intended project. Keep provider callbacks recoverable. Reconcile pending, submitting and uncertain courier and SMS operations by ID with the original providers. Record counts of unacknowledged events, active assignments, deadlines, approval handles, receipts, STOP entries, arm reservations and segments. Disable live submission and retain enrolment. Do not reset the demo.
2. With the old checkout and the existing Compose project selected, stop otto, backend and partner. Leave db running. Take a private archive using pg_dump -Fc inside db and docker compose cp to a new protected file. Verify the archive in a new database and preserve the original volumes and credentials. Save the old revision and image IDs.
3. Switch to the matched checkout. Use the same project and worker profile. Prepare a dry run on the **restored copy**. The historical jobs and independent worker setup can commit separately. The cutover transaction rolls back the vendor and application changes when dry_run is defined. Compare the reported totals and inspect all discrepancies before proceeding.
4. With writers still fenced, run the owner bootstrap once on the intended store. It maps the historic service owner to SERVICE_ID without changing case versions, rotates the cross-service credentials into separate volumes, expires browser sessions, imports traces and private comments before removing their operational copies, transfers outstanding relay rows and approvals, fences worker leases and preserves IDs. Historical operational notes remain staff-only audit entries. The matched worker and application deduplicate by the existing command and event IDs. Retry only a known logical command. Never create a replacement send.
5. Check all stores, then start the partner and vendor, BFF, checkpoint setup and worker in order. Sign in again. Confirm no overlapping dispatcher, review due work and verify old case links and ratings. Keep real sends disarmed until reconciliation is complete. A previously assigned case needs explicit takeover to become manual. Changing OTTO_ENABLED by itself does not revoke an existing grant. Pause in Dispatch first.

The migration entrypoint already ends in -f. To preview on that copy, use the commands below **before** applying bootstrap. The preview creates local credentials if absent.

```powershell
docker compose run --rm --no-deps --entrypoint psql migrate -X -h db -U otterpost -d otterpost -v dry_run=1 -f /db/bootstrap.sql
docker compose run --rm --no-deps migrate /db/bootstrap.sql
docker compose up --build --wait
```

**Rollback boundary.** Before the first new write, retain the failed copy, stop every new writer including the relay and partner, then use the verified separate restore with the original 4A images and original secrets. Fence webhooks while changing routing. After any new work, inventory all post-cutover receipts, reservations, unresolved operations, callback and inbound deduplication IDs, opt-outs, ratings and customer updates. Reconcile with providers and replay only verified missing records into an isolated recovery store. If any effect or assignment cannot be represented safely, keep dispatch disabled and repair forward. Never overwrite newer receipts with an old archive or retry ambiguous submissions. The automated drill tests transaction rollback before reopening traffic. It does not demonstrate a reverse production cutover.

**Previously scheduled checks.** Agent migration 3 backfills complete v12 schedule receipts. Historic 4A receipts lack a reliable assignment and obligation tuple. Keep the full subscription for outstanding old cases or have Dispatch take them over. Verify each public commitment before changing event exclusions. No second public promise is created to fill that gap.

### Disposable upgrade rehearsals

Each upgrade requires an unused project. The v7 drill preserves a pending deadline and three threads. The v8 drill adds a pre-existing open access task and compares its ID, case, status and deadline after cutover. The schema 11 drill seeds a decision, private rating, pending receipt, commitment, approval, historical note, tombstone, opt-out and spent arm. It checks rollback then re-applies the transfer and verifies role boundaries.

```powershell
$env:OTTO_ENABLED="true"
docker compose -p otterpost_old7_check up --wait db
docker compose -p otterpost_old7_check run --rm --no-deps migrate /db/rehearse.sql
docker compose -p otterpost_old8_check up --wait db
docker compose -p otterpost_old8_check run --rm --no-deps migrate /db/rehearse-8.sql
docker compose -p otterpost_old11_check up --wait db
docker compose -p otterpost_old11_check run --rm --no-deps migrate /db/rehearse-11.sql

# With the image from the README, check the prior decision using real sessions.
$env:COMPOSE_FILE="compose.yaml;compose.frozen.yaml"
$env:COMPOSE_PROJECT_NAME="otterpost_old11_check"
$env:OTTERPOST_PORT="18476"
docker compose up --build --wait bff
uv run python evals/historical_probe.py
docker compose down
```

## Historical inventory through 4A

The remaining inventory records earlier transitions. Use the procedure above for 4A.1.

The independent platform is an experiment built alongside Otto. Baseline commit 3a5455c includes the 2B implementation and the relocated product brief. See the [legacy OpenAPI capture](phase2b-openapi.json), [spec](otterpost-spec.md) and [runbook](runbook.md). Paths below refer to that baseline in Git.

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
| Live Twilio, signed inbound routing, A2A, governed learning, hosted rollout | longer walkthrough | See the [carrier rehearsal](sms.md#verified-carrier-rehearsal) and [4B staging rehearsal](hosting.md). Permanent hosting and learning remain deferred |

The old API exposed session, snapshot, queue, trace, command, note, message, webhook, SSE and health routes. The session supplied model mode, name, role, CSRF and references. Snapshots included parcel facts, control version, pending count and audience-filtered entries. Writes returned request and receipt IDs. SSE used snapshot, timeline, clock and expired with account-specific numeric positions. OP-1047 started at sequence 1 on 21 Dec 2026 at 14:00 UTC with the shared Depot entry “Your parcel is back out for delivery after yesterday’s delay.”

## Evidence from the split

A separate [A2A refund fixture](contract.md#refund-desk-fixture) exercises peer intake. The port, wrappers and retirement above are complete for the 2B features. The Python portal handlers, simulated courier host, tracking worker, operational SQL and public timer were removed. The [contract comparison](contract.md) separates manual functionality from Otto-specific changes. There was no independent legacy vendor API.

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

## Historical upgrade through 4A

[010](../db/migrations/010_sms.sql) retains existing outbox generations as simulated and adds notification IDs, provider receipts and a separate spend ledger. [011](../db/migrations/011_inbound.sql) adds inbound deduplication, pending replies and account opt-outs. The matched platform requires schema 11. Keep outbound disabled during migration. Existing simulator consent cannot authorise the new channel.

For a filming stack, preserve the database and avoid resetting fixtures while messages are outstanding. A reset retains provider intake keys, real opt-outs and spend, but removes case history and callback targets. Before a rollback, stop sends and reconcile provider activity since the backup. Restoring a snapshot can also roll back opt-outs, authorisations and spend. Restore these protections before enabling outbound again.

For an empty demo use a new Compose project and the [runbook](runbook.md#start-locally). The recording reset is destructive to its fixture. Never use it as an upgrade step.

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

**Recovery.** Keep one platform dispatcher active. Stop or replace Otto with the [scene commands](runbook.md#2-what-happens-when-otto-goes-away). Staff can take over at any time. Check the due queue, pending events and timeline before replay. For a lost command response retry the identical request ID and body. For an ambiguous courier response the platform looks up the booking ID. If marked uncertain, staff must check the provider record before arranging another delivery. Never resubmit with a fresh key just to clear a timeout.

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

See the [staging runbook](hosting.md) for the dedicated database, non-superuser migration job, checkpoint owner, credential boundaries, TLS and rollback. Phase 4B validates the images locally and in temporary London staging. The [carrier build](sms.md#verified-carrier-rehearsal) remains separate. The existing Supabase database retains the private staging schemas and synthetic records.

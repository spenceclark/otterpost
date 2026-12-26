# Upgrading an existing database

For an empty demo, use a new Compose project and the [runbook](runbook.md#start-locally) instead.

## Upgrade and rollback

Starting the stack runs the owner job, [bootstrap.sql](../db/bootstrap.sql). It applies whatever is missing and can be run again safely.

| Schema | Current version | Notes |
| --- | --- | --- |
| `otterpost` (Logistics) | 12 | Frozen, on Logistics 12 and 12.1 alike |
| `application` | 10 | 5 adds Otto's cases, receipts and turns. 6 adds real texts. 7 adds the inbox and outbox. 8 adds what is known about a customer. 9 adds depots and the facts about them. 10 adds the overnight review. [Source](../db/application.sql) |
| `otto` | 4 | The spend ledger is the part still in use. [Source](../db/otto.sql) |

Versions 1 to 4 of `application`, and most of `otto`, held the pilot. **Its tables stay so an old database keeps its history, but nothing reads them.** Pilot conversations, notes and promises don't move to the new Otto. Before upgrading a database that has any open, have Dispatch take those cases over.

Version 7 doesn't copy wake-ups or texts that were still waiting under version 6. Let Otto finish and the texts go before upgrading, or start with an empty database.

1. Stop the application and Otto, then Logistics and the courier fixture. Check for bookings with an unknown outcome and reconcile them.
2. Take a private backup and check it can be read. Keep the database and key volumes together.
3. Start the new build with the same project name and settings.
4. Sign in again and check open cases, owners and deadlines in Dispatch.

```powershell
docker compose --profile otto stop otto bff backend partner
New-Item -ItemType Directory -Force .local-backups
docker compose exec -T db pg_dump -U otterpost -Fc -f /tmp/before.dump otterpost
docker compose exec -T db pg_restore --list /tmp/before.dump
docker compose cp db:/tmp/before.dump .local-backups/before.dump
```

**To go back,** restore the backup into a new database with the old build. Anything that happened since isn't in it, so check bookings, texts and opt-outs before opening it up. Never restore an old backup over newer receipts, or resend something whose outcome is unknown. A full rollback hasn't been rehearsed.

### Moving to Logistics 12.1 and back

The [12.1 overlay](../compose.12.1.yaml) also adds a [table for the courier fixture](../vendor/12.1/partner.sql) that remembers bookings closed as never accepted. Existing failed deliveries aren't rewritten.

Going back to 12 is safe only if no booking was closed that way and no second redelivery was booked, because the older build can't enforce either. Otherwise stay on 12.1.

### Upgrade rehearsals

CI checks upgrades from three old Logistics schemas, each with work in progress. Each needs an unused project.

```powershell
$env:OTTO_ENABLED = "true"
docker compose -p otterpost_old7_check up --wait db
docker compose -p otterpost_old7_check run --rm --no-deps migrate /db/rehearse.sql
docker compose -p otterpost_old8_check up --wait db
docker compose -p otterpost_old8_check run --rm --no-deps migrate /db/rehearse-8.sql
docker compose -p otterpost_old11_check up --wait db
docker compose -p otterpost_old11_check run --rm --no-deps migrate /db/rehearse-11.sql
```

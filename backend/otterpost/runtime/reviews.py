"""One private review per open investigation at 08:00 Europe/London."""

from otterpost.adapters.postgres import Connection, record
from otterpost.domain.contracts import CaseKey
from otterpost.runtime.batches import Batch


async def schedule_review(db: Connection) -> bool:
    # Consider only the latest local occurrence. Don't backfill reviews before
    # case opening, or review from stale data while a same-tick poll is due.
    result = await db.execute(
        """WITH due AS (
             SELECT c.workspace_id,c.id,c.last_sequence,otterpost.review_day(w.clock_at) AS day
             FROM otterpost.cases c
             JOIN otterpost.workspaces w ON w.id=c.workspace_id
             JOIN otterpost.tracking t ON (t.workspace_id,t.shipment_id)=(c.workspace_id,c.shipment_id)
             JOIN otterpost.timeline opened ON (opened.workspace_id,opened.case_id,opened.sequence)
                 =(c.workspace_id,c.id,1)
             WHERE c.resolved_at IS NULL AND c.owner='otto' AND t.next_poll_at>w.clock_at
               AND opened.occurred_at<=otterpost.review_at(otterpost.review_day(w.clock_at))
               AND NOT EXISTS (
                 SELECT FROM otterpost.inbox i WHERE i.workspace_id=c.workspace_id AND i.case_id=c.id
                   AND i.event_type='review.due' AND i.review_date=otterpost.review_day(w.clock_at))
             ORDER BY c.id LIMIT 1 FOR UPDATE OF c SKIP LOCKED
           )
           INSERT INTO otterpost.inbox
             (workspace_id,id,case_id,source,external_id,event_type,sequence,occurred_at,
              payload_version,payload,review_date)
           SELECT workspace_id,gen_random_uuid(),id,'scheduler',gen_random_uuid(),'review.due',
                  last_sequence+1,otterpost.review_at(day),1,'{}',day FROM due
           ON CONFLICT DO NOTHING RETURNING workspace_id,case_id,review_date"""
    )
    row = await result.fetchone()
    if not row:
        return False
    key = CaseKey(workspace_id=row["workspace_id"], case_id=row["case_id"])
    await record(
        db,
        key,
        "Scheduler",
        f"Morning review due for {row['review_date']:%d %b} at 08:00 London.",
        "dispatch",
    )
    return True


async def review(db: Connection, batch: Batch) -> bool:
    # A delayed batch may be overtaken by the next morning. The case lock
    # protects the evidence while we make this deterministic, private decision.
    row = await (
        await db.execute(
            """SELECT c.review_reason,t.failures,t.next_poll_at,w.clock_at,s.eta
           FROM otterpost.cases c
           JOIN otterpost.workspaces w ON w.id=c.workspace_id
           JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
           JOIN otterpost.tracking t ON (t.workspace_id,t.shipment_id)=(s.workspace_id,s.id)
           WHERE c.workspace_id=%s AND c.id=%s AND otterpost.review_day(w.clock_at)=%s""",
            (batch.key.workspace_id, batch.key.case_id, batch.review_date),
        )
    ).fetchone()
    if not row:
        return False
    if row["review_reason"] == "conflict":
        decision = "Dispatch needs to check conflicting scans."
    elif row["review_reason"] == "access":
        decision = "Dispatch needs to check access with the depot."
    elif row["failures"] or row["next_poll_at"] <= row["clock_at"]:
        decision = "Awaiting fresh partner tracking."
    elif row["eta"] <= row["clock_at"]:
        decision = "Delivery overdue. Check with the depot."
    else:
        decision = "No update needed."
    await record(db, batch.key, "Morning review", decision, "dispatch", batch_id=batch.batch_id)
    return True

"""One-shot occurrences and a local, transactional SMS adapter."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from otterpost.adapters.postgres import Connection, cancel, load, record
from otterpost.agent.scripted import delay_message
from otterpost.domain.contracts import CaseKey
from otterpost.runtime.batches import Batch


async def schedule(db: Connection) -> bool:
    cursor = await db.execute(
        """SELECT c.workspace_id, c.id AS case_id, f.id, f.generation, f.due_at, w.clock_at
           FROM otterpost.cases c
           JOIN otterpost.workspaces w ON w.id=c.workspace_id
           JOIN otterpost.commitments f ON (f.workspace_id,f.case_id)=(c.workspace_id,c.id)
           WHERE c.owner='otto' AND c.resolved_at IS NULL AND f.status='scheduled'
             AND f.fired_at IS NULL AND f.due_at <= w.clock_at
           ORDER BY f.due_at,c.id LIMIT 1 FOR UPDATE OF c SKIP LOCKED"""
    )
    row = await cursor.fetchone()
    if not row:
        return False
    key = CaseKey(workspace_id=row["workspace_id"], case_id=row["case_id"])
    marked = await db.execute(
        """UPDATE otterpost.commitments SET fired_at=%s
           WHERE workspace_id=%s AND id=%s AND generation=%s AND fired_at IS NULL
             AND status='scheduled'""",
        (row["clock_at"], key.workspace_id, row["id"], row["generation"]),
    )
    if not marked.rowcount:
        return False
    delay = int((row["clock_at"] - row["due_at"]).total_seconds())
    sequence = await record(
        db,
        key,
        "Scheduler",
        f"Check due. Picked up {delay}s late." if delay else "Check due on time.",
        "dispatch",
    )
    await db.execute(
        """INSERT INTO otterpost.inbox
           (workspace_id,id,case_id,source,external_id,event_type,sequence,occurred_at,
            payload_version,payload,commitment_id,generation)
           VALUES (%s,%s,%s,'scheduler',gen_random_uuid(),'followup.due',%s,%s,1,'{}',%s,%s)""",
        (
            key.workspace_id,
            uuid4(),
            key.case_id,
            sequence,
            row["due_at"],
            row["id"],
            row["generation"],
        ),
    )
    return True


async def queue_sms(db: Connection, batch: Batch) -> bool:
    timer = batch.timer
    if not timer:
        raise ValueError("Expected a due check.")
    cursor = await db.execute(
        """WITH due AS (
             UPDATE otterpost.commitments f SET status='queued'
             FROM otterpost.cases c
             JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
             JOIN otterpost.workspaces w ON w.id=c.workspace_id
             WHERE (f.workspace_id,f.case_id)=(c.workspace_id,c.id)
               AND f.workspace_id=%s AND f.case_id=%s AND f.id=%s AND f.generation=%s
               AND f.status='scheduled' AND f.fired_at IS NOT NULL AND f.due_at <= w.clock_at
               AND c.sms_consent AND s.delivered_at IS NULL
             RETURNING f.workspace_id,f.id,f.generation,f.evidence_id
           )
           INSERT INTO otterpost.sms_outbox
             (workspace_id,commitment_id,generation,body,status,batch_id,origin_batch_id)
           SELECT d.workspace_id,d.id,d.generation,%s,'pending',%s,i.batch_id FROM due d
           LEFT JOIN otterpost.inbox i ON (i.workspace_id,i.id)=(d.workspace_id,d.evidence_id)""",
        (
            batch.key.workspace_id,
            batch.key.case_id,
            timer.commitment_id,
            timer.generation,
            delay_message(batch.case.reference),
            batch.batch_id,
        ),
    )
    if cursor.rowcount != 1:
        return False
    await record(
        db,
        batch.key,
        "Otto",
        "No delivery scan. Delay text queued.",
        "dispatch",
        batch_id=batch.batch_id,
    )
    return True


@dataclass(frozen=True)
class Sent:
    receipt_id: UUID
    trace_id: UUID | None


async def dispatch(db: Connection) -> Sent | None:
    cursor = await db.execute(
        """SELECT c.workspace_id,c.id AS case_id,f.id,f.generation,o.body,o.batch_id,
                  (r.execution->>'trace_id')::uuid AS trace_id
           FROM otterpost.sms_outbox o
           JOIN otterpost.commitments f
             ON (o.workspace_id,o.commitment_id,o.generation)=(f.workspace_id,f.id,f.generation)
           JOIN otterpost.cases c ON (c.workspace_id,c.id)=(f.workspace_id,f.case_id)
           JOIN otterpost.workspaces w ON w.id=c.workspace_id
           JOIN otterpost.tracking t ON (t.workspace_id,t.shipment_id)=(c.workspace_id,c.shipment_id)
           LEFT JOIN otterpost.runs r ON (r.workspace_id,r.case_id,r.batch_id)=
               (o.workspace_id,c.id,o.origin_batch_id) AND r.outcome='committed'
           WHERE c.owner='otto' AND c.resolved_at IS NULL AND f.status='queued' AND o.status='pending'
             -- A due poll may still cancel this text. Fail closed during an outage.
             AND t.next_poll_at>w.clock_at AND t.failures=0
           ORDER BY f.due_at,c.id LIMIT 1 FOR SHARE OF w SKIP LOCKED FOR UPDATE OF c SKIP LOCKED"""
    )
    row = await cursor.fetchone()
    if not row:
        return None
    key = CaseKey(workspace_id=row["workspace_id"], case_id=row["case_id"])
    case = await load(db, key)
    if not case.may_send():
        await cancel(db, key, "The delay text is no longer needed.")
        return None
    # This works only for the simulated mailbox. A network call needs reconciliation.
    sent = await db.execute(
        """UPDATE otterpost.sms_outbox SET status='sent',simulated_receipt=gen_random_uuid()
           WHERE workspace_id=%s AND commitment_id=%s AND generation=%s AND status='pending'
           RETURNING simulated_receipt""",
        (key.workspace_id, row["id"], row["generation"]),
    )
    receipt = await sent.fetchone()
    if not receipt:
        return None
    await db.execute(
        """UPDATE otterpost.commitments SET status='sent'
           WHERE workspace_id=%s AND id=%s AND generation=%s""",
        (key.workspace_id, row["id"], row["generation"]),
    )
    await record(db, key, "Simulated SMS", row["body"], batch_id=row["batch_id"])
    return Sent(receipt["simulated_receipt"], row["trace_id"])

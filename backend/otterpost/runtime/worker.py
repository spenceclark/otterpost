"""Two short transactions for each due follow-up."""

from otterpost.adapters.postgres import Connection, cancel, load, record
from otterpost.agent.scripted import delay_message
from otterpost.domain.contracts import CaseKey
from otterpost.domain.promise import Status


async def tick(db: Connection) -> None:
    cursor = await db.execute(
        """
        SELECT c.workspace_id, c.id AS case_id FROM otterpost.cases c
        JOIN otterpost.workspaces w ON w.id = c.workspace_id
        JOIN otterpost.commitments f ON (f.workspace_id, f.case_id) = (c.workspace_id, c.id)
        WHERE c.owner = 'otto' AND c.resolved_at IS NULL AND f.status IN ('scheduled','queued')
            AND f.due_at <= w.clock_at
        ORDER BY f.due_at, c.id LIMIT 1 FOR UPDATE OF c SKIP LOCKED
        """,
    )
    row = await cursor.fetchone()
    if not row:
        return
    key = CaseKey(**row)
    case = await load(db, key)
    if case.status == Status.SCHEDULED:
        await db.execute(
            """
            WITH due AS (
                UPDATE otterpost.commitments SET status = 'queued', fired_at = %s
                WHERE workspace_id = %s AND case_id = %s AND status = 'scheduled'
                RETURNING workspace_id, id
            )
            INSERT INTO otterpost.sms_outbox (workspace_id, commitment_id, body, status)
            SELECT workspace_id, id, %s, 'pending' FROM due
            """,
            (case.clock_at, key.workspace_id, key.case_id, delay_message(case.reference)),
        )
        await record(db, key, "Scheduler", "Check due. Delay text queued.", "dispatch")
    elif case.status == Status.QUEUED:
        if not case.may_send():
            await cancel(db, key, "The delay text is no longer needed.")
            return
        # A local mailbox receipt and the timeline update commit together.
        receipt = await (
            await db.execute(
                """
            UPDATE otterpost.sms_outbox o SET status = 'sent', simulated_receipt = gen_random_uuid()
            FROM otterpost.commitments f
            WHERE (o.workspace_id, o.commitment_id) = (f.workspace_id, f.id)
                AND f.workspace_id = %s AND f.case_id = %s AND f.status = 'queued'
                AND o.status = 'pending'
            RETURNING o.body
            """,
                (key.workspace_id, key.case_id),
            )
        ).fetchone()
        if receipt is None:
            raise RuntimeError("Queued follow-up missing its pending SMS")
        await db.execute(
            """
            UPDATE otterpost.commitments SET status = 'sent'
            WHERE workspace_id = %s AND case_id = %s AND status = 'queued'
            """,
            (key.workspace_id, key.case_id),
        )
        await record(db, key, "Simulated SMS", receipt["body"])

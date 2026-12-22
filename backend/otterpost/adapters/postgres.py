from typing import Any, Literal

from psycopg import AsyncConnection

from otterpost.domain.promise import Entry, Investigation, Snapshot
from otterpost.simulation.fixture import CASE, CUSTOMER, WORKSPACE

type Connection = AsyncConnection[dict[str, Any]]


async def load(db: Connection, *, lock: bool = False) -> Investigation:
    if lock:
        # Serialise fixture edits and the two worker stages on the same case.
        await db.execute(
            "SELECT id FROM otterpost.cases WHERE workspace_id = %s AND id = %s FOR UPDATE",
            (WORKSPACE, CASE),
        )
    row = await (
        await db.execute(
            """
        SELECT s.reference, w.clock_at, s.eta, s.delivered_at, c.sms_consent, f.due_at, f.status
        FROM otterpost.cases c
        JOIN otterpost.workspaces w ON w.id = c.workspace_id
        JOIN otterpost.shipments s ON (s.workspace_id, s.id) = (c.workspace_id, c.shipment_id)
        LEFT JOIN otterpost.commitments f
            ON (f.workspace_id, f.case_id) = (c.workspace_id, c.id) AND f.purpose = 'delay_sms'
        WHERE c.workspace_id = %s AND c.id = %s AND s.customer_id = %s
        """,
            (WORKSPACE, CASE, CUSTOMER),
        )
    ).fetchone()
    if row is None:
        raise RuntimeError("Missing OP-1047 fixture")
    return Investigation.model_validate(row)


async def snapshot(db: Connection, *, dispatch: bool) -> Snapshot:
    await db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    case = await load(db)
    entries = await db.execute(
        """
        SELECT sequence, occurred_at, source, body FROM otterpost.timeline
        WHERE workspace_id = %s AND case_id = %s AND (audience = 'shared' OR %s)
        ORDER BY sequence
        """,
        (WORKSPACE, CASE, dispatch),
    )
    return Snapshot(**case.model_dump(), timeline=[Entry(**row) async for row in entries])


async def record(
    db: Connection, source: str, body: str, audience: Literal["shared", "dispatch"] = "shared"
) -> None:
    await db.execute(
        """
        WITH next_entry AS (
            UPDATE otterpost.cases SET last_sequence = last_sequence + 1
            WHERE workspace_id = %s AND id = %s
            RETURNING workspace_id, id, last_sequence
        )
        INSERT INTO otterpost.timeline
            (workspace_id, case_id, sequence, occurred_at, source, body, audience)
        SELECT w.id, n.id, n.last_sequence, w.clock_at, %s, %s, %s
        FROM next_entry n JOIN otterpost.workspaces w ON w.id = n.workspace_id
        """,
        (WORKSPACE, CASE, source, body, audience),
    )


async def cancel(db: Connection, explanation: str) -> None:
    cursor = await db.execute(
        """
        UPDATE otterpost.commitments SET status = 'cancelled'
        WHERE workspace_id = %s AND case_id = %s AND status IN ('scheduled', 'queued')
        RETURNING id
        """,
        (WORKSPACE, CASE),
    )
    if row := await cursor.fetchone():
        await db.execute(
            """
            UPDATE otterpost.sms_outbox SET status = 'suppressed'
            WHERE workspace_id = %s AND commitment_id = %s AND status = 'pending'
            """,
            (WORKSPACE, row["id"]),
        )
        await record(db, "Otto", explanation)

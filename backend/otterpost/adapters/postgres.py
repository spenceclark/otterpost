from typing import Any, Literal
from uuid import UUID

from psycopg import AsyncConnection

from otterpost.domain.contracts import CaseKey, Principal
from otterpost.domain.followups import allowed_minutes
from otterpost.domain.promise import Entry, Investigation, Snapshot

type Connection = AsyncConnection[dict[str, Any]]


class MissingCase(Exception):
    pass


async def references(db: Connection, actor: Principal) -> list[str]:
    cursor = await db.execute(
        """SELECT DISTINCT s.reference FROM otterpost.shipments s
           JOIN otterpost.cases c ON (c.workspace_id, c.shipment_id) = (s.workspace_id, s.id)
           WHERE s.workspace_id = %s AND (%s OR s.customer_id = %s)
             AND c.issue = 'missed_delivery'
           ORDER BY s.reference""",
        (actor.workspace_id, actor.role == "operator", actor.account_id),
    )
    return [row["reference"] async for row in cursor]


async def resolve(db: Connection, actor: Principal, reference: str) -> CaseKey:
    cursor = await db.execute(
        """SELECT c.id FROM otterpost.cases c
           JOIN otterpost.shipments s ON (s.workspace_id, s.id) = (c.workspace_id, c.shipment_id)
           WHERE c.workspace_id = %s AND s.reference = %s AND (%s OR s.customer_id = %s)
             AND c.issue = 'missed_delivery'
           ORDER BY c.resolved_at DESC NULLS FIRST, c.id DESC LIMIT 1""",
        (actor.workspace_id, reference, actor.role == "operator", actor.account_id),
    )
    row = await cursor.fetchone()
    if row is None:
        raise MissingCase
    return CaseKey(workspace_id=actor.workspace_id, case_id=row["id"])


async def load(db: Connection, key: CaseKey, *, lock: bool = False) -> Investigation:
    if lock:
        # Serialise fixture edits and the two worker stages on the same case.
        await db.execute(
            "SELECT id FROM otterpost.cases WHERE workspace_id = %s AND id = %s FOR UPDATE",
            (key.workspace_id, key.case_id),
        )
    row = await (
        await db.execute(
            """
        SELECT s.reference, a.display_name AS customer_name, c.control_version, c.owner,
               w.clock_at, s.eta, s.delivered_at, s.scan_status, s.scan_at, c.sms_consent, f.due_at, f.status,
               coalesce(c.review_reason='conflict' AND s.delivered_at IS NULL,false) AS tracking_uncertain
        FROM otterpost.cases c
        JOIN otterpost.workspaces w ON w.id = c.workspace_id
        JOIN otterpost.shipments s ON (s.workspace_id, s.id) = (c.workspace_id, c.shipment_id)
        JOIN otterpost.accounts a ON (a.workspace_id, a.id) = (s.workspace_id, s.customer_id)
        LEFT JOIN otterpost.commitments f
            ON (f.workspace_id, f.case_id) = (c.workspace_id, c.id) AND f.purpose = 'delay_sms'
        WHERE c.workspace_id = %s AND c.id = %s
        """,
            (key.workspace_id, key.case_id),
        )
    ).fetchone()
    if row is None:
        raise MissingCase
    return Investigation.model_validate(row)


async def snapshot(db: Connection, actor: Principal, reference: str) -> Snapshot:
    await db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    key = await resolve(db, actor, reference)
    case = await load(db, key)
    entries = await db.execute(
        """
        SELECT t.sequence, t.occurred_at, t.source, t.body, r.execution->>'trace_id' AS trace_id
        FROM otterpost.timeline t
        LEFT JOIN otterpost.sms_outbox o
          ON (o.workspace_id,o.batch_id)=(t.workspace_id,t.batch_id)
        LEFT JOIN otterpost.runs r ON %s AND r.outcome='committed' AND
          (r.workspace_id,r.case_id,r.batch_id)=
          (t.workspace_id,t.case_id,coalesce(o.origin_batch_id,t.batch_id))
        WHERE t.workspace_id = %s AND t.case_id = %s AND (t.audience = 'shared' OR %s)
        ORDER BY t.sequence
        """,
        (actor.role == "operator", key.workspace_id, key.case_id, actor.role == "operator"),
    )
    pending = await db.execute(
        """SELECT count(*) AS total FROM otterpost.inbox
           WHERE workspace_id = %s AND case_id = %s AND event_type = 'customer.message'
             AND status IN ('pending','claimed')""",
        (key.workspace_id, key.case_id),
    )
    count = await pending.fetchone()
    return Snapshot(
        **case.model_dump(),
        can_request_delay=case.owner == "otto"
        and not case.sms_consent
        and bool(allowed_minutes(case)),
        timeline=[Entry(**row) async for row in entries],
        pending_messages=count["total"] if count else 0,
    )


async def record(
    db: Connection,
    key: CaseKey,
    source: str,
    body: str,
    audience: Literal["shared", "dispatch"] = "shared",
    receipt_id: UUID | None = None,
    batch_id: UUID | None = None,
) -> int:
    cursor = await db.execute(
        """
        WITH next_entry AS (
            UPDATE otterpost.cases SET last_sequence = last_sequence + 1
            WHERE workspace_id = %s AND id = %s
            RETURNING workspace_id, id, last_sequence
        )
        INSERT INTO otterpost.timeline
            (workspace_id, case_id, sequence, occurred_at, source, body, audience, receipt_id, batch_id)
        SELECT w.id, n.id, n.last_sequence, w.clock_at, %s, %s, %s, %s, %s
        FROM next_entry n JOIN otterpost.workspaces w ON w.id = n.workspace_id RETURNING sequence
        """,
        (key.workspace_id, key.case_id, source, body, audience, receipt_id, batch_id),
    )

    row = await cursor.fetchone()
    if not row:
        raise MissingCase
    return row["sequence"]


async def cancel(db: Connection, key: CaseKey, explanation: str) -> None:
    cursor = await db.execute(
        """
        UPDATE otterpost.commitments SET status = 'cancelled'
        WHERE workspace_id = %s AND case_id = %s AND status IN ('scheduled', 'queued')
        RETURNING id
        """,
        (key.workspace_id, key.case_id),
    )
    if row := await cursor.fetchone():
        await db.execute(
            """
            UPDATE otterpost.sms_outbox SET status = 'suppressed'
            WHERE workspace_id = %s AND commitment_id = %s AND status = 'pending'
            """,
            (key.workspace_id, row["id"]),
        )
        await record(db, key, "Otto", explanation)

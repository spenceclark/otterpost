"""Private wakeups. Only a vendor receipt can create one, and only a fresh read can admit one."""

from typing import Any

import httpx
from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.platform import Assigned, Eligible, Platform
from otterpost.adapters.postgres import Connection
from otterpost.domain.promise import Status


def disposition(row: dict[str, Any], current: Assigned) -> str:
    p = current.parcel
    if (
        current.workspace_id != row["workspace_id"]
        or current.case_id != row["case_id"]
        or current.assignment != row["assignment"]
        or current.commitment_id != row["commitment_id"]
        or p.generation != row["generation"]
        or p.due_at != row["due_at"]
        or not p.otto_assigned
        or p.status != Status.SCHEDULED
        or p.delivered_at
        or not p.sms_consent
        or p.scan_status != "out_for_delivery"
        or p.tracking_uncertain
        or p.review_reason == "conflict"
    ):
        return "superseded"
    if not p.fresh or not p.fired_at or p.clock_at < row["due_at"]:
        return "waiting"
    return "admitted" if "send" in current.actions else "unresolved"


async def rearm(db: Connection, current: Assigned) -> None:
    """Only a fresh assigned snapshot can replace a previous assignment's wakeup."""
    p = current.parcel
    if (
        not current.commitment_id
        or not p.due_at
        or not p.sms_consent
        or p.status != Status.SCHEDULED
    ):
        return
    ids = (
        current.workspace_id,
        current.case_id,
        current.commitment_id,
        p.generation,
        current.assignment,
    )
    await db.execute(
        """UPDATE otto.private_checks SET status='superseded'
        WHERE (workspace_id,case_id,commitment_id,generation)=(%s,%s,%s,%s)
        AND assignment<%s AND status='waiting'""",
        ids,
    )
    await db.execute(
        """INSERT INTO otto.private_checks
        (workspace_id,case_id,commitment_id,generation,assignment,due_at)
        VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (*ids, p.due_at),
    )


async def check_due(
    pool: AsyncConnectionPool[Connection], platform: Platform, items: list[Eligible]
) -> None:
    # Reuse the London review's clock sample. Never use machine time to decide
    # a promise is due. A missing workspace needs an explicit authority check.
    clocks = {item.workspace_id: item.clock_at for item in items}
    async with pool.connection() as db:
        row = await (
            await db.execute(
                """WITH due AS (
                SELECT t.id,l.reference FROM otto.private_checks t
                JOIN otto.lanes l ON (l.workspace_id,l.id)=(t.workspace_id,t.case_id)
                LEFT JOIN unnest(%s::uuid[],%s::timestamptz[]) AS w(id,clock_at) ON w.id=t.workspace_id
                WHERE t.status='waiting' AND t.retry_at<=now()
                AND (w.clock_at IS NULL OR w.clock_at>=t.due_at)
                ORDER BY t.retry_at,t.due_at LIMIT 1 FOR UPDATE OF t SKIP LOCKED)
            UPDATE otto.private_checks t SET claim_version=claim_version+1,reads=reads+1,retry_at=now()+interval '15 seconds'
            FROM due WHERE due.id=t.id RETURNING t.*,due.reference""",
                (list(clocks), list(clocks.values())),
            )
        ).fetchone()
    if not row:
        return

    current = None
    status = "waiting"
    try:
        current = await platform.read(row["reference"])
        status = disposition(row, current)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            status = "superseded"
    except httpx.HTTPError, ValueError:
        pass

    # The vendor's overdue commitment stays visible to Dispatch on exhaustion.
    checked = current.parcel.clock_at if current else clocks.get(row["workspace_id"])
    attempts = row["due_attempts"] + int(checked is not None and checked >= row["due_at"])
    unknown = row["unknown_reads"] + 1 if checked is None else 0
    if status == "waiting" and attempts >= 4:
        status = "unresolved"
    # An outage before the deadline must never exhaust the promise. Continue
    # low-frequency probes and surface the outage independently of the due budget.
    delay = 2 ** min(3, max(0, max(attempts, unknown) - 1))
    async with pool.connection() as db:
        # Claim count fences a delayed response. Commit admission and timer outcome together.
        saved = await db.execute(
            """UPDATE otto.private_checks SET status=%s,checked_at=%s,
            due_attempts=%s,unknown_reads=%s,retry_at=now()+%s*interval '1 second'
            WHERE id=%s AND claim_version=%s AND status='waiting'""",
            (status, checked, attempts, unknown, delay, row["id"], row["claim_version"]),
        )
        if not saved.rowcount or status != "admitted" or not current:
            return
        inserted = await db.execute(
            """INSERT INTO otto.inbox(workspace_id,id,case_id,source,external_id,event_type,sequence,
            occurred_at,payload_version,payload,assignment,case_version,commitment_id,generation)
            SELECT workspace_id,id,case_id,'scheduler',id,'followup.due',0,%s,1,
            jsonb_build_object('generation',generation,'commitment_id',commitment_id),
            assignment,%s,commitment_id,generation FROM otto.private_checks WHERE id=%s
            ON CONFLICT DO NOTHING""",
            (checked, current.parcel.control_version, row["id"]),
        )
        if not inserted.rowcount:
            await db.execute(
                "UPDATE otto.private_checks SET status='duplicate' WHERE id=%s", (row["id"],)
            )

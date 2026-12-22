"""Poll on simulated time. Use real time only to recover lost claims and retry HTTP."""

import asyncio
from datetime import datetime, timedelta
from random import uniform
from uuid import UUID

import httpx
from pydantic import Field

from otterpost.adapters.courier import Scan, ingest
from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, record
from otterpost.domain.contracts import CaseKey, Contract


class Poll(CaseKey):
    shipment_id: UUID
    reference: str
    last_cursor: int
    claim_token: UUID
    clock_at: datetime


class Observation(Contract):
    cursor: int = Field(strict=True, gt=0, lt=2**63)
    scan: Scan


async def claim_poll(db: Connection) -> Poll | None:
    result = await db.execute(
        """WITH due AS (
            SELECT t.workspace_id,t.shipment_id,c.id AS case_id,s.reference,w.clock_at
            FROM otterpost.tracking t
            JOIN otterpost.workspaces w ON w.id=t.workspace_id
            JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(t.workspace_id,t.shipment_id)
            JOIN otterpost.cases c ON (c.workspace_id,c.shipment_id)=(t.workspace_id,t.shipment_id)
            WHERE c.issue='missed_delivery' AND c.resolved_at IS NULL AND s.delivered_at IS NULL
              AND t.next_poll_at<=w.clock_at
              AND (t.lease_until IS NULL OR t.lease_until<=clock_timestamp())
              AND (t.retry_at IS NULL OR t.retry_at<=clock_timestamp())
            ORDER BY t.next_poll_at,t.shipment_id LIMIT 1 FOR UPDATE OF t SKIP LOCKED
        )
        UPDATE otterpost.tracking t
        SET claim_token=gen_random_uuid(),lease_until=clock_timestamp()+interval '10 seconds'
        FROM due WHERE (t.workspace_id,t.shipment_id)=(due.workspace_id,due.shipment_id)
        RETURNING due.*,t.last_cursor,t.claim_token"""
    )
    row = await result.fetchone()
    return Poll.model_validate(row) if row else None


async def fetch(client: httpx.AsyncClient, poll: Poll) -> Observation | None:
    async with asyncio.timeout(3):
        response = await client.get(
            f"/tracking/{poll.workspace_id}/{poll.shipment_id}",
            params={"after": poll.last_cursor, "as_of": poll.clock_at.isoformat()},
        )
    if response.status_code == 204:
        return None
    response.raise_for_status()
    observation = Observation.model_validate_json(response.content)
    if observation.scan.reference != poll.reference or observation.cursor < poll.last_cursor:
        raise ValueError("Unexpected shipment or cursor regression.")
    return observation if observation.cursor > poll.last_cursor else None


async def settle(
    db: Connection, poll: Poll, observation: Observation | None, *, failed: bool = False
) -> bool:
    # Reacquire in case -> tracking order. A late response must not supersede
    # a replacement worker's cursor or mutate a case closed during the request.
    case = await (
        await db.execute(
            """SELECT resolved_at FROM otterpost.cases WHERE workspace_id=%s AND id=%s
           AND shipment_id=%s FOR UPDATE""",
            (poll.workspace_id, poll.case_id, poll.shipment_id),
        )
    ).fetchone()
    ids = (poll.workspace_id, poll.shipment_id)
    current = await (
        await db.execute(
            """SELECT failures FROM otterpost.tracking WHERE workspace_id=%s AND shipment_id=%s
           AND claim_token=%s AND lease_until>clock_timestamp() FOR UPDATE""",
            (*ids, poll.claim_token),
        )
    ).fetchone()
    if not case or not current:
        return False

    cursor = poll.last_cursor
    outcome = "unchanged"
    if case["resolved_at"]:
        outcome = "closed"
        failed = False
    elif observation:
        try:
            # Event ID collisions and future timestamps leave the cursor intact.
            async with db.transaction():
                outcome = await ingest(db, poll.workspace_id, observation.scan, source="partner")
            cursor = observation.cursor
        except Conflict:
            failed = True

    failures = current["failures"] + 1 if failed else 0
    retry = None
    if failed:
        outcome = "unavailable"
        if failures < 3:
            retry = timedelta(seconds=2 ** (failures - 1) + uniform(0, 0.5))
        elif failures == 3:
            await record(
                db,
                poll,
                "Last-mile partner",
                "Tracking unavailable after three attempts. Delay texts are on hold.",
                "dispatch",
            )
    elif current["failures"] >= 3 and not case["resolved_at"]:
        await record(db, poll, "Last-mile partner", "Tracking restored.", "dispatch")

    # Advance from claim time, never from a newer clock observed after HTTP.
    # A clock jump while this request was in flight still needs its own poll.
    await db.execute(
        """UPDATE otterpost.tracking SET claim_token=NULL,lease_until=NULL,
           last_cursor=%s,last_poll_at=%s,last_outcome=%s,poll_count=poll_count+1,
           failures=%s,retry_at=clock_timestamp()+%s::interval,
           next_poll_at=CASE WHEN %s THEN next_poll_at ELSE otterpost.next_poll(%s) END
           WHERE workspace_id=%s AND shipment_id=%s""",
        (cursor, poll.clock_at, outcome, failures, retry, retry is not None, poll.clock_at, *ids),
    )
    return True

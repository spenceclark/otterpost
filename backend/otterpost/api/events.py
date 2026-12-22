"""Resume a scoped stream of committed timeline changes without holding a connection."""

import asyncio
import json
from collections.abc import AsyncIterator
from time import monotonic
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from otterpost.api.auth import COOKIE, identify, pool, token_hash
from otterpost.domain.contracts import Principal

router = APIRouter()
REPLAY_LIMIT = 128


def frame(kind: str, position: int, data: dict[str, Any]) -> str:
    # JSON escaping keeps line breaks in customer input inside the data field.
    return f"id: {position}\nevent: {kind}\ndata: {json.dumps(data)}\n\n"


async def changes(request: Request, actor: Principal, cursor: int | None) -> list[tuple[int, str]]:
    """Read the head and its entries from the same snapshot. An empty result is idle."""
    async with pool(request).connection() as db:
        await db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        session = await db.execute(
            """SELECT coalesce(h.position,0) AS position FROM otterpost.web_sessions w
               JOIN otterpost.accounts a ON (a.workspace_id,a.id)=(w.workspace_id,w.account_id)
               LEFT JOIN otterpost.stream_heads h ON (h.workspace_id,h.account_id)=(w.workspace_id,w.account_id)
               WHERE w.token_hash=%s AND w.workspace_id=%s AND w.account_id=%s
                 AND w.expires_at>clock_timestamp() AND a.role=%s""",
            (token_hash(request.cookies[COOKIE]), actor.workspace_id, actor.account_id, actor.role),
        )
        entry = await session.fetchone()
        if not entry:
            return [(-1, "event: expired\ndata: {}\n\n")]
        head = entry["position"]
        reset = [(head, frame("snapshot", head, {}))]
        if cursor is None or cursor > head or head - cursor > REPLAY_LIMIT:
            return reset
        if cursor == head:
            return []
        # Reapply audience and current ownership during replay. If an entry is
        # missing or no longer authorised, discard the range and reload snapshots.
        result = await db.execute(
            """SELECT e.position,t.sequence,t.source,t.body,t.occurred_at,s.reference
               FROM otterpost.stream_events e
               LEFT JOIN otterpost.timeline t USING (workspace_id,case_id,sequence)
               LEFT JOIN otterpost.cases c ON (c.workspace_id,c.id)=(e.workspace_id,e.case_id)
               LEFT JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
               WHERE e.workspace_id=%s AND e.account_id=%s AND e.position>%s
                 AND (e.case_id IS NULL OR %s OR (t.audience='shared' AND s.customer_id=%s))
               ORDER BY e.position""",
            (
                actor.workspace_id,
                actor.account_id,
                cursor,
                actor.role == "operator",
                actor.account_id,
            ),
        )
        rows = await result.fetchall()
        if len(rows) != head - cursor:
            return reset
        updates = []
        for row in rows:
            position = row.pop("position")
            if row["sequence"] is None:
                updates.append((position, frame("clock", position, {})))
            else:
                row["occurred_at"] = row["occurred_at"].isoformat()
                updates.append((position, frame("timeline", position, row)))
        return updates


@router.get("/api/events")
async def events(
    request: Request, actor: Annotated[Principal, Depends(identify)]
) -> StreamingResponse:
    raw = request.headers.get("last-event-id", "")
    initial = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 19 else None

    async def stream() -> AsyncIterator[str]:
        cursor = initial
        heartbeat = monotonic()
        while not await request.is_disconnected():
            for position, message in await changes(request, actor, cursor):
                cursor = position
                yield message
                if cursor == -1:
                    return
                heartbeat = monotonic()
            if monotonic() - heartbeat >= 10:
                yield ": keep-alive\n\n"
                heartbeat = monotonic()
            await asyncio.sleep(0.75)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
    )

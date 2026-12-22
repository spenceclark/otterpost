"""One local refund-desk grant. This fixture exercises peer intake before SDK integration."""

from secrets import compare_digest
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request

from otterpost.adapters.platform import Eligible
from otterpost.domain.contracts import Contract
from otterpost.runtime.worker import Workers

router = APIRouter(prefix="/peer/tasks")
REFERENCE = "OP-1047"


class StatusRequest(Contract):
    reference: str
    message_id: UUID


async def grant(request: Request, reference: str) -> Eligible:
    # The authenticated fixture has a fixed grant. Never accept peer IDs, actor
    # claims or a list of requested fields from the caller.
    if not compare_digest(
        request.headers.get("authorization", "").encode(), request.app.state.refund_auth.encode()
    ):
        raise HTTPException(401)
    if reference != REFERENCE:
        raise HTTPException(404)
    workers: Workers = request.app.state.workers
    try:
        for case in await workers.platform.eligible():
            if case.reference == reference:
                return case
    except httpx.HTTPError:
        raise HTTPException(503) from None
    raise HTTPException(404)


@router.post("", status_code=202)
async def submit(request: Request, message: StatusRequest) -> dict[str, UUID]:
    case = await grant(request, message.reference)
    workers: Workers = request.app.state.workers
    async with workers.pool.connection() as db:
        await db.execute(
            """INSERT INTO otto.lanes(workspace_id,id,reference) VALUES(%s,%s,%s)
               ON CONFLICT DO NOTHING""",
            (case.workspace_id, case.case_id, case.reference),
        )
        # The existing source/message constraint arbitrates concurrent retries.
        await db.execute(
            """INSERT INTO otto.inbox(workspace_id,id,case_id,source,external_id,event_type,
               sequence,occurred_at,payload_version,payload,assignment,case_version)
               VALUES(%s,%s,%s,'refund-desk',%s,'peer.status_requested',0,%s,1,'{}',%s,%s)
               ON CONFLICT DO NOTHING""",
            (
                case.workspace_id,
                uuid4(),
                case.case_id,
                message.message_id,
                case.clock_at,
                case.assignment,
                case.case_version,
            ),
        )
        row = await (
            await db.execute(
                """SELECT id FROM otto.inbox WHERE workspace_id=%s AND case_id=%s
               AND source='refund-desk' AND external_id=%s AND assignment=%s""",
                (case.workspace_id, case.case_id, message.message_id, case.assignment),
            )
        ).fetchone()
        if not row:
            raise HTTPException(409)
        return {"task_id": row["id"]}


@router.get("/{task_id}")
async def result(request: Request, task_id: UUID) -> dict[str, str]:
    case = await grant(request, REFERENCE)
    workers: Workers = request.app.state.workers
    async with workers.pool.connection() as db:
        row = await (
            await db.execute(
                """SELECT status,payload->>'scan' AS scan FROM otto.inbox
               WHERE workspace_id=%s AND case_id=%s AND assignment=%s AND id=%s
               AND source='refund-desk' AND event_type='peer.status_requested'""",
                (case.workspace_id, case.case_id, case.assignment, task_id),
            )
        ).fetchone()
    if not row:
        raise HTTPException(404)
    if row["status"] == "processed":
        return {"status": "completed", "scan": row["scan"]}
    return {"status": "pending" if row["status"] in ("pending", "claimed") else "unavailable"}

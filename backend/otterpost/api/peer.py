"""Durable grant, admission and retrieval shared by the peer and A2A bindings."""

from datetime import datetime
from secrets import compare_digest
from typing import Any, Literal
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


class StatusEvidence(Contract):
    scan: Literal["out_for_delivery", "attempt_failed", "unknown"]
    as_of: datetime
    observed_at: datetime | None = None
    estimated_delivery_at: datetime | None = None
    next_review_at: datetime | None = None


def authenticate(request: Request) -> None:
    # The authenticated fixture has a fixed grant. Never accept peer IDs, actor
    # claims or a list of requested fields from the caller.
    credentials = request.headers.getlist("authorization")
    if len(credentials) != 1 or not compare_digest(
        credentials[0].encode(), request.app.state.refund_auth.encode()
    ):
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})


async def grant(request: Request, reference: str) -> Eligible:
    authenticate(request)
    if reference != REFERENCE:
        raise HTTPException(404)
    workers: Workers = request.app.state.workers
    try:
        for case in await workers.platform.eligible():
            if case.reference == reference:
                return case
        # The list omits assignments during polling. A scoped read can
        # distinguish that temporary gap from loss of the grant.
        await workers.platform.read(reference)
        request.state.tracking_pending = True
    except httpx.HTTPStatusError as exc:
        raise HTTPException(404 if exc.response.status_code in (403, 404) else 503) from None
    except httpx.HTTPError:
        raise HTTPException(503) from None
    raise HTTPException(503, "Tracking refresh pending.", headers={"Retry-After": "2"})


@router.post("", status_code=202)
async def submit(request: Request, message: StatusRequest) -> dict[str, UUID]:
    task_id, _, _ = await admit(request, message)
    return {"task_id": task_id}


async def admit(
    request: Request, message: StatusRequest
) -> tuple[UUID, str, StatusEvidence | None]:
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
                """SELECT id,status,payload,occurred_at FROM otto.inbox WHERE workspace_id=%s AND case_id=%s
               AND source='refund-desk' AND external_id=%s AND assignment=%s""",
                (case.workspace_id, case.case_id, message.message_id, case.assignment),
            )
        ).fetchone()
        if not row:
            raise HTTPException(409)
        return row["id"], *project(row)


@router.get("/{task_id}")
async def result(request: Request, task_id: UUID) -> dict[str, str]:
    status, evidence = await lookup(request, task_id)
    if evidence:
        return {"status": status, "scan": evidence.scan}
    return {"status": status}


async def lookup(request: Request, task_id: UUID) -> tuple[str, StatusEvidence | None]:
    case = await grant(request, REFERENCE)
    workers: Workers = request.app.state.workers
    async with workers.pool.connection() as db:
        row = await (
            await db.execute(
                """SELECT status,payload,occurred_at FROM otto.inbox
               WHERE workspace_id=%s AND case_id=%s AND assignment=%s AND id=%s
               AND source='refund-desk' AND event_type='peer.status_requested'""",
                (case.workspace_id, case.case_id, case.assignment, task_id),
            )
        ).fetchone()
    if not row:
        raise HTTPException(404)
    return project(row)


def project(row: dict[str, Any]) -> tuple[str, StatusEvidence | None]:
    if row["status"] == "processed":
        # Older fixture rows only have a scan and the admission instant.
        payload = row["payload"]
        if "as_of" not in payload:
            return "completed", StatusEvidence(scan=payload["scan"], as_of=row["occurred_at"])
        return "completed", StatusEvidence.model_validate(payload)
    return ("pending" if row["status"] in ("pending", "claimed") else "unavailable"), None

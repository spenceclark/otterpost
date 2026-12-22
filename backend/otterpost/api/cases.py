from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from otterpost.adapters.intake import add_text, register, request_delay
from otterpost.adapters.postgres import load, resolve, snapshot
from otterpost.adapters.queue import QueueItem, queue
from otterpost.api.auth import identify, pool
from otterpost.domain.contracts import Accepted, Principal, TextInput
from otterpost.domain.promise import DemoCommand, Snapshot
from otterpost.simulation.actions import apply

router = APIRouter(prefix="/api")


async def customer(request: Request) -> Principal:
    actor = await identify(request)
    if actor.role != "customer":
        raise HTTPException(403, "Customer access required.")
    return actor


async def operator(request: Request) -> Principal:
    actor = await identify(request)
    if actor.role != "operator":
        raise HTTPException(403, "Operator access required.")
    return actor


Customer = Annotated[Principal, Depends(customer)]
Operator = Annotated[Principal, Depends(operator)]


@router.get("/me/parcels/{reference}")
async def parcel(request: Request, reference: str, actor: Customer) -> Snapshot:
    async with pool(request).connection() as db:
        return await snapshot(db, actor, reference)


@router.get("/dispatch/queue")
async def desk_queue(request: Request, actor: Operator) -> list[QueueItem]:
    async with pool(request).connection() as db:
        return await queue(db, actor.workspace_id)


@router.get("/dispatch/parcels/{reference}")
async def dispatch(request: Request, reference: str, actor: Operator) -> Snapshot:
    async with pool(request).connection() as db:
        return await snapshot(db, actor, reference)


@router.get("/dispatch/parcels/{reference}/traces/{trace_id}")
async def trace(
    request: Request, reference: str, trace_id: UUID, actor: Operator
) -> RedirectResponse:
    """Check Dispatch scope before resolving any hosted link. Never proxy trace data."""
    async with pool(request).connection() as db:
        key = await resolve(db, actor, reference)
        cursor = await db.execute(
            """SELECT 1 FROM otterpost.runs WHERE workspace_id=%s AND case_id=%s
               AND outcome='committed' AND execution->>'trace_id'=%s""",
            (key.workspace_id, key.case_id, str(trace_id)),
        )
        if not await cursor.fetchone():
            raise HTTPException(404, "Trace not found.")
    url = await request.app.state.runtime.trace_url(trace_id)
    if not url:
        raise HTTPException(503, "Trace unavailable.")
    return RedirectResponse(url, headers={"Referrer-Policy": "no-referrer"})


async def write(
    request: Request, reference: str, actor: Principal, payload: TextInput | DemoCommand
) -> Accepted:
    async with pool(request).connection() as db:
        key = await resolve(db, actor, reference)
        if isinstance(payload, DemoCommand):
            # The demo clock is shared. Serialise time changes with new commitments.
            await db.execute(
                "SELECT id FROM otterpost.workspaces WHERE id = %s FOR UPDATE", (key.workspace_id,)
            )
        case = await load(db, key, lock=True)
        if isinstance(payload, TextInput):
            return await add_text(db, key, case, actor, payload)
        receipt, fresh = await register(db, key, actor, payload.request_id, payload.action)
        if fresh and payload.action == "subscribe":
            await request_delay(db, key, case, actor, receipt, payload.expected_version)
        elif fresh:
            await apply(db, key, case, payload)
        return receipt


@router.post("/me/parcels/{reference}/messages", status_code=202)
async def message(
    request: Request, reference: str, actor: Customer, payload: TextInput
) -> Accepted:
    return await write(request, reference, actor, payload)


@router.post("/dispatch/parcels/{reference}/notes")
async def note(request: Request, reference: str, actor: Operator, payload: TextInput) -> Accepted:
    return await write(request, reference, actor, payload)


@router.post("/me/parcels/{reference}/commands")
async def preference(
    request: Request, reference: str, actor: Customer, payload: DemoCommand
) -> Accepted:
    if payload.action not in ("subscribe", "cancel"):
        raise HTTPException(403, "Only consent changes are allowed.")
    return await write(request, reference, actor, payload)


@router.post("/demo/parcels/{reference}/commands")
async def simulate(
    request: Request, reference: str, actor: Operator, payload: DemoCommand
) -> Accepted:
    if payload.action not in (
        "before_restart",
        "deliver",
        "advance",
        "depot_failed",
        "depot_delivered",
        "partner_delivered",
        "next_poll",
        "morning_review",
    ):
        raise HTTPException(403, "Only simulator actions are allowed.")
    return await write(request, reference, actor, payload)

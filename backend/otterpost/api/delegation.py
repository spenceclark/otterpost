"""Signed intake, durable relay, and the restricted worker API."""

import asyncio
import hashlib
import hmac
import json
import logging
import re
import time
from typing import Any
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ValidationError

from otterpost.adapters.platform import Assigned, Command, Event
from otterpost.adapters.postgres import Connection
from otterpost.api import investigations
from otterpost.api.vendor import Facts, Vendor, trace_parent

router = APIRouter(prefix="/internal")
logger = logging.getLogger(__name__)


def parent_of(request: Request) -> str | None:
    value = request.headers.get("traceparent", "")
    if re.fullmatch(r"00-(?!0{32})[0-9a-f]{32}-(?!0{16})[0-9a-f]{16}-0[01]", value):
        return value
    return None


async def enqueue(db: Connection, event: Event, parent: str | None = None) -> None:
    await db.execute(
        """INSERT INTO relay(id,case_id,envelope,traceparent) VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (event.event_id, event.case_id, Jsonb(event.model_dump(mode="json")), parent),
    )


@router.post("/notifications")
async def intake(request: Request):
    state = request.app.state
    raw = await request.body()
    stamp = request.headers.get("x-timestamp", "")
    expected = hmac.new(state.signing, stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if (
        not stamp.isascii()
        or not stamp.isdigit()
        or len(stamp) != 10
        or abs(time.time() - int(stamp)) > 300
        or not hmac.compare_digest(expected, request.headers.get("x-signature", ""))
    ):
        raise HTTPException(401)
    try:
        data = json.loads(raw)
        if data["event_type"] == "assignment.changed":
            data["event_type"] = "ownership.returned"
        event = Event.model_validate(dict(data, source="platform", correlation_id=data["case_id"]))
    except KeyError, ValueError, TypeError:
        raise HTTPException(422, "Malformed notification") from None
    async with state.pool.connection() as db:
        if investigations.ENABLED:
            row = await investigations.lookup(db, event.workspace_id, event.reference, True)
            if row and row["case_id"] == event.case_id:
                if event.event_type in ("customer.message", "ownership.returned"):
                    # Consumed from the durable case timeline, including after missed webhooks.
                    return {"accepted": True}
                if (
                    event.event_type in ("courier.scan", "tracking.changed")
                    and event.payload.get("status") == "delivered"
                    and event.payload.get("outcome") == "applied"
                ):
                    await investigations.proof(db, row, event)
        await enqueue(db, event, parent_of(request))
    return {"accepted": True}


async def forward(state: Any) -> None:
    async with state.pool.connection() as db:
        row = await (
            await db.execute("""
            WITH due AS (
              SELECT id FROM relay r WHERE delivered_at IS NULL AND retry_at<=now()
              AND NOT EXISTS(SELECT FROM relay old WHERE old.case_id=r.case_id AND old.arrival<r.arrival AND old.delivered_at IS NULL AND NOT old.parked)
              ORDER BY arrival LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE relay r SET attempts=attempts+1,retry_at=now()+interval '6 seconds'
            FROM due WHERE due.id=r.id RETURNING r.envelope,r.attempts,r.traceparent
            """)
        ).fetchone()
    if not row:
        return
    event = row["envelope"]
    parked = False
    ok = False
    try:
        payload = event["payload"]
        kind = event["event_type"]
        if kind in ("approval.decided", "sms.receipt") and "operation_id" in payload:
            op = payload.pop("operation_id")
            async with state.pool.connection() as db:
                cmd = await (
                    await db.execute(
                        """SELECT command,trace_id FROM commands WHERE case_id=%s
                    AND receipt->>'receipt_id'=%s""",
                        (event["case_id"], op),
                    )
                ).fetchone()
            # The vendor may publish before the command response reaches this process.
            if op and not cmd:
                # A human operation has no worker command. Never lose a parked
                # proposal when the service is still reconciling its receipt.
                async with state.pool.connection() as db:
                    pending = await (
                        await db.execute(
                            """SELECT 1 FROM commands WHERE case_id=%s AND receipt IS NULL AND rejected_at IS NULL
                        AND command->>'action'=%s LIMIT 1""",
                            (
                                event["case_id"],
                                "premium" if kind == "approval.decided" else "schedule",
                            ),
                        )
                    ).fetchone()
                if pending:
                    parked = row["attempts"] >= 3
                    return
            if kind == "approval.decided" and cmd:
                payload["interrupt_id"] = cmd["command"].get("interrupt_id")
            if kind == "approval.decided" and not op:
                async with state.pool.connection() as db:
                    old = await (
                        await db.execute(
                            """SELECT handle FROM approvals
                        WHERE workspace_id=%s AND case_id=%s AND task_id=%s""",
                            (event["workspace_id"], event["case_id"], payload["approval_id"]),
                        )
                    ).fetchone()
                if old:
                    payload["interrupt_id"] = old["handle"]
            if kind == "sms.receipt" and cmd and cmd["trace_id"]:
                payload["trace_id"] = str(cmd["trace_id"])
        if kind == "sms.receipt" and not payload.get("trace_id"):
            ok = True
        else:
            response = await state.worker.post(
                "/events",
                json=event,
                headers={
                    **state.event_headers,
                    **({"traceparent": row["traceparent"]} if row["traceparent"] else {}),
                },
            )
            ok = response.is_success
    except httpx.HTTPError:
        pass
    finally:
        async with state.pool.connection() as db:
            await db.execute(
                """UPDATE relay SET parked=%s,delivered_at=CASE WHEN %s THEN now() END,
                retry_at=now()+least(10,power(2,least(attempts-1,4)))*interval '1 second'
                WHERE id=%s AND delivered_at IS NULL""",
                (parked, ok, event["event_id"]),
            )

    if ok:
        state.last_delivery = time.monotonic()


async def relay_loop(state: Any) -> None:
    probe = 0.0
    while True:
        try:
            if time.monotonic() >= probe:
                try:
                    probe_result = await state.worker.get(
                        "/health/ready", timeout=1, headers=state.event_headers
                    )
                    state.available = probe_result.is_success
                    state.retrying = (
                        frozenset(probe_result.json().get("retrying", []))
                        if state.available
                        else frozenset()
                    )
                except httpx.HTTPError:
                    state.available = False
                    state.retrying = frozenset()
                probe = time.monotonic() + 1
            await forward(state)
            state.relay_beat = time.monotonic()
        except Exception as exc:  # noqa: BLE001 - isolate each background step, never catch cancellation
            state.available = False
            logger.warning("Relay step failed (%s). Retrying.", type(exc).__name__)
            await asyncio.sleep(1)
        await asyncio.sleep(0.15)


def service(request: Request) -> Vendor:
    state = request.app.state
    if not hmac.compare_digest(state.worker_auth, request.headers.get("authorization", "")):
        raise HTTPException(401)
    if not state.enabled:
        raise HTTPException(403)
    return state.service


class Failure(BaseModel):
    workspace_id: UUID
    case_id: UUID
    id: UUID
    reference: str


@router.post("/failures")
async def failure(request: Request, body: Failure):
    state = request.app.state
    service(request)
    async with state.pool.connection() as db:
        # If the BFF or worker died after a commit, return the saved receipt
        # instead of treating a completed operation as a new failure.
        row = await (
            await db.execute(
                """SELECT receipt,rejected_at,command->>'action' AS action
              FROM commands WHERE request_id=%s AND workspace_id=%s AND case_id=%s AND reference=%s""",
                (body.id, body.workspace_id, body.case_id, body.reference),
            )
        ).fetchone()
        if row and row["receipt"]:
            await db.execute(
                "UPDATE activity SET resolved_at=now() WHERE failure_id=%s AND resolved_at IS NULL",
                (body.id,),
            )
            return {"receipt": row["receipt"], "action": row["action"]}
        pending = bool(
            row and not row["rejected_at"] and row["action"] not in ("review", "failure", "note")
        )
        if pending:
            await db.execute(
                "UPDATE commands SET reconcile_at=now() WHERE request_id=%s AND receipt IS NULL",
                (body.id,),
            )
        await db.execute(
            """INSERT INTO activity(workspace_id,case_id,failure_id,source,body,occurred_at,failed)
            VALUES(%s,%s,%s,'Otto','Otto could not finish this request. Check the outcome before retrying.',now(),true)
            ON CONFLICT(failure_id) DO NOTHING""",
            (body.workspace_id, body.case_id, body.id),
        )
    return {"recorded": True, "pending": pending}


@router.get("/cases")
async def eligible(request: Request):
    client = service(request)
    try:
        rows = [row for row in await client.assigned() if row.pop("polled")]
        if investigations.ENABLED:
            async with request.app.state.pool.connection() as db:
                active = await (
                    await db.execute("SELECT workspace_id,case_id FROM investigations")
                ).fetchall()
            keys = {(str(r["workspace_id"]), str(r["case_id"])) for r in active}
            rows = [r for r in rows if (r["workspace_id"], r["case_id"]) not in keys]
        return rows
    except HTTPException as exc:
        if exc.status_code == 401:
            return []
        raise


def capabilities(f: Facts) -> list[str]:
    p = f.parcel
    actions = ["reply", "review"]
    if (
        p["sms_consent"]
        and f.consent_current
        and not p["sms_opted_out"]
        and p["sms_mode"] != "disabled"
    ):
        if p["can_plan"]:
            actions.append("schedule")
        if p["status"] == "scheduled" and p["fired_at"]:
            actions.append("send")
    if f.can_assist:
        actions.append("assist")
    if f.slots:
        actions.append("book")
    return [a for a in actions if a == "review" or a in f.permissions]


@router.get("/cases/{reference}")
async def read(request: Request, reference: str) -> Assigned:
    client = service(request)
    try:
        f = await client.facts(reference)
        notes = await client.notes(reference) if "notes" in f.permissions else []
    except HTTPException as exc:
        if exc.status_code == 401:
            raise HTTPException(404) from None
        raise
    p = f.parcel
    if p["owner"] != request.app.state.principal:
        raise HTTPException(404)
    p["owner"] = "otto"
    p["verified_access"] = bool(p.get("evidence_id") and f.finding and f.finding.strip())
    p["internal_notes"] = [n["body"][:500] for n in notes if n["current"] and n["verified"]][-4:]
    return Assigned.model_validate(
        {
            "workspace_id": f.workspace,
            "case_id": f.case_id,
            "assignment": f.assignment,
            "commitment_id": f.commitment_id,
            "parcel": p,
            "request_event": f.consent_id,
            "finding": f.finding,
            "actions": capabilities(f),
            "delivery_options": f.slots,
        }
    )


async def lookup(state: Any, cmd: Command, reference: str) -> Any:
    async with state.pool.connection() as db:
        row = await (
            await db.execute("SELECT * FROM commands WHERE request_id=%s", (cmd.request_id,))
        ).fetchone()
    if row and (row["reference"] != reference or Command.model_validate(row["command"]) != cmd):
        raise HTTPException(409, "Command ID already used.")
    return row


@router.post("/cases/{reference}/actions")
async def execute(request: Request, reference: str, body: dict[str, Any]):
    client = service(request)
    state = request.app.state
    try:
        cmd = Command.model_validate(body)
    except ValidationError:
        raise HTTPException(403, "Unsupported worker command.") from None
    row = await lookup(state, cmd, reference)
    if not row:
        f = await client.facts(reference)
        p = f.parcel
        if p["owner"] != state.principal or p["control_version"] != cmd.expected_version:
            raise HTTPException(409)
        if cmd.action == "send" and cmd.generation != p["generation"]:
            raise HTTPException(409, "The promised check has changed.")
        if cmd.action == "schedule" and cmd.evidence_id != f.consent_id:
            raise HTTPException(409, "Consent has changed.")
        if cmd.action == "note":
            if "notes" not in f.permissions or not cmd.body or not cmd.body.strip():
                raise HTTPException(403)
        elif cmd.action == "premium" or (cmd.action == "book" and cmd.approval_id):
            if cmd.action not in f.permissions:
                raise HTTPException(403)
        elif cmd.action not in (*capabilities(f), "failure"):
            raise HTTPException(403)
        async with state.pool.connection() as db:
            await db.execute(
                """INSERT INTO commands(workspace_id,case_id,reference,assignment,request_id,upstream_id,command,trace_id,traceparent)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (
                    f.workspace,
                    f.case_id,
                    reference,
                    f.assignment,
                    cmd.request_id,
                    cmd.request_id,
                    Jsonb(cmd.model_dump(mode="json")),
                    cmd.trace_id,
                    parent_of(request),
                ),
            )
        row = await lookup(state, cmd, reference)
    return await submit_saved(state, client, cmd, reference, row)


async def reconcile_loop(state: Any) -> None:
    """Recover abandoned correlations through the original vendor operation only."""
    while True:
        await asyncio.sleep(2)
        try:
            async with state.pool.connection() as db:
                row = await (
                    await db.execute("""WITH due AS (
                    SELECT request_id FROM commands WHERE receipt IS NULL AND rejected_at IS NULL
                    AND command->>'action' IN ('schedule','premium','book','send','reply','assist')
                    AND reconcile_at<=now() ORDER BY reconcile_at LIMIT 1 FOR UPDATE SKIP LOCKED)
                    UPDATE commands c SET reconcile_at=now()+interval '30 seconds' FROM due
                    WHERE c.request_id=due.request_id RETURNING c.*""")
                ).fetchone()
            if not row:
                continue
            cmd = Command.model_validate(row["command"])
            # A replay with the same fingerprint returns a prior receipt even
            # after takeover. Never originate abandoned work while still valid.
            try:
                facts = await state.service.facts(row["reference"])
                if (
                    facts.assignment == row["assignment"]
                    and facts.parcel["control_version"] == cmd.expected_version
                ):
                    continue
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
            await submit_saved(state, state.service, cmd, row["reference"], row)
        except Exception as exc:  # noqa: BLE001 - isolate each background step, never catch cancellation
            logger.warning("Command reconciliation deferred (%s).", type(exc).__name__)


async def submit_saved(state: Any, client: Vendor, cmd: Command, reference: str, row: Any):
    if row["rejected_at"]:
        raise HTTPException(403, "Command rejected.")
    trace_parent.set(row["traceparent"])
    if row["receipt"]:
        return JSONResponse(row["receipt"], status_code=202 if cmd.action == "book" else 200)
    data = cmd.model_dump(
        mode="json", exclude_none=True, exclude={"events", "trace_id", "interrupt_id"}
    )
    data.update(request_id=str(row["upstream_id"]), assignment=row["assignment"])
    if cmd.action == "note":
        # No worker-supplied visibility, subject or assertion of verification.
        data.update(scope="case", visibility="internal", verified=False)
    private = cmd.action in ("review", "failure")
    occurred_at = None
    if private:
        f = await client.facts(reference)
        occurred_at = f.parcel["clock_at"]
        if f.assignment != row["assignment"] or f.parcel["control_version"] != cmd.expected_version:
            raise HTTPException(409)
        receipt = {
            "request_id": str(cmd.request_id),
            "receipt_id": str(cmd.request_id),
            "version": cmd.expected_version,
            "status": "recorded",
        }
        if cmd.action == "failure" and f.consent_id == cmd.evidence_id and f.parcel["can_plan"]:
            receipt = await client.submit(reference, dict(data, action="cancel"))
    else:
        try:
            receipt = await client.submit(reference, data)
        except HTTPException as exc:
            if exc.status_code in (403, 404, 422):
                async with state.pool.connection() as db:
                    await db.execute(
                        "UPDATE commands SET rejected_at=now() WHERE request_id=%s AND receipt IS NULL",
                        (cmd.request_id,),
                    )
            if exc.status_code == 409:
                async with state.pool.connection() as db:
                    await db.execute(
                        "DELETE FROM commands WHERE request_id=%s AND receipt IS NULL",
                        (cmd.request_id,),
                    )
            raise
    async with state.pool.connection() as db:
        saved = await db.execute(
            "UPDATE commands SET receipt=%s WHERE request_id=%s AND receipt IS NULL",
            (Jsonb(receipt), cmd.request_id),
        )
        if saved.rowcount:
            await db.execute(
                """INSERT INTO activity(workspace_id,case_id,receipt_id,trace_id,decision,source,body,occurred_at,failed)
            VALUES(%s,%s,%s,%s,%s,'Otto',%s,%s,%s)""",
                (
                    row["workspace_id"],
                    row["case_id"],
                    receipt["receipt_id"],
                    cmd.trace_id,
                    cmd.action not in ("failure", "note"),
                    (
                        "Otto could not finish this request. Review required."
                        if cmd.action == "failure"
                        else cmd.body
                    )
                    if private
                    else None,
                    occurred_at,
                    cmd.action == "failure",
                ),
            )
            await db.execute(
                "UPDATE relay SET handled=true WHERE case_id=%s AND id=ANY(%s)",
                (row["case_id"], cmd.events),
            )
    return JSONResponse(receipt, status_code=202 if cmd.action == "book" else 200)

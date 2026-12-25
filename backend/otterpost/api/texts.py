"""Real texts: sending what was written, and taking in receipts, replies and STOP.

A text joins the outbox in the same transaction as the turn that wrote it. It is claimed and
reserved in the database before Twilio is called, so nothing is ever sent twice.
"""

import asyncio
import logging
from copy import deepcopy
from typing import Any
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request, Response

from otterpost.adapters.twilio import INBOUND, OPT_OUT, RESULTS, STATUS, Phone, Rejected, segments
from otterpost.api import queues
from otterpost.api.cases import belonging, lookup, save
from otterpost.domain import events
from otterpost.domain.case import Data

logger = logging.getLogger(__name__)
router = APIRouter()
# Receipts arrive in any order. Only stronger evidence replaces what is recorded.
LATER = {
    "submitting": {"uncertain", "queued", "sent", "delivered", "failed"},
    "uncertain": {"queued", "sent", "delivered", "failed"},
    "queued": {"sent", "delivered", "failed"},
    "sent": {"delivered", "failed"},
    "failed": {"delivered"},
}


async def stopped(db: Any, phone: Phone) -> bool:
    sql = "SELECT 1 FROM text_optouts WHERE customer_id=%s"
    return bool(await (await db.execute(sql, (phone.customer,))).fetchone())


# Sending


async def loop(state: Any) -> None:
    """Send whatever is in the outbox, separately from Otto's own work."""
    async with httpx.AsyncClient(timeout=10, trust_env=False) as http:
        while True:
            try:
                async with state.pool.connection() as db:
                    rows = await queues.due(db)
            except Exception as exc:  # noqa: BLE001 - the next pass tries again
                logger.warning("Outbox unavailable (%s)", type(exc).__name__)
                rows = []
            for row in rows:
                try:
                    await deliver(state, http, row)
                except Exception as exc:  # noqa: BLE001 - one bad text never holds up the next
                    logger.warning("Text deferred (%s)", type(exc).__name__)
            await asyncio.sleep(0.5)


async def deliver(state: Any, http: httpx.AsyncClient, item: Data) -> None:
    key = item["id"]
    if item["status"] == "sending":
        # The sender stopped partway. Only the carrier's receipt can say what happened.
        await settle(state, key, "uncertain", None)
        return
    async with state.gate, state.pool.connection() as db:
        body = await take(state, db, item)
    if body is None:
        return
    try:
        # Finish well inside the claim, so nobody else can think this sender has gone.
        async with asyncio.timeout(queues.CLAIM - 10):
            status, sid = await state.phone.submit(http, key, body)
    except TimeoutError:
        status, sid = "uncertain", None
    await settle(state, key, status, sid)


async def take(state: Any, db: Any, item: Data) -> str | None:
    """Claim one text and check it can still go. The claim is saved before Twilio is called."""
    key = item["id"]
    row = await lookup(db, item["workspace_id"], item["reference"])
    if not row or not await queues.claim(db, key):
        return None
    s = deepcopy(row["document"])
    m = find(s, key)
    assert m
    await reserve(state, db, row, s, m)
    status = m["text"]["status"]
    if status != "submitting":
        await queues.close(db, key, "uncertain" if status == "uncertain" else "dropped")
    await save(db, row, s)
    return m["body"] if status == "submitting" else None


def find(s: Data, key: UUID) -> Data | None:
    return next((m for m in s["history"] if (m.get("text") or {}).get("id") == str(key)), None)


async def reserve(state: Any, db: Any, row: Data, s: Data, m: Data) -> None:
    """The last look before money is spent. Consent, STOP and the day's limit are read again here."""
    phone: Phone | None = state.phone
    if state.stopped or not s["texts"]:
        events.text_result(s, m, "stopped")
        return
    if not phone or phone.mode != "live" or s["phone"] != phone.enrolment:
        events.text_result(s, m, "failed", "real texts are switched off")
        return
    size = segments(m["body"])
    spent = await (
        await db.execute(
            """SELECT coalesce(sum(segments),0)::int AS total FROM texts
            WHERE billing_day=(now() AT TIME ZONE 'UTC')::date"""
        )
    ).fetchone()
    if spent["total"] + size > phone.limit:
        events.text_result(s, m, "failed", "today's limit on real texts was reached")
        return
    added = await db.execute(
        """INSERT INTO texts(id,workspace_id,reference,customer_id,segments,status)
        VALUES(%s,%s,%s,%s,%s,'submitting') ON CONFLICT DO NOTHING""",
        (m["text"]["id"], row["workspace_id"], row["reference"], row["customer_id"], size),
    )
    m["text"]["status"] = "submitting" if added.rowcount else "uncertain"


async def settle(state: Any, key: UUID, status: str, sid: str | None) -> None:
    """Record an outcome from the API or a signed receipt, whichever comes first."""
    async with state.gate, state.pool.connection() as db:
        sql = "SELECT * FROM texts WHERE id=%s FOR UPDATE"
        text = await (await db.execute(sql, (key,))).fetchone()
        if not text:
            raise HTTPException(404)
        if sid and text["sid"] not in (None, sid):
            raise HTTPException(409)
        if sid and not text["sid"]:
            await db.execute("UPDATE texts SET sid=%s WHERE id=%s", (sid, key))
        if status not in LATER.get(text["status"], ()):
            return
        await db.execute("UPDATE texts SET status=%s WHERE id=%s", (status, key))
        await queues.close(db, key, "uncertain" if status == "uncertain" else "done")
        row = await lookup(db, text["workspace_id"], text["reference"])
        s = deepcopy(row["document"]) if row else None
        m = find(s, key) if s else None
        if row and s and m:
            events.text_result(s, m, status)
            await save(db, row, s)


# Receiving


def enrolled(request: Request) -> Phone:
    phone = request.app.state.phone
    if not phone:
        raise HTTPException(404)
    return phone


@router.post(STATUS + "{key}")
async def receipt(request: Request, key: UUID):
    form = await signed(request)
    status = RESULTS.get(form.get("MessageStatus", ""))
    if not status:
        raise HTTPException(422)
    await settle(request.app.state, key, status, form["MessageSid"])
    return Response(status_code=204)


async def signed(request: Request) -> dict[str, str]:
    try:
        return await enrolled(request).verify(request)
    except Rejected as exc:
        raise HTTPException(exc.status) from None


@router.post(INBOUND)
async def inbound(request: Request):
    form = await signed(request)
    state = request.app.state
    # An unknown sender gets the same empty answer, and their text isn't kept.
    if form.get("From") == state.phone.to:
        body = "STOP" if form.get("OptOutType") == "STOP" else form.get("Body", "").strip()
        if 0 < len(body) <= 1600:
            async with state.gate, state.pool.connection() as db:
                await take_in(state, db, form["MessageSid"], body)
    return Response("<Response/>", media_type="application/xml")


async def take_in(state: Any, db: Any, sid: str, body: str) -> None:
    customer = state.phone.customer
    new = await db.execute(
        "INSERT INTO text_inbound(sid,customer_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",
        (sid, customer),
    )
    if not new.rowcount:
        return
    if body.upper() in OPT_OUT:
        await stop(state, db)
        return
    if state.stopped:
        return
    rows = await belonging(db, customer)
    # A text carries no parcel number. Never guess between parcels, let the customer choose.
    open_cases = [r for r in rows if not r["document"]["delivered_at"]]
    likely = [r for r in rows if r["document"]["texts"]] or open_cases or rows
    if len(likely) == 1:
        await hear(db, likely[0], body)
    elif likely:
        await db.execute("UPDATE text_inbound SET body=%s WHERE sid=%s", (body, sid))
        await refresh(db, customer)


async def hear(db: Any, row: Data, body: str) -> None:
    s = deepcopy(row["document"])
    events.receive(s, body, "sms")
    await save(db, row, s)


async def refresh(db: Any, customer: UUID) -> None:
    """Tell open pages to read the case again."""
    await db.execute("UPDATE otto_cases SET revision=revision+1 WHERE customer_id=%s", (customer,))


async def stop(state: Any, db: Any) -> None:
    """STOP covers every parcel, outlasts a demo reset, and nothing in the product undoes it."""
    customer = state.phone.customer
    await db.execute(
        "INSERT INTO text_optouts(customer_id) VALUES(%s) ON CONFLICT DO NOTHING", (customer,)
    )
    await db.execute("UPDATE text_inbound SET body=NULL WHERE customer_id=%s", (customer,))
    for row in await belonging(db, customer):
        s = deepcopy(row["document"])
        s["can_sms"] = False
        events.stop_texts(s)
        await save(db, row, s)
    state.stopped = True


async def waiting(db: Any, customer: Any) -> Data | None:
    return await (
        await db.execute(
            """SELECT sid,body FROM text_inbound WHERE customer_id=%s AND body IS NOT NULL
            ORDER BY received_at,sid LIMIT 1 FOR UPDATE""",
            (customer,),
        )
    ).fetchone()


async def press(state: Any, user: Data, ref: str, action: str) -> Data:
    """The website's own controls for the enrolled phone. The caller already holds the gate."""
    if user["account_id"] != state.phone.customer:
        raise HTTPException(409, "Texts aren't available for this account.")
    async with state.pool.connection() as db:
        if action == "sms_stop":
            await stop(state, db)
        elif action == "sms_select":
            text = await waiting(db, user["account_id"])
            row = await lookup(db, user["workspace_id"], ref)
            if not text or not row or state.stopped:
                raise HTTPException(409, "No text is waiting for a parcel.")
            await hear(db, row, text["body"])
            await db.execute("UPDATE text_inbound SET body=NULL WHERE sid=%s", (text["sid"],))
            await refresh(db, user["account_id"])
        else:
            raise HTTPException(409, "Use your phone to reply.")
    return {"receipt_id": str(uuid4()), "status": "accepted"}

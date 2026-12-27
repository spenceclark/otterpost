"""Run Otto on every case. Persist first, think outside the locks, commit effects and words together."""

import asyncio
import hashlib
import json
import logging
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import Any
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from otterpost.adapters.twilio import present
from otterpost.api import knowledge, memory, queues, review
from otterpost.api.vendor import Facts, Unreachable, Vendor
from otterpost.domain import events
from otterpost.domain.case import (
    Data,
    Refused,
    called_off,
    dt,
    given,
    initial,
    log,
    projection,
    replay,
    require,
    wake,
)

logger = logging.getLogger(__name__)
ATTEMPTS = 3
PATIENCE = 45  # Seconds a customer waits for an unreachable Otto before a person is asked.
# How long Logistics can fail to answer before it counts as an outage.
GRACE = timedelta(seconds=15)
FAULTS = (HTTPException, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError)


# Storage


async def lookup(db: Any, workspace: Any, ref: str) -> Data | None:
    """Lock a case and read it with its inbox, what is known about its customer, and its depot."""
    sql = "SELECT * FROM otto_cases WHERE workspace_id=%s AND reference=%s FOR UPDATE"
    row = await (await db.execute(sql, (workspace, ref))).fetchone()
    if row:
        row["inbox"], row["document"]["reasons"] = await queues.waiting(db, workspace, ref)
        if memory.enabled():
            row["document"]["memory"] = await memory.load(db, row)
        if knowledge.enabled():
            row["document"]["knowledge"] = await knowledge.load(db, row)
    return row


async def belonging(db: Any, customer: Any) -> list[Data]:
    """Every case of one customer that Otto has read."""
    sql = """SELECT workspace_id,reference FROM otto_cases
        WHERE customer_id=%s AND document ? 'now' ORDER BY reference"""
    keys = await (await db.execute(sql, (customer,))).fetchall()
    rows = [await lookup(db, k["workspace_id"], k["reference"]) for k in keys]
    return [row for row in rows if row]


def stored(s: Data) -> Jsonb:
    return Jsonb({k: v for k, v in s.items() if k not in ("reasons", "memory", "knowledge")})


async def save(
    db: Any, row: Data, s: Data, closed: str = "dropped", turn: str | None = None
) -> None:
    """Keep the case, its inbox, its outbox, its depot and the customer's memory together. `closed`
    says how finished wake-ups ended.

    A new reason to wake Otto interrupts any turn in progress, so he thinks again with it in view.
    """
    fresh = s["reasons"] != row["document"]["reasons"]
    await db.execute(
        """UPDATE otto_cases SET document=%s, revision=revision+1,
        lease=CASE WHEN %s THEN NULL ELSE lease END,
        lease_until=CASE WHEN %s THEN NULL ELSE lease_until END,
        retry_at=CASE WHEN %s THEN NULL ELSE retry_at END,
        failures=CASE WHEN %s THEN 0 ELSE failures END
        WHERE workspace_id=%s AND reference=%s""",
        (stored(s), *[fresh] * 4, row["workspace_id"], row["reference"]),
    )
    if fresh:
        row["failures"] = 0
        await queues.receive(db, row, s, closed, turn)
    await queues.post(db, row, s, turn)
    await memory.store(db, row, s)
    await knowledge.store(db, row, s)
    row["revision"] += 1
    row["document"] = s


def advised(s: Data) -> Data | None:
    return given(s) if "knowledge" in s else None


async def record(db: Any, row: Data, turn: Data, outcome: str) -> None:
    await db.execute(
        """INSERT INTO otto_turns(id,workspace_id,reference,clock_at,outcome,trace)
        VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (
            turn["id"],
            row["workspace_id"],
            row["reference"],
            row["document"]["now"],
            outcome,
            Jsonb(turn["trace"]),
        ),
    )


async def turns(state: Any, workspace: Any, ref: str) -> list[Data]:
    async with state.pool.connection() as db:
        return await (
            await db.execute(
                """SELECT id,created_at,clock_at,outcome,trace FROM otto_turns
                WHERE workspace_id=%s AND reference=%s ORDER BY created_at DESC LIMIT 50""",
                (workspace, ref),
            )
        ).fetchall()


# Portal


async def attach(state: Any, p: Data, user: Data, staff: bool, customer_id: Any) -> None:
    """Add Otto's side of the case to a portal read, and learn from it what he can't see himself.

    Logistics hides a case from Otto once it is delivered or a person takes over. Only a
    signed-in read of the same parcel can then bring the document up to date.
    """
    if not state.enabled:
        return
    async with state.pool.connection() as db:
        row = await lookup(db, user["workspace_id"], p["reference"])
        if not row:
            await db.execute(
                """INSERT INTO otto_cases(workspace_id,reference,customer_id,customer_name,document)
                VALUES(%s,%s,%s,%s,%s)""",
                (
                    user["workspace_id"],
                    p["reference"],
                    customer_id,
                    p["customer_name"],
                    stored(initial()),
                ),
            )
            row = await lookup(db, user["workspace_id"], p["reference"])
            assert row
        s = deepcopy(row["document"])
        present(p, state.phone, state.stopped, customer_id)
        events.observe(s, p, row["customer_name"], p["owner"])
        del p["phone"]
        if state.phone and not staff:
            p["sms_clarification"] = await unplaced(db, customer_id)
        if s != row["document"]:
            await save(db, row, s)
    state.clock = p["clock_at"]
    p["support"] = events.view(s, row["revision"], staff)
    p["pending_messages"] = sum(r["kind"] == "customer" for r in s["reasons"])
    merge(p, s, staff)


async def unplaced(db: Any, customer: Any) -> bool:
    """Whether a text is waiting for the customer to say which parcel it is about."""
    sql = "SELECT 1 FROM text_inbound WHERE customer_id=%s AND body IS NOT NULL"
    return bool(await (await db.execute(sql, (customer,))).fetchone())


async def known(state: Any, user: Data) -> list[Data]:
    """This customer's cases, for a signed-in page while Logistics can't be asked."""
    async with state.pool.connection() as db:
        rows = await belonging(db, user["account_id"])
    return [r for r in rows if r["workspace_id"] == user["workspace_id"]]


async def remembered(state: Any, user: Data, ref: str) -> Data:
    """A customer's page during an outage, built from what was last read and said."""
    async with state.pool.connection() as db:
        row = await lookup(db, user["workspace_id"], ref)
        if not row or row["customer_id"] != user["account_id"] or "now" not in row["document"]:
            raise HTTPException(404)
        waiting = bool(state.phone) and await unplaced(db, user["account_id"])
    s = row["document"]
    p: Data = {
        "reference": ref,
        "customer_name": row["customer_name"],
        "control_version": s["version"],
        "owner": s["owner"],
        "clock_at": s["now"],
        "eta": s["eta"],
        "scan_at": s["scan_at"],
        "scan_status": s["scan_status"],
        "tracking_uncertain": s["tracking_uncertain"],
        "delivered_at": s["delivered_at"],
        "dispute_open": s["dispute"],
        "booking_status": (s["redelivery"] or {}).get("booking"),
        "unreachable_since": (s.get("unreachable") or {}).get("since") or s["now"],
        "automation_enabled": not state.paused,
        "paused": state.paused,
        "sms_mode": "simulated",
        "sms_contact": "demo number",
        "sms_opted_out": not s["can_sms"],
        "sms_consent": False,
        "can_release_sms": False,
        "can_request_delay": False,
        "due_at": None,
        "status": None,
        "timeline": [
            {
                "sequence": m["sequence"],
                "source": row["customer_name"] + (" · SMS" if m["channel"] == "sms" else "")
                if m.get("inbound")
                else m["source"],
                "body": m["body"],
                "occurred_at": m["at"],
            }
            for m in s["history"]
            if m["shared"] and m.get("sequence")
        ],
        "support": events.view(s, row["revision"], False),
        "pending_messages": sum(r["kind"] == "customer" for r in s["reasons"]),
    }
    present(p, state.phone, state.stopped, user["account_id"])
    del p["phone"]
    p["sms_clarification"] = waiting
    merge(p, s, False)
    return p


def merge(p: Data, s: Data, staff: bool) -> None:
    """Put Otto's messages into the Logistics timeline, keeping cause before effect."""
    order: dict[int, tuple[int, int]] = {}
    prior = 0
    for m in s["history"]:
        if m.get("sequence"):
            prior = m["sequence"]
            continue
        if not m["shared"] and not staff:
            continue
        source = m["source"]
        text = m.get("channel") == "sms"
        if m.get("inbound"):
            source = p["customer_name"] + (" · SMS" if text else "")
        elif text:
            source = "SMS" if m.get("text") else "Simulated SMS"
        order[-m["id"]] = (prior, m["id"])
        p["timeline"].append(
            {
                "sequence": -m["id"],
                "source": source,
                "body": m["body"],
                "occurred_at": m["at"],
                **({"delivery": m["text"]["status"]} if m.get("text") else {}),
                **({"automatic": True} if m["shared"] and m["source"] == events.SYSTEM else {}),
                **(
                    {
                        "audience": "shared" if m["shared"] else "dispatch",
                        "author": m["source"],
                        "keeps": m.get("keeps") or [],
                    }
                    if staff
                    else {}
                ),
            }
        )
    p["timeline"].sort(
        key=lambda r: (dt(r["occurred_at"]), order.get(r["sequence"], (r["sequence"], 0)))
    )


async def command(state: Any, client: Vendor, user: Data, ref: str, b: Data) -> Data:
    """A button press in either portal. The caller has already refreshed the case."""
    if not state.enabled:
        raise HTTPException(404)
    staff = user["role"] == "operator"
    name = (await client.request("/api/v1/identity"))["actor"]["name"] if staff else ""
    return await receipted(
        state,
        user,
        ref,
        b,
        lambda s: (
            events.staff_command(s, b, str(user["account_id"]), name)
            if staff
            else events.customer_command(s, b)
        ),
    )


async def message(state: Any, user: Data, ref: str, b: Data, channel: str = "web") -> Data:
    """Hold a customer's message here once Logistics stops taking them."""
    body = b.get("body")
    if not isinstance(body, str) or not body.strip() or len(body) > 2000:
        raise HTTPException(422, "Enter a message.")
    return await receipted(state, user, ref, b, lambda s: events.receive(s, body, channel))


async def receipted(state: Any, user: Data, ref: str, b: Data, change: Any) -> Data:
    actor = str(user["account_id"])
    fingerprint = hashlib.sha256(json.dumps([ref, actor, b], sort_keys=True).encode()).hexdigest()
    async with state.pool.connection() as db:
        row = await lookup(db, user["workspace_id"], ref)
        if not row or (user["role"] == "customer" and row["customer_id"] != user["account_id"]):
            raise HTTPException(404)
        old = await (
            await db.execute("SELECT * FROM otto_receipts WHERE request_id=%s", (b["request_id"],))
        ).fetchone()
        if old:
            if old["fingerprint"] != fingerprint:
                raise HTTPException(409, "Request ID already used.")
            return old["result"]
        s = deepcopy(row["document"])
        try:
            if "revision" in b:
                require(
                    b["revision"] == row["revision"], "The case changed. Review it and try again."
                )
            change(s)
        except Refused as exc:
            raise HTTPException(409, str(exc)) from None
        except KeyError, TypeError, AttributeError:
            raise HTTPException(422, "Check the request fields.") from None
        await save(db, row, s)
        result = {
            "request_id": b["request_id"],
            "receipt_id": str(uuid4()),
            "revision": row["revision"],
            "status": "accepted",
        }
        await db.execute(
            """INSERT INTO otto_receipts(workspace_id,reference,actor_id,request_id,fingerprint,result)
            VALUES(%s,%s,%s,%s,%s,%s)""",
            (user["workspace_id"], ref, actor, b["request_id"], fingerprint, Jsonb(result)),
        )
        return result


async def briefed(state: Any, user: Data, ref: str, note: str) -> None:
    """Keep the reason a person gave when they handed the case back."""
    async with state.pool.connection() as db:
        row = await lookup(db, user["workspace_id"], ref)
        if row:
            await save(db, row, {**row["document"], "briefing": note.strip()[:1000]})


async def proof(state: Any, event: Data) -> None:
    """Signed delivery proof still arrives after Logistics has hidden the case from Otto."""
    async with state.pool.connection() as db:
        row = await lookup(db, event["workspace_id"], event["reference"])
        if not row or "now" not in row["document"]:
            return
        s = deepcopy(row["document"])
        if s["delivered_at"] or event["case_version"] < s["version"]:
            return
        s["version"] = event["case_version"]
        events.delivered(s, event["occurred_at"])
        await save(db, row, s)


# Otto


def absorb(state: Any, s: Data, row: Data, facts: Facts | None) -> None:
    if facts:
        if facts.workspace != row["workspace_id"] or facts.customer_id != row["customer_id"]:
            raise ValueError("Case scope mismatch")
        present(facts.parcel, state.phone, state.stopped, facts.customer_id)
        events.observe(s, facts.parcel, row["customer_name"], "otto", facts.model_dump(mode="json"))
        return
    if state.outage:
        events.lose(s, state.clock or s["now"], state.outage, datetime.now(UTC))
        return
    events.regain(s)
    if state.clock and dt(state.clock) > dt(s["now"]):
        s["now"] = state.clock


async def think(state: Any, row: Data, lease: UUID) -> None:
    """One turn. The worker works on a copy, then the same actions are committed here under lock."""
    ref = row["reference"]
    before = row["document"]
    turn: Data | None = None
    try:
        notes = []
        if not before["delivered_at"] and not state.outage:
            notes = [
                n["body"]
                for n in await state.service.notes(ref)
                if n["visibility"] == "internal" and n["current"] and n["verified"]
            ]
        response = await state.worker.post(
            "/turn",
            headers=state.event_headers,
            json={"case": projection(before), "notes": notes},
            timeout=105,
        )
        response.raise_for_status()
        turn = response.json()
        assert turn
        if turn["error"]:
            raise ValueError(turn["error"])
        async with state.gate:
            hidden = before["delivered_at"] or state.outage
            facts = None if hidden else await state.service.facts(ref)
            async with state.pool.connection() as db:
                saved = await lookup(db, row["workspace_id"], ref)
                s = None
                if not saved or saved["lease"] != lease:
                    outcome = "superseded"
                else:
                    s = deepcopy(saved["document"])
                    absorb(state, s, row, facts)
                    if (
                        s["reasons"] != before["reasons"]
                        or s["owner"] != "otto"
                        or bool(s.get("unreachable")) != bool(before.get("unreachable"))
                        or s.get("memory") != before.get("memory")
                        or advised(s) != advised(before)
                        or called_off(s) != called_off(before)
                    ):
                        # Something new happened while he was thinking, or something he was given has
                        # changed or been removed. Start again with it in view.
                        outcome = "superseded"
                    else:
                        replay(s, turn["calls"])
                        outcome = "committed"
                # The turn goes in first, because his wake-ups and his texts both point to it.
                await record(db, row, turn, outcome)
                if saved and s:
                    done = outcome == "committed"
                    await save(
                        db, saved, s, "handled" if done else "dropped", turn["id"] if done else None
                    )
                    await db.execute(
                        """UPDATE otto_cases SET lease=NULL, lease_until=NULL
                        WHERE workspace_id=%s AND reference=%s AND lease=%s""",
                        (row["workspace_id"], ref, lease),
                    )
        return
    except HTTPException as exc:
        # Delivered or taken over during the turn. The next read of the case explains which.
        # Logistics being out of reach isn't Otto's failure either.
        failed = exc.status_code not in (403, 404) and not isinstance(exc, Unreachable)
        reason = type(exc).__name__
    except Exception as exc:  # noqa: BLE001 - background work must always release its lease
        failed = True
        reason = str(exc) if isinstance(exc, Refused) else type(exc).__name__
    logger.warning("Turn not committed (%s)", reason)
    async with state.pool.connection() as db:
        saved = await lookup(db, row["workspace_id"], ref)
        if turn:
            turn["trace"]["not_committed"] = reason
            await record(db, row, turn, "failed")
        if saved and saved["lease"] == lease:
            await db.execute(
                """UPDATE otto_cases SET lease=null, lease_until=null, failures=failures+%s,
                retry_at=now()+(failures+1)*interval '3 seconds', revision=revision+1
                WHERE workspace_id=%s AND reference=%s""",
                (int(failed), row["workspace_id"], ref),
            )


async def deliver_effect(state: Any, row: Data, s: Data, facts: Facts) -> bool:
    """Send one redelivery step to Logistics, using its saved ID for every retry."""
    e = next((e for e in s["effects"] if e["state"] == "pending"), None)
    if not e:
        return False
    if not e.get("body"):
        p = facts.parcel
        body = {
            "request_id": e["id"],
            "action": e["action"],
            "expected_version": p["control_version"],
            "assignment": facts.assignment,
        }
        if e["action"] != "assist":
            body.update(slot=e["slot"], evidence_id=p["evidence_id"])
            if e["action"] == "book" and e["slot"] == "premium-am":
                body["approval_id"] = p["task_id"]
        # Commit exactly what will be sent before sending it.
        e["body"] = body
        return True
    try:
        receipt = await state.service.submit(row["reference"], e["body"])
    except httpx.HTTPError:
        return False
    except HTTPException as exc:
        if exc.status_code in (429, 503):
            return False
        e["attempts"] = e.get("attempts", 0) + 1
        if exc.status_code == 409 and e["attempts"] < 3:
            e["body"] = None
            return True
        e.update(state="failed", error=str(exc.detail))
        log(s, f"{e['about']} failed · {exc.detail}", "Service")
        wake(s, "redelivery", f"{e['about']} was refused: {exc.detail}")
        return True
    e.update(state="sent", receipt=receipt["receipt_id"])
    log(s, f"{e['about']} accepted by Logistics", "Service")
    return True


async def sweep(state: Any, row: Data, assigned: set[str]) -> None:
    """Bring one case up to date, keep its deadlines, then start a turn if there is a reason to."""
    key = (row["workspace_id"], row["reference"])
    async with state.gate:
        facts = None
        if row["reference"] in assigned:
            facts = await state.service.facts(row["reference"])
            # After the clock moves, give the courier poll a moment before anyone acts on old scans.
            if facts.parcel["fresh"]:
                state.settling.pop(key, None)
            elif monotonic() - state.settling.setdefault(key, monotonic()) < 3:
                return
        async with state.pool.connection() as db:
            current = await lookup(db, *key)
            if not current or "now" not in current["document"]:
                return
            row = current
            s = deepcopy(row["document"])
            absorb(state, s, row, facts)
            # In an outage nobody can take a case over, so the last known owner still holds it.
            visible = facts is not None or bool(s["delivered_at"]) or bool(state.outage)
            mine = s["owner"] == "otto" and visible
            waiting = bool(s["reasons"]) and mine
            if waiting and not state.available:
                since = state.waiting.setdefault(key, monotonic())
            else:
                state.waiting.pop(key, None)
                since = None
            stuck = mine and (not state.available or row["failures"] >= 2)
            events.tick(s, stuck)
            if waiting and (
                row["failures"] >= ATTEMPTS or (since and monotonic() - since > PATIENCE)
            ):
                events.give_up(s)
            if facts and mine:
                await deliver_effect(state, row, s, facts)
            if s != row["document"]:
                # He can't be reached, so anything settled here went to a person instead.
                await save(db, row, s, "passed_on" if stuck else "dropped")
            if not (s["reasons"] and mine and state.available):
                return
            lease = uuid4()
            taken = await db.execute(
                """UPDATE otto_cases SET lease=%s, lease_until=now()+interval '120 seconds'
                WHERE workspace_id=%s AND reference=%s AND (lease_until IS NULL OR lease_until<now())
                AND (retry_at IS NULL OR retry_at<=now())""",
                (lease, *key),
            )
            if not taken.rowcount:
                return
    work = asyncio.create_task(think(state, row, lease))
    state.thinking.add(work)
    work.add_done_callback(state.thinking.discard)


async def reach(state: Any) -> list[Data] | None:
    """Otto's cases in Logistics. None means leave every case alone on this pass.

    An empty list during an outage lets each case carry on from what was last read.
    """
    now = datetime.now(UTC)
    try:
        cases = await state.service.assigned()
    except Unreachable:
        state.lost = state.lost or now
        if now - state.lost < GRACE:
            return None
        if not state.outage:
            logger.warning("Logistics is out of reach. Carrying on from the last readings")
            state.outage = state.lost
        return None if state.paused else []
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        state.paused, cases = True, None
    else:
        state.paused = False
        for c in cases:
            state.clock = c["clock_at"]
    if state.outage:
        logger.warning("Logistics can be reached again")
    state.lost = state.outage = None
    return cases


async def loop(state: Any) -> None:
    """Watch every case. One broken case never stops the next one's deadline being kept."""
    state.thinking = set()
    state.waiting = {}
    state.settling = {}
    try:
        while True:
            try:
                try:
                    ready = await state.worker.get(
                        "/health/ready", timeout=1, headers=state.event_headers
                    )
                    state.available = ready.is_success
                except httpx.HTTPError:
                    state.available = False
                state.beat = monotonic()
                cases = await reach(state)
                async with state.pool.connection() as db:
                    rows = await (
                        await db.execute("SELECT workspace_id,reference FROM otto_cases")
                    ).fetchall()
                for row in [] if cases is None else rows:
                    try:
                        await sweep(state, row, {c["reference"] for c in cases or []})
                    except FAULTS as exc:
                        # Raw supplier responses and case documents stay out of the log.
                        logger.warning("Case deferred (%s)", type(exc).__name__)
                try:
                    await review.tick(state, {row["workspace_id"] for row in rows})
                except Exception:
                    logger.exception("Review deferred")
            except Exception:
                logger.exception("Sweep unavailable")
            await asyncio.sleep(0.6)
    finally:
        for work in state.thinking:
            work.cancel()
        await asyncio.gather(*state.thinking, return_exceptions=True)

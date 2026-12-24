"""Local investigation profile. Persist triggers and effects together, infer outside locks."""

import asyncio
import hashlib
import json
import logging
import os
from copy import deepcopy
from datetime import timedelta
from time import monotonic
from typing import Any
from uuid import uuid4

import httpx
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from otterpost.adapters.platform import Event
from otterpost.api.vendor import Vendor, reference_path
from otterpost.domain.investigations import (
    Data,
    activate,
    communicate,
    current,
    dt,
    initial,
    latest,
    local_time,
    log,
    projection,
    public_terms,
    replay,
    require,
    task,
    wake,
)

logger = logging.getLogger(__name__)
ENABLED = os.getenv("INVESTIGATIONS") == "simulated"
CHASE = timedelta(minutes=int(os.getenv("ESCALATE_MINUTES", "10")))
HOLD = timedelta(minutes=int(os.getenv("HOLDING_MINUTES", "5")))


async def lookup(db: Any, workspace: Any, ref: str, lock=False):
    sql = "SELECT * FROM investigations WHERE workspace_id=%s AND reference=%s"
    if lock:
        sql += " FOR UPDATE"
    return await (await db.execute(sql, (workspace, ref))).fetchone()


async def save(db: Any, row: Data, s: Data):
    await db.execute(
        """UPDATE investigations SET document=%s, revision=revision+1,
        lease=null, lease_until=null,retry_at=null,failures=0
        WHERE workspace_id=%s AND case_id=%s""",
        (Jsonb(s), row["workspace_id"], row["case_id"]),
    )
    row["revision"] += 1
    row["document"] = s


async def proof(db: Any, row: Data, event: Event):
    """An applied signed proof still reaches us after Logistics revokes case reads.

    Retire stale work without a browser. Never treat a notification as permission to
    send. A remaining unconditional contact needs a refreshed authorised view.
    """
    s = row["document"]
    if (
        not s
        or s["delivered_at"]
        or event.case_version < s["version"]
        or event.assignment != s.get("assignment")
    ):
        return
    s.update(
        delivered_at=event.occurred_at.isoformat(),
        scan_status="delivered",
        version=event.case_version,
        now=max(dt(s["now"]), event.occurred_at).isoformat(),
    )
    retire(s)
    if p := current(s, "promises"):
        if p["kind"] in ("update", "watch"):
            s["risk"] = "Delivery confirmed · verify contact permission"
        else:
            monitor(s, p, False)
    close(s)
    await save(db, row, s)


def retire(s: Data):
    for key in ("tasks", "offers"):
        if active := current(s, key):
            active.update(state="superseded", ended=s["now"])
    s["jobs"] = []
    s["reasons"] = []


def close(s: Data):
    if s["delivered_at"] and not s["closed"] and not current(s, "promises"):
        if s["risk"] in ("Delivery confirmed · verify contact permission", "Otto unavailable"):
            s["risk"] = None
        s.update(closed=True, reasons=[])
        log(s, "Closed on courier proof of delivery.", "Service")


def observe(s: Data, p: Data, customer: str, authority: bool, assignment: int | None):
    old_scan = s.get("scan_at")
    s.update(
        now=p["clock_at"],
        eta=p["eta"],
        scan_at=p["scan_at"],
        scan_status=p["scan_status"],
        tracking_uncertain=p["tracking_uncertain"] or not p.get("fresh", True),
        delivered_at=p["delivered_at"],
        can_sms=p["sms_mode"] == "simulated" and not p["sms_opted_out"],
        version=p["control_version"],
    )
    s.setdefault("channel", "web")
    if assignment is not None:
        if "assignment" in s and assignment != s["assignment"]:
            log(s, "Assignment changed. Reassess outstanding work.", "Dispatch")
            wake(s, "assignment")
        s["assignment"] = assignment
    if not s["can_sms"]:
        s["sms"] = False
        if (o := current(s, "offers")) and o["channel"] == "sms":
            o["state"] = "withdrawn"
    if (o := current(s, "offers")) and dt(o["expires"]) <= dt(s["now"]):
        o["state"] = "expired"
        log(s, "Offer expired")
    # Use the signed-in Logistics timeline as the durable inbox. Re-reads cover
    # missing/replayed notifications and keep ambiguously routed SMS out of the case.
    for item in p["timeline"]:
        if item["sequence"] <= s["cursor"] or item["source"] not in (customer, customer + " · SMS"):
            continue
        s["cursor"] = item["sequence"]
        channel = "web" if item["source"] == customer else "sms"
        s["channel"] = channel
        if channel == "sms" and not s["sms"]:
            s["risk"] = "Inbound text without an agreed SMS follow-up · review in Dispatch"
        last = next((m for m in reversed(s["history"]) if m["shared"]), {})
        offer = (last.get("links") or {}).get("offers")
        log(
            s,
            item["body"],
            "Customer",
            inbound=True,
            channel=channel,
            shared=True,
            sequence=s["cursor"],
            offer=offer,
        )["at"] = item["occurred_at"]
        wake(s, "customer")
    if old_scan and old_scan != s["scan_at"] and s["history"]:
        wake(s, "tracking")
    if p["delivered_at"]:
        retire(s)
    if p["dispute_open"]:
        s["risk"] = "Disputed delivery · Dispatch review"
        return
    for job in list(s["jobs"]):
        if "promise" in job and job["promise"] != (current(s, "promises") or {}).get("id"):
            s["jobs"].remove(job)
            continue
        if dt(job["at"]) <= dt(s["now"]) or job["event"] in s["reasons"]:
            s["jobs"].remove(job)
            wake(s, "review")
    t = current(s, "tasks")
    if t and dt(t["due"]) - dt(s["now"]) <= CHASE and not t.get("escalated"):
        t["escalated"] = s["now"]
        log(s, "Unanswered request escalated to Dispatch", "Service", task=t["id"])
    if obligation := current(s, "promises"):
        monitor(s, obligation, authority)
    close(s)


def monitor(s: Data, p: Data, authority: bool):
    left = dt(p["deadline"]) - dt(s["now"])
    kind = p["kind"]
    if s["delivered_at"] and kind in ("late", "check", "monitor"):
        p.update(state="conditional silence" if kind != "check" else "resolved", ended=s["now"])
        log(s, "Delivered · no further check needed", "Service", promise=p["id"])
        return
    blocked = p["channel"] == "sms" and not s["can_sms"]
    if blocked:
        s["risk"] = "SMS stopped · contact blocked"
        p["blocked"] = True
    if (
        kind == "monitor"
        and left <= timedelta()
        and p.get("checked")
        and not s["tracking_uncertain"]
        and s["scan_status"] == "out_for_delivery"
        and dt(s["eta"]) > dt(s["now"])
    ):
        p.update(state="checked", ended=s["now"])
        return
    if not p.get("checked") and dt(p["review"]) <= dt(s["now"]):
        p["checked"] = s["now"]
        log(s, "Checked Logistics · " + s["scan_status"], "Service", promise=p["id"])
        if (
            kind == "check"
            or kind == "monitor"
            and left <= timedelta()
            and not s["tracking_uncertain"]
            and s["scan_status"] == "out_for_delivery"
            and dt(s["eta"]) > dt(s["now"])
        ):
            p.update(state="checked", ended=s["now"])
            return
        if not blocked:
            wake(s, "due")
            s["channel"] = p["channel"]
    if not authority or blocked:
        if left <= timedelta():
            p["missed"] = True
            s["risk"] = "Overdue · " + ("SMS stopped" if blocked else "Dispatch must respond")
        return
    if not s["delivered_at"]:
        if (
            kind == "check"
            or kind == "late"
            or (kind == "monitor" and left > timedelta())
            or left > HOLD
        ):
            return
        if not p.get("checked"):
            p["checked"] = s["now"]
    fallback(s, p)


def fallback(s: Data, p: Data):
    # These are complete model drafts approved with the original agreement.
    # Never substitute a holding message for new evidence awaiting a proper reply.
    if not s["delivered_at"] and (f := latest(s)) and not f.get("shared"):
        wake(s, "finding")
        return
    delivered = bool(s["delivered_at"])
    body = p.get("backup", {}).get("delivered" if delivered else "holding")
    if not body:
        s["risk"] = "No reviewed deadline message · Dispatch must respond"
        if not current(s, "tasks") and not delivered:
            task(s, "review", False)
        return
    if not delivered and not current(s, "tasks"):
        task(s, "review", False)
    communicate(s, p["channel"], body, p["id"], "Service")
    # The holding receipt already accounts for the unanswered attempt, even if the
    # planner was still working when the clock crossed the fallback threshold.
    s["reasons"] = [r for r in s["reasons"] if r not in ("due", "review", "finding", "no_answer")]
    log(s, "Factual deadline update accepted", "Service", promise=p["id"])


def staff_command(s: Data, b: Data, actor: str, name: str):
    op = b["operation"]
    t = current(s, "tasks")
    if op == "manual":
        require(not s["closed"], "Investigation closed")
        p = current(s, "promises")
        communicate(s, b["channel"], b["body"], p["id"] if p and b.get("cover") else None, name)
        s["reasons"] = []
        s["risk"] = None
        return
    if op == "request":
        require(
            not s["delivered_at"]
            and b["question"]
            in ("eta", "route", "arrangement", "review", "verification", "transfer"),
            "Invalid question",
        )
        task(s, b["question"], bool(t))
        log(s, "Request updated", name)
        return
    if op != "correct":
        require(
            t and t["id"] == b["id"] and t["revision"] == b["task_revision"],
            "Request changed. Review the latest details.",
        )
        assert t
        if op == "claim":
            require(not t["claimant"], "Already claimed")
            t.update(claimant=name, actor=actor)
        elif op == "release":
            require(t.get("actor") == actor, "Another operator holds this request")
            t.update(claimant=None, actor=None)
        elif op == "reassign":
            reason = b["private"].strip()
            require(
                t.get("actor") and t["actor"] != actor and 0 < len(reason) <= 300,
                "Give a reason to take over this task",
            )
            log(s, f"Request reassigned from {t['claimant']} · {reason}", name, task=t["id"])
            t.update(claimant=name, actor=actor)
        elif op == "no_answer":
            require(t.get("actor") == actor, "Claim the task first")
            t["attempted"] = s["now"]
            log(s, "No answer yet. Customer deadline unchanged.", name, task=t["id"])
            wake(s, "no_answer")
        elif op == "escalate":
            t["escalated"] = s["now"]
        elif op == "complete":
            require(t.get("actor") == actor, "Claim the task first")
            t.update(state="completed", ended=s["now"])
        else:
            raise ValueError("Unknown staff action")
        t["revision"] += 1
        log(s, op.capitalize() + " · " + t["title"], name, task=t["id"])
        if op != "complete":
            return
    old = current(s, "findings")
    if op == "correct":
        require(old and old["id"] == b["id"] and not s["delivered_at"], "Finding changed")
    require(b.get("verified") is True, "Verify with the source before publishing")
    summary = b["summary"].strip()
    depot = b["depot"].strip()
    private = b.get("private", "").strip()
    require(
        0 < len(depot) <= 60 and 0 < len(summary) <= 280 and len(private) <= 1600,
        "Check finding length",
    )
    if old:
        old["state"] = "superseded"
    f: Data = {
        "state": "active",
        "id": len(s["findings"]) + 1,
        "author": name,
        "actor_id": actor,
        "at": s["now"],
        "depot": depot,
        "summary": summary,
        "private": private,
        "task": b["id"] if op == "complete" else None,
        "supersedes": old["id"] if old else None,
        "expires": (dt(s["now"]) + timedelta(days=1)).isoformat(),
    }
    for field in ("review", "start", "end"):
        if b.get(field):
            value = local_time(b[field])
            require(
                dt(s["now"]) < dt(value) <= dt(s["now"]) + timedelta(days=7),
                "Use a future time within seven days",
            )
            f[field] = value
    if "start" in f or "end" in f:
        require(
            "start" in f and "end" in f and dt(f["start"]) < dt(f["end"]),
            "Check the estimate window",
        )
    s["findings"].append(f)
    # An offer to wait for this reply is obsolete once the reply arrives.
    if (o := current(s, "offers")) and o["kind"] == "watch":
        o.update(state="superseded", ended=s["now"])
    log(
        s,
        f"Verified · {depot} · {summary}" + (f" · Private: {private}" if private else ""),
        name,
        finding=f["id"],
    )
    wake(s, "finding")


def customer_command(s: Data, b: Data):
    op = b["operation"]
    if op == "edit":
        p = current(s, "promises")
        require(p and p["id"] == b["id"] and not p.get("checked"), "Follow-up changed")
        assert p
        review = local_time(b["review"])
        delta = dt(review) - dt(p["review"])
        p.update(state="replaced", ended=s["now"])
        activate(
            s,
            dict(p, review=review, deadline=(dt(p["deadline"]) + delta).isoformat()),
            "Customer edit",
        )
        return
    if op == "cancel":
        p = current(s, "promises")
        require(p and p["id"] == b["id"], "Follow-up changed")
        assert p
        p.update(state="cancelled", ended=s["now"])
        log(s, "Follow-up cancelled", "Customer")
        s["reasons"] = [r for r in s["reasons"] if r != "due"]
        return
    o = current(s, "offers")
    require(o and o["id"] == b["id"] and op in ("accept", "decline"), "Offer no longer available")
    assert o
    o.update(state="accepted" if op == "accept" else "declined", ended=s["now"])
    log(s, op.capitalize() + " offer", "Customer", offer=o["id"])
    if op == "accept":
        activate(s, o, f"inline offer {o['id']}")
        o["promise"] = s["promises"][-1]["id"]


async def command(state: Any, client: Vendor, user: Data, ref: str, b: Data):
    if not ENABLED:
        raise HTTPException(404)
    raw = await client.request(reference_path(ref))
    p = raw["parcel"]
    staff = user["role"] == "operator"
    name = (await client.request("/api/v1/identity"))["actor"]["name"]
    actor = str(user["account_id"])
    fingerprint = hashlib.sha256(json.dumps([ref, actor, b], sort_keys=True).encode()).hexdigest()
    async with state.pool.connection() as db:
        row = await lookup(db, user["workspace_id"], ref, True)
        if not row or (not staff and row["customer_id"] != user["account_id"]):
            raise HTTPException(404)
        old = await (
            await db.execute(
                "SELECT * FROM investigation_receipts WHERE request_id=%s", (b["request_id"],)
            )
        ).fetchone()
        if old:
            if (
                old["fingerprint"] != fingerprint
                or row["case_id"] != old["case_id"]
                or row["workspace_id"] != old["workspace_id"]
            ):
                raise HTTPException(409)
            return old["result"]
        s = row["document"] or initial()
        try:
            require(
                b["revision"] == row["revision"] and p["control_version"] == b["expected_version"],
                "Case changed. Refresh before continuing.",
            )
            require(
                not p["dispute_open"] and p["sms_mode"] == "simulated",
                "Use the existing dispute or carrier controls",
            )
            previous = s["cursor"]
            observe(s, p, row["customer_name"], False, raw.get("assignment"))
            require(
                previous == s["cursor"] or b["operation"] == "cancel",
                "New message received. Review the case first.",
            )
            if b["operation"] == "complete":
                require(
                    "customer" not in s["reasons"]
                    or p["owner"] != state.principal
                    or not state.available,
                    "Customer update pending. Review the latest request.",
                )
            if staff:
                require(str(row["case_id"]) == raw["case_id"], "Case changed")
                staff_command(s, b, actor, name)
            else:
                require(not p["delivered_at"], "Case closed")
                customer_command(s, b)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise HTTPException(
                409, str(exc) if isinstance(exc, ValueError) else "Check the request fields."
            ) from None
        await save(db, row, s)
        receipt = {
            "request_id": b["request_id"],
            "receipt_id": str(uuid4()),
            "revision": row["revision"],
            "status": "accepted",
        }
        await db.execute(
            "INSERT INTO investigation_receipts(workspace_id,case_id,actor_id,request_id,fingerprint,result) VALUES(%s,%s,%s,%s,%s,%s)",
            (
                row["workspace_id"],
                row["case_id"],
                actor,
                b["request_id"],
                fingerprint,
                Jsonb(receipt),
            ),
        )
        return receipt


async def attach(state: Any, p: Data, workspace: Any, staff: bool):
    if not ENABLED:
        return
    async with state.pool.connection() as db:
        row = await lookup(db, workspace, p["reference"], True)
        if not row:
            return
        s = deepcopy(row["document"]) or initial()
        revoked = p["delivered_at"] or p["owner"] == "operator" or p["paused"]
        # Logistics revokes the service grant at delivery and takeover.
        # Only a fresh authorised portal read can then reconcile the proof.
        if revoked and (
            "now" not in s
            or dt(p["clock_at"]) >= dt(s["now"])
            and p["control_version"] >= s["version"]
        ):
            observe(
                s,
                p,
                row["customer_name"],
                p["owner"] == "otto" and staff and not p["paused"],
                None,
            )
            if (
                p["owner"] == "operator"
                and (t := current(s, "tasks"))
                and t["question"] == "transfer"
            ):
                t.update(state="completed", ended=s["now"])
                log(s, "Dispatch took ownership", "Service", task=t["id"])
            if s != row["document"]:
                await save(db, row, s)
    if "now" not in s:
        observe(s, p, row["customer_name"], False, None)
    view = {
        "revision": row["revision"],
        "offer": public_terms(current(s, "offers")),
        "promise": public_terms(current(s, "promises")),
        "finding": latest(s),
        "closed": s["closed"],
        "transport": "simulated",
        "checked_at": s["now"],
    }
    if view["finding"]:
        view["finding"] = {
            k: v
            for k, v in view["finding"].items()
            if k in ("summary", "at", "depot", "start", "end")
        }
    if staff:
        if t := current(s, "tasks"):
            t["escalate_at"] = (dt(t["due"]) - CHASE).isoformat()
        view.update(
            task=current(s, "tasks"),
            constraints=[
                dict(a, sequence=s["history"][a["message"] - 1].get("sequence"))
                for a in s["constraints"]
                if a["state"] == "active"
            ],
            reports=s["findings"],
            outcomes=[public_terms(promise) for promise in s["promises"]],
            risk=s["risk"],
            channel=s["channel"],
            jobs=s["jobs"],
        )
    p.update(
        investigation=view,
        can_request_delay=False,
        pending_messages=int(
            "customer" in s["reasons"]
            or any(
                m["source"] in (row["customer_name"], row["customer_name"] + " · SMS")
                and m["sequence"] > s["cursor"]
                for m in p["timeline"]
            )
        ),
    )
    # Merge equal clock instants in causal order. Never duplicate Logistics inbox entries.
    order = {}
    prior = 0
    for m in s["history"]:
        if m.get("inbound"):
            prior = m["sequence"]
            continue
        if not m["shared"] and not staff:
            continue
        seq = -m["id"]
        order[seq] = (prior, m["id"])
        p["timeline"].append(
            {
                "sequence": seq,
                "source": "Simulated SMS" if m.get("channel") == "sms" else m["source"],
                "body": m["body"],
                "occurred_at": m["at"],
                "audience": "shared" if m["shared"] else "dispatch",
                **(
                    {
                        "author": m["source"],
                        "covers": m.get("covers"),
                        "finding_id": m.get("finding"),
                    }
                    if staff and m.get("accepted_at")
                    else {}
                ),
            }
        )
    p["timeline"].sort(
        key=lambda r: (dt(r["occurred_at"]), order.get(r["sequence"], (r["sequence"], 0)))
    )


async def refresh(state: Any, row: Data):
    f = await state.service.facts(row["reference"])
    if (f.case_id, f.workspace, f.customer_id) != (
        row["case_id"],
        row["workspace_id"],
        row["customer_id"],
    ):
        raise ValueError("Investigation scope mismatch")
    if (
        f.parcel["sms_mode"] != "simulated"
        or "reply" not in f.permissions
        or f.parcel["status"] in ("scheduled", "queued")
    ):
        raise ValueError("Investigation profile unavailable")
    return f


async def decide(state: Any, row: Data, lease: Any):
    try:
        response = await state.worker.post(
            "/investigate",
            headers=state.event_headers,
            json={"schema": 1, "case": projection(row["document"])},
            timeout=95,
        )
        response.raise_for_status()
        calls = response.json()["calls"]
        async with state.investigation_gate:
            f = await refresh(state, row)
            async with state.pool.connection() as db:
                saved = await lookup(db, row["workspace_id"], row["reference"], True)
                if saved["lease"] != lease or row["revision"] != saved["revision"]:
                    return
                s = deepcopy(saved["document"])
                observe(s, f.parcel, row["customer_name"], True, f.assignment)
                if s == saved["document"]:
                    replay(s, calls)
                await save(db, saved, s)
    except (HTTPException, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        logger.warning("Investigation deferred (%s)", type(exc).__name__)
        async with state.pool.connection() as db:
            saved = await lookup(db, row["workspace_id"], row["reference"], True)
            if saved["lease"] != lease:
                return
            s = saved["document"]
            s["risk"] = "Otto unavailable"
            await db.execute(
                """UPDATE investigations SET lease=null,lease_until=null,document=%s,revision=revision+1,
                failures=failures+1,retry_at=now()+interval '4 seconds' WHERE lease=%s""",
                (Jsonb(s), lease),
            )


async def sweep(state: Any, row: Data):
    async with state.investigation_gate:
        try:
            f = await refresh(state, row)
        except HTTPException as exc:
            if exc.status_code not in (401, 403, 404):
                raise
            return
        # Give a newly due vendor poll a short opportunity to settle. Never label a stale
        # scan as a fresh reading or wait indefinitely for a failed courier poll.
        if not f.parcel["fresh"] and not f.parcel["sms_opted_out"]:
            since = state.poll_grace.setdefault(f.case_id, monotonic())
            if monotonic() - since < 3:
                return
        else:
            state.poll_grace.pop(f.case_id, None)
        async with state.pool.connection() as db:
            row = await lookup(db, row["workspace_id"], row["reference"], True)
            s = deepcopy(row["document"]) or initial()
            observe(s, f.parcel, row["customer_name"], True, f.assignment)
            if (
                (p := current(s, "promises"))
                and p.get("checked")
                and p["kind"] in ("late", "monitor")
                and not p.get("blocked")
                and (not state.available or row["failures"])
                and (p["kind"] == "late" or dt(p["deadline"]) <= dt(s["now"]))
            ):
                fallback(s, p)
            if row["document"] != s:
                await save(db, row, s)
            if (
                not s["reasons"]
                or not state.available
                or s["channel"] == "sms"
                and (not s["can_sms"] or not s["sms"])
            ):
                return
            lease = uuid4()
            changed = await db.execute(
                """UPDATE investigations SET lease=%s,lease_until=now()+interval '110 seconds'
                WHERE workspace_id=%s AND case_id=%s AND (lease_until IS NULL OR lease_until<now())
                AND (retry_at IS NULL OR retry_at<=now()) AND failures<3""",
                (lease, row["workspace_id"], row["case_id"]),
            )
            if not changed.rowcount:
                return
    work = asyncio.create_task(decide(state, row, lease))
    state.plans.add(work)
    work.add_done_callback(state.plans.discard)


async def loop(state: Any):
    state.plans = set()
    state.poll_grace = {}
    try:
        while True:
            try:
                async with state.pool.connection() as db:
                    rows = await (
                        await db.execute(
                            "SELECT * FROM investigations WHERE document->>'closed' IS DISTINCT FROM 'true'"
                        )
                    ).fetchall()
                for row in rows:
                    try:
                        await sweep(state, row)
                    except (
                        HTTPException,
                        httpx.HTTPError,
                        ValueError,
                        KeyError,
                        TypeError,
                        AttributeError,
                    ) as exc:
                        # A broken case must not prevent the next case's deadline check.
                        # Avoid logging raw supplier responses or case documents.
                        logger.warning("Investigation case deferred (%s)", type(exc).__name__)
            except Exception:
                logger.exception("Investigation sweep unavailable")
            await asyncio.sleep(0.75)
    finally:
        for work in state.plans:
            work.cancel()
        await asyncio.gather(*state.plans, return_exceptions=True)

"""Browser-only projections, private Dispatch activity and ratings."""

from datetime import datetime, timedelta
from time import monotonic
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from otterpost.adapters.platform import Event
from otterpost.api import investigations
from otterpost.api.delegation import enqueue
from otterpost.api.vendor import Vendor, reference_path


def replay_fixture(rating: str | None, receipt: dict[str, Any] | None) -> dict[str, Any] | None:
    """Export a reviewed scenario selector. No original text, IDs or executable input."""
    if rating != "needs_review" or not receipt or not receipt["decision"]:
        return None
    action = receipt.get("proposal")
    if action not in {"schedule", "reply", "assist", "book", "premium", "send", "review"}:
        return None
    return {"schema": 1, "decision": action}


async def snapshot(
    state: Any, client: Vendor, ref: str, staff: bool, *, queue_paused: bool | None = None
) -> dict[str, Any]:
    raw = await client.request(reference_path(ref))
    p = raw["parcel"]
    p["owner"] = "otto" if p["owner"] == state.principal else "operator"
    paused = False
    if staff:
        paused = (
            queue_paused
            if queue_paused is not None
            else (await client.request("/api/v1/services/" + state.principal))["suspended"]
        )
        p.update(
            notes=await client.notes(ref) if queue_paused is None else [],
            case_id=raw["case_id"],
            customer_id=raw["customer_id"],
            delivery_id=raw["delivery_id"],
            worker_available=state.available and monotonic() - state.relay_beat < 10,
        )
    p.update(
        automation_enabled=state.enabled and not paused,
        paused=paused,
        stalled=False,
        pending_messages=0,
    )
    for item in reversed(p["timeline"]):
        if p["owner"] != "otto" or p["delivered_at"]:
            break
        if item["source"] == "Otto":
            break
        if (
            item["source"] in (p["customer_name"], p["customer_name"] + " · SMS")
            and item["body"] != "Text me only if my parcel is still late."
        ):
            p["pending_messages"] += 1
    if not staff:
        for item in p["timeline"]:
            item.pop("receipt_id", None)
        return p
    async with state.pool.connection() as db:
        ids = (raw["workspace"], raw["case_id"])
        rows = await (
            await db.execute(
                """SELECT a.*,c.command->>'action' AS proposal
                   FROM activity a LEFT JOIN commands c
                   ON c.workspace_id=a.workspace_id AND c.case_id=a.case_id
                   AND c.receipt->>'receipt_id'=a.receipt_id::text
                   WHERE a.workspace_id=%s AND a.case_id=%s ORDER BY a.position""",
                ids,
            )
        ).fetchall()
        ratings = await (
            await db.execute("""SELECT * FROM ratings WHERE workspace_id=%s AND case_id=%s""", ids)
        ).fetchall()
        p["retrying"] = raw["case_id"] in state.retrying or bool(
            await (
                await db.execute(
                    "SELECT 1 FROM relay WHERE case_id=%s AND delivered_at IS NULL AND attempts BETWEEN 1 AND 2 LIMIT 1",
                    (raw["case_id"],),
                )
            ).fetchone()
        )
        p["stalled"] = bool(
            await (
                await db.execute(
                    "SELECT 1 FROM relay WHERE case_id=%s AND delivered_at IS NULL AND attempts>=3 LIMIT 1",
                    (raw["case_id"],),
                )
            ).fetchone()
        )
    by_id = {str(row["receipt_id"]): row for row in rows if row["receipt_id"]}
    history = {r["sequence"]: r for r in rows if r["sequence"]}
    scores = {r["decision_sequence"]: r["rating"] for r in ratings}
    for entry in p["timeline"]:
        link = history.get(entry["sequence"]) or by_id.get(entry["receipt_id"])
        decision = bool(link and link["decision"] and entry["source"] == "Otto")
        rating = scores.get(entry["sequence"])
        entry.update(
            trace_id=link["trace_id"] if link else None,
            can_rate=decision and not rating,
            rating=rating,
            replay=replay_fixture(rating, link),
        )
        if entry["body"].startswith("Assigned to " + state.principal + "."):
            entry["body"] = entry["body"].partition(". ")[2]
    for row in rows:
        if row["body"] is None:
            continue
        seq = row["sequence"] or 1_000_000_000 + row["position"]
        rating = scores.get(seq)
        p["timeline"].append(
            {
                "sequence": seq,
                "occurred_at": row["occurred_at"].isoformat(),
                "source": row["source"],
                "body": row["body"],
                "trace_id": row["trace_id"],
                "audience": "dispatch",
                "can_rate": row["decision"] and not rating,
                "rating": rating,
                "replay": replay_fixture(rating, row),
            }
        )
        p["failed"] |= row["failed"] and not row["resolved_at"] and p["owner"] == "otto"
    p["timeline"].sort(key=lambda item: datetime.fromisoformat(item["occurred_at"]))
    await investigations.attach(state, p, raw["workspace"], True)
    return p


def queue_item(p: dict[str, Any]) -> dict[str, Any]:
    due = p["due_at"] if p["status"] in ("scheduled", "queued") else p["eta"]

    def item(state: str, action: str, deadline: str | None = None):
        filters = []
        if investigation := p.get("investigation"):
            if request := investigation["task"]:
                filters.append("claimed" if request.get("claimant") else "unclaimed")
                if request.get("attempted"):
                    filters.append("waiting")
            if (investigation["promise"] or {}).get("blocked"):
                filters.append("contact")
        return {
            **({"filters": filters} if investigation else {}),
            "reference": p["reference"],
            "customer_name": p["customer_name"],
            "owner": p["owner"],
            "state": state,
            "next_action": action,
            "deadline": deadline,
        }

    if (case := p.get("investigation")) and not p["dispute_open"] and not p["task_id"]:
        promise = case["promise"]
        if case["risk"]:
            return item("failed", case["risk"], promise and promise["deadline"])
        if t := case["task"]:
            return item("overdue" if t.get("escalated") else "review", t["title"], t["due"])
        if promise:
            return item(
                "due_soon",
                "Check tracking" if not promise.get("checked") else "Update customer",
                promise["deadline"] if promise.get("checked") else promise["review"],
            )
        if (
            not p["delivered_at"]
            and p["owner"] == "otto"
            and not p["paused"]
            and p["worker_available"]
            and not p["tracking_uncertain"]
        ):
            return item(
                "open", "Awaiting delivery" if case["outcomes"] else "Customer conversation"
            )
    if p["booking_status"] == "uncertain":
        return item("failed", "Check the existing courier booking")
    if p["sms_status"] in ("uncertain", "failed"):
        return item("failed", "Check SMS status before contacting the customer")
    if p["sms_status"] == "pending" and p["sms_mode"] == "live":
        return item("review", "Review queued SMS", due)
    if p["dispute_open"]:
        return item("review", "Review disputed delivery")
    if p["review_reason"] == "conflict":
        return item("review", "Check conflicting scans")
    if p["delivered_at"]:
        return item(
            "resolved", "Delivery review closed" if p.get("dispute_resolved_at") else "Delivered"
        )
    if p.get("task_escalated_at"):
        return item("overdue", "Escalated depot call", p["task_expiry"])
    if p["task_id"]:
        return item(
            "overdue" if p["task_expiry"] <= p["clock_at"] else "review",
            "Review premium slot" if p["task_kind"] == "premium" else "Check entrance with depot",
            p["task_expiry"],
        )
    if p["fired_at"] and p["status"] in ("scheduled", "queued"):
        action = "Delay text due"
        if p["paused"] or (p["owner"] == "otto" and not p["worker_available"]):
            action += ". Dispatch should check manually"
        return item("overdue", action, p["due_at"])
    if p["paused"]:
        return item("paused", "Automation paused. Take ownership or resume", due)
    if p["owner"] == "otto" and not p["worker_available"]:
        return item("failed", "Otto offline. Take ownership", due)
    if p["failed"] or p["stalled"]:
        return item("failed", "Review failed work")
    if p["retrying"]:
        return item("open", "Retrying automated work", due)
    if p["booking_status"] in ("pending", "submitting"):
        return item("open", "Awaiting courier confirmation")
    if p["review_reason"] == "access":
        return item(
            "review",
            "Review redelivery options" if p["evidence_id"] else "Check entrance with depot",
        )
    if p["owner"] == "operator" and p["status"] != "scheduled":
        return item("paused", "Dispatch owns this case")
    if p["status"] == "sent":
        return item("open", "Awaiting delivery")
    if p["status"] != "scheduled":
        if p["pending_messages"]:
            return item("open", "Reply queued")
        if p["sms_consent"]:
            return item("open", "Choosing check time")
    left = datetime.fromisoformat(due) - datetime.fromisoformat(p["clock_at"])
    return item(
        "overdue"
        if left <= timedelta()
        else "due_soon"
        if left <= timedelta(minutes=30)
        else "open",
        "Check for delivery" if p["status"] == "scheduled" else "Expected delivery",
        due,
    )


async def rate(state: Any, client: Vendor, ref: str, user: dict[str, Any], data: dict[str, Any]):
    seq = data.get("decision_sequence")
    rating = data.get("rating")
    comment = data.get("body")
    if (
        type(seq) is not int
        or seq <= 0
        or rating not in ("helpful", "needs_review")
        or (comment is not None and (not isinstance(comment, str) or len(comment) > 2000))
    ):
        raise HTTPException(422)
    p = await snapshot(state, client, ref, True)
    entry = next((i for i in p["timeline"] if i["sequence"] == seq), None)
    request = data["request_id"]
    receipt = uuid4()
    result = {
        "request_id": request,
        "receipt_id": str(receipt),
        "version": p["control_version"],
        "status": "accepted",
    }
    name = (await client.request("/api/v1/identity"))["actor"]["name"]
    async with state.pool.connection() as db:
        old = await (
            await db.execute("SELECT * FROM ratings WHERE request_id=%s", (request,))
        ).fetchone()
        if old:
            if (
                old["decision_sequence"],
                old["rating"],
                old["comment"],
                old["actor_id"],
                str(old["case_id"]),
            ) != (seq, rating, comment, user["account_id"], p["case_id"]):
                raise HTTPException(409)
            return old["result"]
        if (
            not entry
            or not entry["can_rate"]
            or data.get("expected_version") != p["control_version"]
        ):
            raise HTTPException(409, "Decision unavailable.")
        ids = user["workspace_id"], p["case_id"]
        saved = await db.execute(
            """INSERT INTO ratings VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (*ids, seq, user["account_id"], request, receipt, rating, comment, Jsonb(result)),
        )
        if not saved.rowcount:
            raise HTTPException(409)
        await db.execute(
            """INSERT INTO activity(workspace_id,case_id,receipt_id,source,body,occurred_at)
        VALUES(%s,%s,%s,%s,%s,%s)""",
            (
                *ids,
                receipt,
                name,
                f"Otto decision #{seq} · {rating} · {comment or ''}",
                p["clock_at"],
            ),
        )
        if entry["trace_id"]:
            await enqueue(
                db,
                Event(
                    source="platform",
                    schema_version=1,
                    event_id=uuid4(),
                    reference=ref,
                    workspace_id=user["workspace_id"],
                    case_id=p["case_id"],
                    case_version=p["control_version"],
                    assignment=0,
                    event_type="operator.feedback",
                    sequence=seq,
                    occurred_at=datetime.fromisoformat(p["clock_at"]),
                    actor_kind="operator",
                    actor_id=user["account_id"],
                    causation_id=receipt,
                    correlation_id=p["case_id"],
                    payload={"trace_id": str(entry["trace_id"]), "rating": rating},
                ),
            )
    return result

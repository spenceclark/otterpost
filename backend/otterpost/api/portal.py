"""What each portal sees: the Logistics snapshot with Otto's side of the case added."""

from datetime import datetime, timedelta
from time import monotonic
from typing import Any

from otterpost.api import cases
from otterpost.api.vendor import Unreachable, Vendor, reference_path

type Data = dict[str, Any]


def healthy(state: Any) -> bool:
    return bool(state.available) and monotonic() - state.beat < 10


async def snapshot(
    state: Any, client: Vendor, ref: str, user: Data, *, queue_paused: bool | None = None
) -> Data:
    staff = user["role"] == "operator"
    if state.outage:
        # Customers can still read and write. Dispatch works in Logistics, so it waits.
        if staff:
            raise Unreachable
        return await cases.remembered(state, user, ref)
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
            worker_available=healthy(state),
        )
    p.update(automation_enabled=state.enabled and not paused, paused=paused, pending_messages=0)
    for item in p["timeline"]:
        item.pop("receipt_id", None)
        # The service's identifier means nothing to an operator.
        if item["body"].startswith("Assigned to " + state.principal + "."):
            item["body"] = item["body"].partition(". ")[2]
    await cases.attach(state, p, user, staff, raw["customer_id"] if staff else user["account_id"])
    return p


def queue_item(p: Data) -> Data:
    case = p.get("support")
    due = p["due_at"] if p["status"] in ("scheduled", "queued") else p["eta"]

    def item(state: str, action: str, deadline: str | None = None) -> Data:
        filters = []
        if case:
            if request := case["request"]:
                filters.append("claimed" if request["claimant"] else "unclaimed")
                if request.get("attempted"):
                    filters.append("waiting")
            if any(f.get("blocked") for f in case["follow_ups"]):
                filters.append("contact")
        return {
            "filters": filters,
            "reference": p["reference"],
            "customer_name": p["customer_name"],
            "owner": p["owner"],
            "state": state,
            "next_action": action,
            "deadline": deadline,
        }

    if p["booking_status"] == "uncertain":
        return item("failed", "Check the existing courier booking")
    if p["sms_status"] in ("uncertain", "failed"):
        return item("failed", "Check SMS status before contacting the customer")
    if p["sms_status"] == "pending" and p["sms_mode"] == "live":
        return item("review", "Review queued SMS", due)
    if case:
        if request := case["request"]:
            if request["check_wait"]:
                return item("review", "Does it have to wait?", request["answer_from"])
            state = "overdue" if request.get("escalated") else "review"
            return item(state, request["title"], request["due"])
        if case["risk"]:
            return item("failed", case["risk"])
    if p["dispute_open"]:
        return item("review", "Review disputed delivery")
    if p["review_reason"] == "conflict":
        return item("review", "Check conflicting scans")
    if p.get("task_escalated_at"):
        return item("overdue", "Escalated depot call", p["task_expiry"])
    if p["task_id"]:
        return item(
            "overdue" if p["task_expiry"] <= p["clock_at"] else "review",
            "Review premium slot" if p["task_kind"] == "premium" else "Check entrance with depot",
            p["task_expiry"],
        )
    if p["fired_at"] and p["status"] in ("scheduled", "queued"):
        return item("overdue", "Delay text due", p["due_at"])
    if case and case["follow_ups"]:
        first = min(case["follow_ups"], key=lambda f: datetime.fromisoformat(f["contact_by"]))
        return item("due_soon", "Follow-up · " + first["about"], first["contact_by"])
    if p["delivered_at"]:
        return item(
            "resolved", "Delivery review closed" if p.get("dispute_resolved_at") else "Delivered"
        )
    if p["paused"]:
        return item("paused", "Otto is paused. Take ownership or resume", due)
    if p["owner"] == "otto" and not p["worker_available"]:
        return item("failed", "Otto offline. Take ownership", due)
    if p["booking_status"] in ("pending", "submitting"):
        return item("open", "Awaiting courier confirmation")
    if p["owner"] == "operator" and p["status"] != "scheduled":
        return item("paused", "Dispatch owns this case")
    if p["pending_messages"]:
        return item("open", "Otto is replying")
    if p["scan_status"] == "attempt_failed":
        return item("open", "Delivery attempt failed")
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

"""Admit actionable events using a fresh HTTP projection before spending tokens."""

from otterpost.adapters.platform import Assigned
from otterpost.domain.contracts import Reason
from otterpost.domain.operations import Options
from otterpost.domain.promise import Status
from otterpost.runtime.batches import Work


def options_for(work: Work, current: Assigned) -> Options | None:
    if len(work.events) != 1:
        return None
    event = work.events[0]
    kind, payload = event["event_type"], event["payload"]
    p = current.parcel
    verified = bool(p.evidence_id and current.finding and current.finding.strip())
    conflict = p.tracking_uncertain or p.review_reason == "conflict"
    handback = None
    if kind == "followup.due":
        obligation = event.get("commitment_id") or payload.get("commitment_id")
        if current.commitment_id and str(current.commitment_id) != str(obligation):
            return None
        if event.get("source") == "scheduler" and not p.fresh:
            return None
        if (event.get("generation") or payload.get("generation")) != p.generation:
            return None
    elif kind in ("courier.scan", "tracking.changed"):
        # The depot and partner can arrive out of order. Only the current
        # failure or an unresolved disagreement needs a judgement call.
        if conflict:
            if payload.get("outcome") != "conflict":
                return None
        elif (
            payload.get("outcome") != "applied"
            or payload.get("status") != p.scan_status
            or p.scan_status != "attempt_failed"
            or verified
            or p.task_id
            or p.booking_status in ("pending", "confirmed", "uncertain")
        ):
            return None
    elif kind == "operator.completed":
        if not verified or payload.get("evidence_id") != str(p.evidence_id):
            return None
        if payload.get("slot") not in (None, "standard-am"):
            return None
    elif kind == "ownership.returned":
        note = payload.get("note")
        if not isinstance(note, str) or not note.strip():
            return None
        handback = note.strip()[:2000]
    else:
        return None

    # Freshness gates actual SMS delivery in .NET. A partner outage can still
    # leave an authorised proposal in the outbox until the next successful poll.
    notify = (
        kind in ("followup.due", "ownership.returned")
        and "send" in current.actions
        and p.sms_consent
        and p.status == Status.SCHEDULED
        and p.fired_at is not None
        and p.due_at is not None
        and p.due_at <= p.clock_at
        and not conflict
        and p.scan_status == "out_for_delivery"
    )
    if kind == "followup.due" and not notify:
        return None

    assist = False
    slots: tuple[str, ...] = ()
    reasons: list[Reason] = []
    if not notify:
        if conflict:
            reasons.append("disputed_proof")
        elif p.task_id:
            reasons.append("await_dispatch")
        elif p.booking_status in ("pending", "confirmed", "uncertain"):
            reasons.append("check_booking")
        elif p.scan_status == "attempt_failed":
            if verified and "book" in current.actions and "standard-am" in current.delivery_options:
                slots = ("standard-am",)
            elif not verified and "assist" in current.actions:
                assist = True
            elif verified:
                reasons.append("no_slot")
        elif handback:
            reasons.append("monitor" if p.fresh else "await_tracking")
        # A return note can highlight a concern but never grant authority.
        # A promised delay check must still go ahead when valid and due.
        if handback and (assist or slots):
            reasons.append("clarify_handback")
    if "review" not in current.actions:
        reasons.clear()
    if not (notify or assist or slots or reasons):
        return None
    return Options(p.fresh, verified, notify, assist, slots, tuple(reasons), handback)

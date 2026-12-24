"""Case-scoped investigation rules shared by the tool sandbox and the committing portal.

Everything here operates on a single versioned document. No model, clock, transport or
database access. A rejected plan is discarded, including all its staged side effects.
"""

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

type Data = dict[str, Any]
LONDON = ZoneInfo("Europe/London")
DISPATCH_INTERVAL = timedelta(minutes=30)
dt = datetime.fromisoformat
QUESTIONS = {
    "eta": "Ask the depot for an updated delivery estimate",
    "route": "Confirm route allocation and whether the customer’s availability can be met",
    "arrangement": "Ask the depot whether the requested arrangement is possible",
    "verification": "Resolve conflicting or missing tracking evidence",
    "transfer": "A dispatcher needs to take over this conversation",
    "review": "Review the customer’s request and respond",
}


def require(ok: Any, reason: str):
    if not ok:
        raise ValueError(reason)


def stamp(when: str) -> str:
    return dt(when).astimezone(LONDON).strftime("%a %d %b at %H:%M")


def instant(value: str) -> str:
    t = dt(value)
    require(t.tzinfo and not t.second and not t.microsecond, "Specify a minute with UTC offset")
    return t.astimezone(UTC).isoformat()


def local_time(value: str) -> str:
    # A form's datetime-local has no offset. Reject skipped and repeated local times.
    t = dt(value)
    require(t.tzinfo is None, "Use London time")
    candidates = {t.replace(tzinfo=LONDON, fold=i).astimezone(UTC) for i in [0, 1]}
    valid = [v for v in candidates if v.astimezone(LONDON).replace(tzinfo=None) == t]
    require(len(valid) == 1, "Choose an unambiguous London time")
    return instant(valid[0].isoformat())


def initial() -> Data:
    return {
        "history": [],
        "promises": [],
        "offers": [],
        "constraints": [],
        "tasks": [],
        "findings": [],
        "jobs": [],
        "reasons": [],
        "cursor": 0,
        "sms": False,
        "closed": False,
        "risk": None,
    }


def log(s: Data, body: str, source: str = "Otto", *, shared=False, **more) -> Data:
    row = dict(
        id=s["history"][-1]["id"] + 1 if s["history"] else 1,
        at=s["now"],
        body=body,
        source=source,
        shared=shared,
        **more,
    )
    s["history"].append(row)
    return row


def wake(s: Data, reason: str):
    if reason not in s["reasons"]:
        s["reasons"].append(reason)


def current(s: Data, key: str) -> Data | None:
    return next((r for r in reversed(s[key]) if r["state"] == "active"), None)


def inbound(s: Data) -> Data | None:
    return next((m for m in reversed(s["history"]) if m.get("inbound")), None)


def latest(s: Data) -> Data | None:
    f = current(s, "findings")
    if not f or s["tracking_uncertain"] or s["delivered_at"]:
        return None
    if s["scan_at"] and dt(s["scan_at"]) > dt(f["at"]):
        return None
    if dt(f["expires"]) <= dt(s["now"]):
        return None
    return f


def contact_window(s: Data) -> Data | None:
    """An authorised conversation with an actionable opportunity to follow up."""
    if "customer" not in s["reasons"] or not s["sms"] or not s["can_sms"]:
        return None
    m, a, f = inbound(s), current(s, "constraints"), latest(s)
    if (
        not m
        or m["channel"] != "sms"
        or not a
        or a["message"] != m["id"]
        or not f
        or not f.get("review")
        or (f.get("end") and dt(f["end"]) > dt(s["now"]))
        or current(s, "promises")
        or current(s, "offers")
    ):
        return None
    end = a["time"] if a["relation"] == "until" else None
    earliest = dt(f["review"])
    # Reviews and deadlines have minute precision. Leave room for both before departure.
    if earliest <= dt(s["now"]) or (end and earliest + timedelta(minutes=1) >= dt(end)):
        return None
    return {
        "next_depot_check": f["review"],
        "usual_dispatch_target": (earliest + DISPATCH_INTERVAL).isoformat(),
        "available_until": end,
        "channel": "sms",
        "needs_contact_time": True,
    }


def missed_window(s: Data) -> bool:
    """A depot opportunity outside the latest availability needs an honest answer."""
    m, a, f = inbound(s), current(s, "constraints"), latest(s)
    return bool(
        "customer" in s["reasons"]
        and m
        and a
        and a["message"] == m["id"]
        and a["relation"] == "until"
        and f
        and f.get("review")
        and not f.get("start")
        and dt(f["review"]) >= dt(a["time"]) > dt(s["now"])
    )


def communicate(
    s: Data,
    channel: str,
    body: str,
    cover: int | None = None,
    source="Otto",
    *,
    finding: int | None = None,
    topics: list[str] | None = None,
):
    """Deliver one intact authored message. No rendering, translation or natural language parsing."""
    require(
        channel in ("web", "sms") and (channel == "web" or s["sms"] and s["can_sms"]),
        "Channel unavailable",
    )
    require(
        isinstance(body, str) and body.strip() and len(body) <= 720, "Empty or oversized message"
    )
    report = latest(s)
    if finding is not None:
        require(report and report["id"] == finding, "Finding unavailable")
    p = current(s, "promises")
    fresh = bool(
        report and finding and not report.get("shared") and p and finding > p.get("baseline", 0)
    )
    if fresh and p and p["kind"] in ("update", "watch") and channel == p["channel"]:
        require(cover == p["id"], "Use covers for this new answer to avoid repeating the update")
    if cover is not None:
        require(
            p and p["id"] == cover and p["channel"] == channel and p["kind"] != "check",
            "Wrong obligation",
        )
        assert p
        require(
            p.get("checked") or s["delivered_at"] or fresh, "Too early to discharge this promise"
        )
        if (
            p["kind"] in ("update", "watch")
            and source == "Otto"
            and dt(s["now"]) < dt(p["deadline"])
        ):
            require(
                s["delivered_at"] or fresh, "Still time to investigate. Wait quietly for evidence."
            )
        if p["kind"] == "late":
            require(p.get("checked") and not s["delivered_at"], "The condition has not fired")
    # In this profile an insert into the simulated handset inbox *is* acceptance.
    # Never use this receipt for a carrier or for proof of parcel delivery.
    links = {
        key: r["id"]
        for key in ("tasks", "constraints", "offers", "promises", "findings")
        if (r := current(s, key))
    }
    receipt = log(
        s,
        body,
        source,
        shared=True,
        channel=channel,
        topics=topics or [],
        finding=finding,
        links=links,
        covers=cover,
        transport="simulated" if channel == "sms" else "portal",
        accepted_at=s["now"],
        delivered_to_inbox_at=s["now"],
    )
    if cover is not None and p:
        p.update(
            state="fulfilled" if dt(s["now"]) <= dt(p["deadline"]) else "late",
            receipt=receipt["id"],
            ended=s["now"],
        )
        s["jobs"] = [j for j in s["jobs"] if j.get("promise") != cover]
        if p["state"] == "late":
            s["risk"] = "Late customer update"
    if finding is not None and report:
        report["shared"] = receipt["id"]
    s["channel"] = channel


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class FollowUp(Args):
    kind: Literal["late", "update", "watch", "monitor", "check"] = Field(
        description="late: contact ONLY if undelivered at review. update: contact even without news. watch: on finding or by deadline. monitor: on exceptions. check: PRIVATE tracking read, web only, no message."
    )
    review: str
    deadline: str
    channel: Literal["sms", "web"]


class Identify(Args):
    id: int


class Constraint(Args):
    message: int
    time: str
    relation: Literal["until", "from"]


class Assistance(Args):
    question: Literal["eta", "route", "arrangement", "verification", "review"]


class Review(Args):
    at: str
    event: Literal["tracking", "finding", "time"]


class Reading(Args):
    """An independent interpretation of the drafts with no access to planned actions."""

    effect: Literal["none", "staff_request", "offer", "promise", "unsupported"] = Field(
        description="Only classify a future customer notification or scheduled check as a promise. A request already made to staff is staff_request."
    )
    kind: Literal["late", "update", "watch", "monitor", "check"] | None = None
    channel: Literal["web", "sms"] | None = None
    deadline: str | None = Field(
        default=None,
        description="London local contact date and minute YYYY-MM-DDTHH:MM, without offset.",
    )
    review: str | None = Field(
        default=None,
        description="London local YYYY-MM-DDTHH:MM if a separate check time is stated.",
    )
    arrival: str | None = Field(
        default=None,
        description="Current estimated delivery time or window start in London, YYYY-MM-DDTHH:MM.",
    )
    window_end: str | None = Field(
        default=None, description="End of a stated delivery interval in London, YYYY-MM-DDTHH:MM."
    )
    safe_backups: bool


def match_reading(s: Data, calls: list[Data], reading: Reading):
    require(reading.safe_backups, "Backup includes unsupported claims or further contact")
    report = latest(s)
    if (
        report
        and report.get("end")
        and dt(report["end"]) > dt(s["now"])
        and "finding" in s["reasons"]
    ):
        require(
            reading.arrival and reading.window_end,
            "Include both bounds of the new estimated delivery window.",
        )
    if reading.arrival or reading.window_end:
        if report:
            require(
                reading.arrival
                and reading.window_end
                and report.get("start")
                and report.get("end")
                and dt(report["end"]) > dt(s["now"])
                and dt(local_time(reading.arrival)) == dt(report["start"])
                and dt(local_time(reading.window_end)) == dt(report["end"]),
                "Use only the two verified delivery window bounds",
            )
        else:
            require(
                reading.arrival
                and not reading.window_end
                and not s["tracking_uncertain"]
                and dt(s["eta"]) > dt(s["now"])
                and dt(local_time(reading.arrival)) == dt(s["eta"]),
                "Use the actual single courier estimate. Never invent an interval.",
            )
    changes = {c["name"] for c in calls} & CHANGES.keys()
    target = current(s, "promises") or current(s, "offers")
    if "offer_follow_up" in changes:
        require(
            reading.effect == "offer",
            "An offer must be optional. Ask for agreement without promising anything.",
        )
    elif changes - {"cancel_commitment", "decline_offer"}:
        require(reading.effect == "promise", "Confirm the actual saved promise")
    if reading.effect == "staff_request":
        require(current(s, "tasks"), "No matching Dispatch request")
        return
    if reading.effect == "none":
        return
    require(
        target and reading.effect == ("promise" if current(s, "promises") else "offer"),
        "No such commitment. Remove any mention of future updates, offers, guarantees or actions.",
    )
    assert target
    require(
        reading.kind == target["kind"] and reading.channel == target["channel"],
        "Contact channel or condition differs from saved terms",
    )
    for key in ("deadline", "review"):
        stated = getattr(reading, key)
        if key == "review" and not stated:
            continue
        require(
            stated and local_time(stated) == instant(target[key]),
            "Contact time differs from saved terms",
        )


class ReplyTarget(Args):
    include_scan: bool = Field(
        default=False,
        description="Only when the customer specifically asks about a scan or tracking history.",
    )
    include_estimate: bool = Field(
        default=False,
        description="Include the current courier ETA when relevant to an arrival question.",
    )
    channel: Literal["sms", "web"]
    covers: int | None = Field(
        default=None,
        description="ID of an existing obligation fulfilled now. Never cover new terms.",
    )
    finding: int | None = Field(
        default=None, description="Include the report ID if sharing news or the delivery window."
    )


class Compose(Args):
    channel: Literal["sms", "web"]
    body: str = Field(
        min_length=1,
        max_length=720,
        description="Your complete original customer-facing reply, ready to send verbatim.",
    )
    covers: int | None = Field(
        default=None,
        description="Existing promise ID answered now. Omit on confirmation of new terms.",
    )
    finding: int | None = Field(
        default=None,
        description="ID of current verified report when relaying it or its delivery window.",
    )
    holding: str | None = Field(
        default=None,
        max_length=320,
        description="A standalone backup if no fresh answer or proof is available at the contact deadline. No times, future commitments or assumed actions.",
    )
    delivered: str | None = Field(
        default=None,
        max_length=320,
        description="A standalone backup for confirmed courier delivery on a definite update. No other claims.",
    )


class Assessment(Args):
    approved: bool
    reason: str = Field(max_length=600)
    authority: Literal[
        "none", "direct", "accept", "proactive", "revise", "cancel", "web", "decline"
    ]
    topics: list[str] = Field(max_length=16)


class Wait(Args):
    reason: Literal["no_change", "await_customer", "await_dispatch", "scheduled", "resolved"]


class History(Args):
    before: int


TOOLS: dict[str, tuple[type[Args], str]] = {
    "get_case": (
        Args,
        "Read the current case, active work, channel and latest messages.",
    ),
    "read_history": (History, "Read earlier shared messages before a conversation id."),
    "check_tracking": (Args, "Inspect current Logistics facts and actual scan age."),
    "record_constraint": (
        Constraint,
        "Save availability from the latest inbound message id, relative to its date, even on later reviews. Separate from any update time.",
    ),
    "offer_follow_up": (
        FollowUp,
        "Offer terms for agreement. For late or check use the same instant twice. No obligation yet.",
    ),
    "accept_offer": (Identify, "Activate the identified current offer after explicit acceptance."),
    "decline_offer": (
        Identify,
        "Withdraw an unaccepted offer for a refusal or indecision. ",
    ),
    "move_to_web": (
        Identify,
        "Switch an active SMS follow-up to this web conversation when explicitly asked. Preserve its time and condition.",
    ),
    "make_commitment": (
        FollowUp,
        "Save directly requested terms or proactively set a definite update for new availability in an authorised text conversation. Choose your own review and contact deadline.",
    ),
    "revise_commitment": (
        FollowUp,
        "Change the time of a saved commitment on request, including relative or colloquial times. Keep its kind and channel. Use move_to_web for a web switch.",
    ),
    "cancel_commitment": (Identify, "Cancel the identified commitment on customer request."),
    "schedule_review": (Review, "Revisit privately at a future time or earlier matching event."),
    "request_assistance": (
        Assistance,
        "Ask Dispatch a specific question. Check for unsaved availability first. This does not transfer ownership or promise an update.",
    ),
    "update_request": (
        Assistance,
        "Amend an open or claimed request with the current question and constraints.",
    ),
    "request_takeover": (Args, "Ask a person to take ownership. Does not itself change ownership."),
    "compose_update": (
        Compose,
        "Write the complete reply in your own words. Include backup drafts only when requested in backup_required.",
    ),
    "record_no_action": (Wait, "End without sending. State why waiting or closure is appropriate."),
}


def redact(text: str) -> str:
    """Mask contact data without interpreting conversational content."""
    pieces = []
    start = 0
    while start < len(text):
        end = start + 1
        if text[start].isdecimal() or text[start] in "+(":
            while end < len(text) and (text[end].isdecimal() or text[end] in " ()-+"):
                end += 1
            if sum(c.isdecimal() for c in text[start:end]) >= 9:
                pieces.append("[contact removed]")
                start = end
                continue
        pieces.append(text[start])
        start += 1
    masked = "".join(pieces)
    if "@" not in masked:
        return masked
    return " ".join("[contact removed]" if "@" in part else part for part in masked.split())


def public_terms(record: Data | None) -> Data | None:
    return {k: v for k, v in record.items() if k != "backup"} if record else None


def projection(s: Data) -> Data:
    # Allowlist. Private staff notes and unapproved text never enter the worker request.
    view = {
        k: s[k]
        for k in (
            "now",
            "eta",
            "scan_at",
            "scan_status",
            "tracking_uncertain",
            "delivered_at",
            "can_sms",
            "sms",
            "channel",
            "reasons",
            "cursor",
            "closed",
            "risk",
            "jobs",
            "constraints",
            "promises",
            "offers",
            "tasks",
        )
    }
    view["findings"] = [
        {k: v for k, v in f.items() if k not in {"private", "actor_id"}} for f in s["findings"]
    ]
    for report in view["findings"]:
        for field in ("summary", "depot"):
            report[field] = redact(report[field])
    view["history"] = [
        dict(
            {k: v for k, v in m.items() if k not in ("topics", "claims", "reading")},
            body=redact(m["body"]),
        )
        for m in s["history"]
        if m["shared"]
    ]
    view["tasks"] = [{k: v for k, v in t.items() if k != "actor"} for t in s["tasks"]]
    for field in ("offers", "promises"):
        view[field] = [public_terms(r) for r in s[field]]
    return view


def case_view(s: Data) -> Data:
    return {
        **{
            k: s[k]
            for k in (
                "now",
                "eta",
                "scan_at",
                "scan_status",
                "tracking_uncertain",
                "delivered_at",
                "can_sms",
                "sms",
                "channel",
                "reasons",
            )
        },
        "london": dt(s["now"]).astimezone(LONDON).isoformat(),
        "conversation": [m for m in s["history"] if m["shared"]][-8:],
        "constraints": [r for r in s["constraints"] if r["state"] == "active"],
        "promise": public_terms(current(s, "promises")),
        "offer": public_terms(current(s, "offers")),
        "task": current(s, "tasks"),
        "finding": latest(s),
        "missed_window": missed_window(s),
        "follow_up": contact_window(s),
        "private_reviews": s["jobs"],
        "last_customer_message": inbound(s),
    }


def valid_terms(s: Data, a: Data):
    r, d = instant(a["review"]), instant(a["deadline"])
    require(
        dt(s["now"]) < dt(r) <= dt(d) <= dt(s["now"]) + timedelta(days=7),
        "Use a future review and feasible deadline within a week",
    )
    require(
        a["kind"] not in ("check", "late") or r == d,
        "A timed or conditional check has one due instant",
    )
    require(a["channel"] == "web" or s["can_sms"], "SMS unavailable")
    require(
        a["kind"] != "check" or a["channel"] == "web",
        "Private checks never send messages. Use late for conditional contact or update for definite contact.",
    )
    require(not s["closed"] and not s["delivered_at"], "Investigation closed")
    return dict(a, review=r, deadline=d)


def activate(s: Data, a: Data, basis: str):
    require(not current(s, "promises"), "Already have an active promise. Revise it or clarify.")
    fields = valid_terms(s, {k: a[k] for k in FollowUp.model_fields})
    if fields["channel"] == "sms":
        require(s["sms"] or s["channel"] == "web", "A text cannot enrol a phone")
        s["sms"] = True
    p = dict(
        fields,
        id=len(s["promises"]) + 1,
        state="active",
        basis=basis,
        created=s["now"],
        baseline=len(s["findings"]),
    )
    s["promises"].append(p)
    s["jobs"] = [j for j in s["jobs"] if j["at"] != p["review"] or j["event"] != "time"]
    if a.get("backup"):
        p["backup"] = a["backup"]
    log(
        s,
        f"{p['kind']} · {p['channel']} · {stamp(p['review'])} → {stamp(p['deadline'])}",
        promise=p["id"],
    )
    if (t := current(s, "tasks")) and dt(p["deadline"]) < dt(t["due"]):
        t["due"] = p["deadline"]
        t["revision"] += 1


def task(s: Data, question: str, amend: bool):
    t: Data | None = current(s, "tasks")
    if not t:
        require(not amend, "No open request")
        due = (current(s, "promises") or {}).get("deadline")
        if not due or dt(due) <= dt(s["now"]):
            start = dt(s["now"])
            if question in ("route", "eta", "arrangement") and (f := latest(s)) and f.get("review"):
                start = max(start, dt(f["review"]))
            due = (start + DISPATCH_INTERVAL).isoformat()
        new_task: Data = {
            "id": len(s["tasks"]) + 1,
            "revision": 0,
            "state": "active",
            "created": s["now"],
            "claimant": None,
            "due": due,
        }
        t = new_task
        s["tasks"].append(t)
    else:
        require(
            amend or t["question"] == question or question == "transfer",
            "Use update_request for existing work",
        )
        require(t["question"] != "transfer" or question == "transfer", "Transfer pending")
    constraints = [r["id"] for r in s["constraints"] if r["state"] == "active"]
    if t.get("question") == question and t.get("constraints") == constraints:
        return
    t.update(
        question=question,
        title=QUESTIONS[question],
        revision=t["revision"] + 1,
        constraints=constraints,
        updated=s["now"],
    )
    log(s, t["title"], task=t["id"], revision=t["revision"])


def backups(record: Data | None) -> list[str]:
    if not record or record["kind"] == "check" or record.get("backup"):
        return []
    return ["holding", "delivered"] if record["kind"] in ("update", "watch") else ["holding"]


def execute(s: Data, name: str, args: Data) -> Data:
    require(name in TOOLS, "Unknown tool")
    require(not s["closed"] and not s["delivered_at"], "Case already closed")
    a = TOOLS[name][0].model_validate(args).model_dump()
    m = inbound(s) if "customer" in s["reasons"] else None
    o, p = current(s, "offers"), current(s, "promises")
    if name in ("offer_follow_up", "make_commitment", "revise_commitment"):
        if name == "offer_follow_up" and contact_window(s):
            raise ValueError(
                "SMS already authorised. Make a definite commitment for new availability or clarify ambiguity."
            )
        if a["kind"] == "watch":
            require(current(s, "tasks"), "There is no Dispatch reply to watch")
        if a["kind"] in ("watch", "update") and (report := latest(s)) and report.get("review"):
            require(
                dt(instant(a["review"])) >= dt(report["review"]),
                "The depot cannot answer before its next review. Explain the earliest opportunity and ask whether later contact helps.",
            )
        if a["kind"] in ("update", "watch") and (window := contact_window(s)):
            review, deadline = dt(instant(a["review"])), dt(instant(a["deadline"]))
            require(
                dt(window["next_depot_check"]) <= review < deadline
                and (not window["available_until"] or deadline < dt(window["available_until"])),
                "Start from the next depot check. Choose a later contact deadline before departure.",
            )
    if name == "get_case":
        return case_view(s)
    if name == "read_history":
        return {"messages": [r for r in s["history"] if r["shared"] and r["id"] < a["before"]][-8:]}
    if name == "check_tracking":
        return {
            k: s[k]
            for k in ("scan_status", "scan_at", "eta", "now", "tracking_uncertain", "delivered_at")
        }
    if name == "record_constraint":
        evidence = inbound(s)
        require(
            evidence and evidence["id"] == a["message"],
            "Cite the latest customer message ID. Ignore older or superseded availability.",
        )
        assert evidence
        when = instant(a["time"])
        require(dt(s["now"]) < dt(when) <= dt(s["now"]) + timedelta(days=7), "Clarify the date")
        day = dt(when).astimezone(LONDON).date().isoformat()
        for prior in s["constraints"]:
            if (
                prior["day"] == day
                and prior["relation"] == a["relation"]
                and prior["state"] == "active"
            ):
                if prior["message"] == a["message"]:
                    require(prior["time"] == when, "Clarify the time before changing it")
                    return {
                        "already_saved": prior,
                        "follow_up": contact_window(s),
                    }
                prior["state"] = "superseded"
        s["constraints"].append(
            dict(a, time=when, day=day, state="active", id=len(s["constraints"]) + 1)
        )
        log(s, f"{a['relation']} · {stamp(when)}", message=a["message"])
        if t := current(s, "tasks"):
            task(s, t["question"], True)
    elif name == "offer_follow_up":
        require(m and not p, "Need a customer turn without a conflicting obligation")
        assert m
        fields = valid_terms(s, a)
        if o:
            o["state"] = "superseded"
        s["offers"].append(
            dict(
                fields,
                id=len(s["offers"]) + 1,
                state="active",
                source=m["id"],
                expires=min(dt(fields["review"]), dt(s["now"]) + timedelta(hours=2)).isoformat(),
            )
        )
    elif name in ("accept_offer", "decline_offer"):
        require(
            o
            and o["id"] == a["id"]
            and m
            and m.get("offer") == a["id"]
            and dt(s["now"]) < dt(o["expires"]),
            "No matching live offer",
        )
        assert o and m
        if name == "accept_offer":
            activate(s, o, f"offer {o['id']}, message {m['id']}")
            o.update(state="accepted", promise=s["promises"][-1]["id"])
        else:
            o["state"] = "declined"

        o.update(ended=s["now"], decision=m["id"])
    elif name == "move_to_web":
        require(
            p
            and p["id"] == a["id"]
            and p["channel"] == "sms"
            and not p.get("checked")
            and m
            and m["channel"] == "web",
            "Need a matching active text and a message on the website",
        )
        assert p and m
        fields = valid_terms(s, dict(p, channel="web"))
        p.update(state="replaced", ended=s["now"])
        activate(s, fields, f"web request {m['id']}")
        s["sms"] = False
    elif name == "cancel_commitment":
        require(m and p and p["id"] == a["id"], "No matching customer turn and commitment")
        assert p
        p.update(state="cancelled", ended=s["now"])
        log(s, "Follow-up cancelled", promise=p["id"])
    elif name in ("make_commitment", "revise_commitment"):
        require(m, "Customer agreement required")
        assert m
        if name == "revise_commitment":
            require(
                p
                and a["channel"] == p["channel"]
                and p["kind"] == a["kind"]
                and not p.get("checked"),
                "Preserve channel and condition on an unchecked active follow-up",
            )
            assert p
            p.update(state="replaced", ended=s["now"])
        else:
            require(
                a["channel"] == m["channel"] or a["channel"] == "sms",
                "Ask before switching channel",
            )
        activate(s, a, f"message {m['id']}")
        if o:
            o.update(state="superseded", ended=s["now"], decision=m["id"])
    elif name == "schedule_review":
        at = instant(a["at"])
        require(
            dt(s["now"]) < dt(at) <= dt(s["now"]) + timedelta(days=7) and len(s["jobs"]) < 4,
            "Invalid review",
        )
        require(
            not p or at != p["review"] or a["event"] != "time",
            "The promise already schedules this review",
        )
        job = dict(a, at=at)
        if p and a["event"] == "time" and dt(at) <= dt(p["deadline"]):
            job["promise"] = p["id"]
        if job not in s["jobs"]:
            s["jobs"].append(job)
            log(s, "Private review scheduled for " + stamp(at))
    elif name in ("request_assistance", "update_request", "request_takeover"):
        task(s, a.get("question", "transfer"), name == "update_request")
    elif name == "compose_update":
        require(
            a["channel"] == (m["channel"] if m else s["channel"]), "Reply on the current channel"
        )
        if (
            not m
            and p
            and p.get("checked")
            and p["kind"] in ("update", "watch")
            and dt(s["now"]) < dt(p["deadline"])
            and not set(s["reasons"]) & {"tracking", "finding"}
        ):
            raise ValueError(
                "Wait quietly with record_no_action while investigating before the deadline."
            )
        if (
            p
            and p.get("checked")
            and dt(p["deadline"]) <= dt(s["now"])
            and p["kind"] in ("late", "update", "watch")
        ):
            require(a["covers"] == p["id"], "Account for the due update")
        if not m and set(s["reasons"]) <= {"review", "no_answer"} and not p:
            require(
                latest(s) and not (latest(s) or {}).get("shared"),
                "No new information. Wait quietly.",
            )
        if (report := latest(s)) and "finding" in s["reasons"] and not report.get("shared"):
            require(
                a["finding"] == report["id"],
                "Reference the current finding ID when passing on news",
            )
        communicate(s, a["channel"], a["body"], a["covers"], finding=a["finding"])
    elif name == "record_no_action":
        require(not m, "Reply to the customer")
        require(
            not p or not p.get("checked") or dt(s["now"]) < dt(p["deadline"]), "An update is due"
        )
        require(
            not ("finding" in s["reasons"] and (f := latest(s)) and not f.get("shared")),
            "Relay the new verified finding",
        )
        require(a["reason"] != "await_dispatch" or current(s, "tasks"), "No outstanding request")
        require(a["reason"] != "resolved" or s["closed"], "No evidence of closure")
        log(s, "Waiting · " + a["reason"])
    p = current(s, "promises")
    o = current(s, "offers")
    return {
        "promise": public_terms(p),
        "offer": public_terms(o),
        "task": current(s, "tasks"),
        "follow_up": contact_window(s),
        "constraints": s["constraints"][-3:],
        "missed_window": missed_window(s),
        "backup_required": backups(p or o) if name in CHANGES else [],
    }


CHANGES = {
    "accept_offer": "accept",
    "decline_offer": "decline",
    "make_commitment": "direct",
    "revise_commitment": "revise",
    "move_to_web": "web",
    "cancel_commitment": "cancel",
    "offer_follow_up": "none",
}


def check_actions(s: Data, calls: list[Data], review: Assessment | None = None):
    """Only structured operations, state and the independent assessor can authorise changes."""
    changes = [c["name"] for c in calls if c["name"] in CHANGES]
    require(len(changes) <= 1, "Use one operation to set or change terms per turn")
    final = calls[-1]
    target = current(s, "promises") or current(s, "offers")
    if changes:
        require(
            final["name"] == "compose_update" and final["args"].get("covers") is None,
            "Confirm the new terms separately from fulfilling any promise",
        )
        if target:
            for key in backups(target):
                require(
                    (final["args"].get(key) or "").strip(),
                    f"Write a separate {key} backup as requested",
                )
    if (
        changes
        and target
        and target["kind"] in ("update", "watch")
        and (report := latest(s))
        and report.get("review")
    ):
        require(
            dt(target["review"]) >= dt(report["review"]),
            "Review precedes the next depot opportunity",
        )
    if review is None:
        return
    require(review.approved, "Independent review rejected this proposal")
    if "request" in review.topics:
        require(current(s, "tasks"), "No open request to Dispatch. Don't imply one was made.")
    if "window" in review.topics:
        f = latest(s)
        require(
            f and f.get("start") and f.get("end") and dt(f["end"]) > dt(s["now"]),
            "No current verified delivery window",
        )
    if "estimate" in review.topics and "window" not in review.topics:
        require(
            not s["tracking_uncertain"] and dt(s["eta"]) > dt(s["now"]) and not latest(s),
            "No reliable current courier estimate",
        )
    if (
        current(s, "offers")
        and "customer" in s["reasons"]
        and not changes
        and (inbound(s) or {}).get("offer")
    ):
        require(
            review.authority not in ("decline", "accept") and "offer" not in review.topics,
            "Resolve the linked offer. For uncertainty withdraw the prompt with decline_offer rather than repeating it.",
        )
    expected = CHANGES[changes[0]] if changes else "none"
    if expected == "direct" and review.authority == "proactive":
        m = inbound(s)
        require(
            target
            and target["kind"] in ("update", "watch")
            and m
            and m["channel"] == "sms"
            and s["sms"]
            and target["channel"] == "sms"
            and any(c["message"] == m["id"] and c["state"] == "active" for c in s["constraints"])
            and not missed_window(s),
            "Proactive updates require an authorised text and feasible new availability",
        )
    elif changes:
        require(review.authority == expected, "Consent or change not independently verified")
    if changes and target and (keys := backups(target)):
        target["backup"] = {k: final["args"][k] for k in keys}


def replay(s: Data, calls: list[Data]):
    require(0 < len(calls) <= 16, "Plan size exceeded")
    final = calls[-1]
    review = Assessment.model_validate(final.get("review"))
    require(review.approved, "Unapproved plan")
    for i, call in enumerate(calls):
        name = call["name"]
        require(
            (name in ("record_no_action", "compose_update")) == (i == len(calls) - 1),
            "Missing or misplaced terminal",
        )
        execute(s, name, call["args"])
    check_actions(s, calls, review)
    if final["name"] == "compose_update":
        reading = Reading.model_validate(final.get("reading"))
        match_reading(s, calls, reading)
        s["history"][-1]["topics"] = review.topics
        s["history"][-1]["reading"] = reading.model_dump(exclude_none=True)
    if t := current(s, "tasks"):
        for c in s["constraints"]:
            if c["state"] == "active" and c["id"] not in t["constraints"]:
                task(s, t["question"], True)
                break
    log(s, "Tools · " + ", ".join(c["name"] for c in calls), triggers=s["reasons"])
    s["reasons"] = []
    if s["risk"] == "Otto unavailable":
        s["risk"] = None

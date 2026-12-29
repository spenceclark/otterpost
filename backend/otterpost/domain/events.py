"""What happens to a case: tracking, the passing of time, and what people do to it.

Everything here records a fact, tracks a deadline or wakes Otto. Nothing decides what Otto
should say or do about it.
"""

from datetime import datetime, timedelta
from typing import Any

from otterpost.domain.case import (
    AWAITING,
    BOOKING,
    CHASE,
    HORIZON,
    LEAD,
    Data,
    accept,
    active,
    agree_to_wait,
    ask,
    can_text,
    describe,
    dt,
    end_follow_up,
    end_memory,
    end_texts,
    failing,
    find,
    given,
    keep,
    known,
    log,
    london,
    messages,
    moment,
    open_request,
    raised_by_otto,
    require,
    schedule,
    send,
    set_depot,
    shown_status,
    unchecked,
    wake,
)

# Sources Logistics uses for its own shared notices. Any other name is a person in Dispatch.
NOTICES = {"Depot", "Courier", "Delivery service", "Dispatch", "SMS status", "Simulated SMS"}
SYSTEM = "OtterPost"
DOUBT = "A text may not have arrived"


# Logistics


def observe(s: Data, p: Data, customer: str, owner: str, facts: Data | None = None) -> bool:
    """Bring in a fresh reading from Logistics. Returns False if it is older than what we have."""
    first = "now" not in s
    # Compare with the last reading. After an outage the case's own clock can be ahead of it.
    last = p["clock_at"] if first else s.get("read_at") or s["now"]
    if dt(p["clock_at"]) < dt(last) or p["control_version"] < s.get("version", 0):
        return False
    before = {k: s.get(k) for k in ("scan_status", "eta", "tracking_uncertain", "owner")}
    s.update(
        reference=p["reference"],
        now=p["clock_at"] if first else max(s["now"], p["clock_at"], key=dt),
        read_at=p["clock_at"],
        eta=p["eta"],
        scan_at=p["scan_at"],
        scan_status=p["scan_status"],
        tracking_uncertain=p["tracking_uncertain"],
        tracking_stale=not p["fresh"],
        can_sms=p["sms_mode"] in ("simulated", "live") and not p["sms_opted_out"],
        version=p["control_version"],
        owner=owner,
        dispute=p["dispute_open"],
    )
    regain(s)
    read_timeline(s, p["timeline"], customer, first)
    phone = p.get("phone", "simulated")
    if s.get("phone", "simulated") != phone:
        # Agreeing to texts on one phone says nothing about another, least of all a real one.
        s["phone"] = phone
        if s["texts"]:
            stop_texts(s, "a different phone")
    if not s["can_sms"]:
        stop_texts(s, "STOP" if p["sms_opted_out"] else "texts switched off")
    if not first:
        if before["owner"] != owner:
            change_owner(s, owner)
        if not p["delivered_at"]:
            if before["scan_status"] != s["scan_status"]:
                wake(s, "scan", f"New courier scan: {s['scan_status'].replace('_', ' ')}.")
            if dt(str(before["eta"])) != dt(s["eta"]):
                wake(s, "scan", f"The courier's estimate changed to {london(s['eta'])}.")
        if s["tracking_uncertain"] and not before["tracking_uncertain"]:
            wake(s, "scan", "Courier scans now conflict. The status is unverified.")
    if facts:
        read_redelivery(s, p, facts, first)
    if p["delivered_at"] and not s["delivered_at"]:
        delivered(s, p["delivered_at"], quietly=first)
    return True


def lose(s: Data, clock: str, lost: datetime, now: datetime) -> None:
    """Logistics is out of reach. Keep time from its last answer, so deadlines still arrive.

    `clock` is the last time it gave. `lost` and `now` are real times, saved so that a restart
    partway through carries on from the right place.
    """
    gone = s.get("unreachable")
    if not gone:
        gone = s["unreachable"] = {
            "since": max(s["now"], clock, key=dt),
            "lost": lost.isoformat(),
            "after": s["history"][-1]["id"] if s["history"] else 0,
        }
    # Whole minutes, as every deadline is, so an open page isn't refreshed every second.
    passed = timedelta(minutes=int((now - dt(gone["lost"])).total_seconds() // 60))
    s["now"] = max(s["now"], (dt(gone["since"]) + passed).isoformat(), key=dt)


def regain(s: Data) -> None:
    """Logistics answers again. Wake Otto only if the customer was told something meanwhile."""
    gone = s.pop("unreachable", None)
    if not gone or s["owner"] != "otto":
        return
    told = [m for m in messages(s) if m["id"] > gone["after"] and not m.get("sequence")]
    if any(not m.get("inbound") for m in told):
        news = f"Logistics can be reached again, after being out of reach from {london(gone['since'])}."
        wake(s, "reconnected", f"{news} You wrote to the customer in between.")


def read_timeline(s: Data, timeline: list[Data], customer: str, first: bool) -> None:
    """Logistics' shared timeline is the durable inbox, so a missed notification loses nothing."""
    latest = None
    for item in timeline:
        if item.get("audience") == "dispatch" or item["sequence"] <= s["cursor"]:
            continue
        s["cursor"] = item["sequence"]
        inbound = item["source"] in (customer, customer + " · SMS")
        channel = "sms" if item["source"].endswith(" · SMS") else "web"
        row = log(
            s,
            item["body"],
            "Customer" if inbound else item["source"],
            shared=True,
            channel=channel,
            sequence=item["sequence"],
            **({"inbound": True} if inbound else {}),
        )
        row["at"] = item["occurred_at"]
        if inbound:
            s["channel"] = channel
        if inbound or item["source"] not in NOTICES:
            latest = row
            if inbound and not first:
                said(s, row)
    # A conversation that began before this table existed. Pick up only an unanswered message.
    if first and latest and latest.get("inbound"):
        said(s, latest)


def said(s: Data, row: Data) -> None:
    if s["owner"] == "otto":
        wake(s, "customer", f"The customer wrote message {row['id']}.")


def receive(s: Data, body: str, channel: str = "web") -> None:
    """A message Logistics doesn't hold: any real text, and anything sent after delivery."""
    row = log(s, body, "Customer", shared=True, channel=channel, inbound=True)
    s["channel"] = channel
    if s["owner"] == "otto":
        said(s, row)
    elif s["delivered_at"]:
        ask(s, "Customer wrote after delivery", body, False, "Customer")


def read_redelivery(s: Data, p: Data, facts: Data, first: bool) -> None:
    old = s["redelivery"] or {}
    kind, status = p["task_kind"], p["task_status"]
    paid = (
        {"open": "waiting for approval", "approved": "approved"}.get(status)
        if kind == "premium"
        else None
    )
    if not paid and old.get("paid_slot") in (
        "waiting for approval",
        "approved",
        "declined or expired",
    ):
        paid = None if p["booking_status"] else "declined or expired"
    s["redelivery"] = {
        "needed": p["scan_status"] == "attempt_failed" and not p["delivered_at"],
        "can_check_access": facts["can_assist"],
        "access_check": "with Dispatch" if kind == "access" else None,
        "access_confirmed": facts["finding"],
        "slots": facts["slots"],
        "paid_slot": paid,
        "paid_approved": paid == "approved",
        "booking": p["booking_status"],
    }
    if first:
        return
    for key, text in {
        "access_confirmed": "The depot confirmed access: {}",
        "paid_slot": "Paid redelivery: {}.",
        "booking": "Redelivery booking. {}",
    }.items():
        value = s["redelivery"][key]
        if (
            value
            and value != old.get(key)
            and value not in ("waiting for approval", "pending", "submitting")
        ):
            wake(s, "redelivery", text.format(BOOKING.get(value, value)))


def delivered(s: Data, at: str, *, quietly: bool = False) -> None:
    s.update(delivered_at=at, scan_status="delivered")
    s["now"] = max(s["now"], at, key=dt)
    for o in active(s, "offers"):
        o.update(state="withdrawn", ended=s["now"])
    for f in active(s, "follow_ups"):
        if f["only_if_undelivered"]:
            end_follow_up(s, f, "not needed", "not needed · the parcel was delivered")
    for e in s["effects"]:
        if e["state"] == "pending":
            e["state"] = "dropped"
    if not quietly and (any(m.get("inbound") for m in messages(s)) or active(s, "follow_ups")):
        wake(s, "scan", f"The courier recorded delivery at {london(at)}.")


def text_result(s: Data, m: Data, status: str, why: str = "") -> None:
    """What became of a real text. A promise isn't kept by a text that never arrived."""
    m["text"]["status"] = status
    if status == "uncertain":
        s["risk"] = DOUBT
    elif s["risk"] == DOUBT:
        s["risk"] = None
    if status == "delivered":
        # Twilio can report a failure and then correct it, so the promise may be open again by now.
        s["reasons"] = [r for r in s["reasons"] if r.get("message") != m["id"]]
        for f in s["follow_ups"]:
            if f["id"] in (m.get("keeps") or []) and f["state"] in (AWAITING, "active"):
                keep(s, f, m)
    if status in ("failed", "stopped"):
        note = f"Text in message {m['id']} wasn't " + (
            "delivered" if status == "failed" else "sent"
        )
        log(s, note + (f" · {why}" if why else ""), "Service")
        owed = reopen(s, m)
        # Told only that a promise was open again, he spent whole turns working out what that meant.
        still = "".join(
            f" The customer is still owed follow-up {f['id']} by {london(f['contact_by'])}."
            for f in owed
        )
        if status == "stopped" and owed and s["owner"] == "otto":
            wake(s, "stopped", f"{note}, because texts are off.{still}", message=m["id"])
        if status == "failed":
            if s["owner"] == "otto":
                detail = note + (f", because {why}." if why else ".") + still
                wake(s, "text", detail, message=m["id"])
                if failing(s):
                    for f in active(s, "follow_ups"):
                        f["blocked"] = f["channel"] == "sms" or f.get("blocked", False)
            else:
                s["risk"] = "A text didn't reach the customer"


def reopen(s: Data, m: Data) -> list[Data]:
    """The promises this text was meant to keep are owed again, with their deadline as it was."""
    owed = []
    for f in s["follow_ups"]:
        if f["state"] != AWAITING or f["receipt"] != m["id"]:
            continue
        if f["only_if_undelivered"] and s["delivered_at"]:
            end_follow_up(s, f, "not needed", "not needed · the parcel was delivered")
            continue
        for key in ("ended", "ended_by", "receipt", "seen"):
            f.pop(key, None)
        f["state"] = "active"
        if not can_text(s):
            f["blocked"] = True
        log(s, f"Follow-up {f['id']} open again", "Service", follow_up=f["id"])
        owed.append(f)
    return owed


def unconfirmed(s: Data) -> list[Data]:
    """Promises resting on a text that may not have arrived. It is never sent again, so a person can look."""
    found = []
    for f in s["follow_ups"]:
        if f["state"] != AWAITING or f.get("seen"):
            continue
        m = next(m for m in s["history"] if m["id"] == f["receipt"])
        # One written close to the deadline still gets a few minutes for its receipt.
        by = max(dt(f["contact_by"]), dt(m["accepted_at"]) + LEAD)
        if m["text"]["status"] == "uncertain" or dt(s["now"]) >= by:
            found.append(f)
    return found


def stop_texts(s: Data, why: str = "STOP") -> None:
    end_texts(s, s["history"][-1]["id"] if s["history"] else 0, why)
    for f in active(s, "follow_ups"):
        if f["channel"] == "sms" and not f.get("blocked"):
            f["blocked"] = True
            wake(
                s,
                "stopped",
                f"Texts are off now ({why}). Follow-up {f['id']} was to go by text.",
                follow_up=f["id"],
            )


def change_owner(s: Data, owner: str) -> None:
    if owner == "otto":
        log(s, "Handed back to Otto", "Dispatch")
        wake(s, "handback", "Dispatch handed the conversation back to you.")
        return
    log(s, "Dispatch took over", "Dispatch")
    s["reasons"] = []
    s["risk"] = None
    for o in active(s, "offers"):
        o.update(state="withdrawn", ended=s["now"])
    for e in s["effects"]:
        if e["state"] == "pending" and not e.get("body"):
            e["state"] = "dropped"
    if (r := open_request(s)) and r["transfer"]:
        r.update(state="completed", ended=s["now"], revision=r["revision"] + 1)


# Time


def tick(s: Data, stuck: bool) -> None:
    """Keep every deadline without the model. `stuck` means Otto can't be reached right now."""
    now = dt(s["now"])
    for o in active(s, "offers"):
        if dt(o["expires"]) <= now:
            o.update(state="expired", ended=s["now"])
            log(s, f"Offer {o['id']} expired", "Service")
    for r in active(s, "reminders"):
        if dt(r["at"]) <= now:
            r["state"] = "done"
            if s["owner"] == "otto":
                wake(s, "reminder", f"Your reminder: {r['note']}")
    if r := open_request(s):
        if dt(r["due"]) - now <= CHASE and not r.get("escalated"):
            r["escalated"] = s["now"]
            log(s, "Unanswered request escalated", "Service", request=r["id"])
        if dt(r["due"]) <= now and not r.get("overdue"):
            r["overdue"] = True
            if s["owner"] == "otto":
                wake(
                    s,
                    "request",
                    f"Dispatch hasn't answered request {r['id']}, expected by {london(r['due'])}.",
                )
    for f in active(s, "follow_ups"):
        due(s, f, stuck)


def due(s: Data, f: Data, stuck: bool) -> None:
    now, by = dt(s["now"]), dt(f["contact_by"])
    stage = 3 if by <= now else 2 if by - now <= LEAD else 1 if dt(f["check_at"]) <= now else 0
    if dt(f["check_at"]) > now:
        stage = 0
    if stage > f.get("stage", 0):
        f["stage"] = stage
        f.setdefault("checked", s["now"])
        if s["owner"] == "otto":
            when = f"The customer hears from you by {london(f['contact_by'])}."
            wake(s, "due", f"Follow-up {f['id']} is due: {f['about']}. {when}", follow_up=f["id"])
    if stage < 3 or f.get("missed"):
        return
    if s["owner"] != "otto" or f.get("blocked"):
        f["missed"] = True
        why = "texts are off" if f.get("blocked") else "Dispatch owns the case"
        s["risk"] = f"Overdue follow-up · {why}"
        log(s, f"Follow-up {f['id']} overdue · {why}", "Service", follow_up=f["id"])
    elif stuck:
        cover(s, f)


def cover(s: Data, f: Data) -> None:
    """The deadline is here and Otto can't answer. Tell the customer, and tell Dispatch."""
    channel = f["channel"] if can_text(s) else "web"
    ask(
        s,
        "Follow-up needs a person",
        f"Otto couldn't be reached when this was due: {describe(f)}.",
        True,
        SYSTEM,
    )
    if f["standby_message"] and not s["delivered_at"]:
        send(s, channel, f["standby_message"], "Otto", [], standby=True)
        end_follow_up(
            s, f, "standby sent", "reached its deadline · Otto's standby message was sent"
        )
    else:
        news = (
            f"the courier recorded your parcel as delivered at {london(s['delivered_at'])}."
            if s["delivered_at"]
            else "we don't have it yet."
        )
        send(
            s,
            channel,
            f"Automatic message from OtterPost: we promised you an update by now, and {news} "
            "We've asked a person in Dispatch to get back to you.",
            SYSTEM,
            [],
        )
        end_follow_up(s, f, "missed", "missed · the customer was sent an automatic message")
    s["risk"] = "Otto couldn't be reached · follow-up needs a person"


def give_up(s: Data) -> None:
    """Otto has failed to produce a turn. Put the conversation in front of a person."""
    waiting = any(r["kind"] == "customer" for r in s["reasons"])
    woken = "; ".join(r["detail"] for r in s["reasons"])
    ask(s, "Otto can't respond", f"Please pick this up. {woken}", True, SYSTEM)
    if waiting:
        last = next(m for m in reversed(messages(s)) if m.get("inbound"))
        channel = "sms" if last["channel"] == "sms" and can_text(s) else "web"
        send(
            s,
            channel,
            "Automatic message from OtterPost: Otto can't answer right now. "
            "We've passed your message to a person in Dispatch.",
            SYSTEM,
            [],
        )
    s["reasons"] = []
    s["risk"] = "Otto couldn't respond · needs a person"


# People


def customer_command(s: Data, b: Data) -> None:
    op = b.get("operation")
    if op == "forget":
        end_memory(s, b["id"], "deleted", "Customer")
        log(s, "Deleted something Otto knew about them", "Customer")
        return
    if op in ("accept", "decline"):
        o = find(s, "offers", b["id"], "offer")
        if op == "accept":
            accept(s, o, None, "button")
        else:
            o.update(state="declined", ended=s["now"])
            log(s, f"Declined offer {o['id']}", "Customer")
        return
    require(op in ("cancel", "edit"), "Unknown action.")
    f = find(s, "follow_ups", b["id"], "follow-up")
    if op == "cancel":
        end_follow_up(s, f, "cancelled", "cancelled", "Customer")
        return
    require(not f.get("stage"), "Otto is already checking this one.")
    check = moment(b["check_at"])
    by = dt(f["contact_by"]) + (dt(check) - dt(f["check_at"]))
    require(
        dt(s["now"]) < dt(check) and by <= dt(s["now"]) + HORIZON,
        "Choose a time in the next 14 days.",
    )
    end_follow_up(s, f, "changed", "changed", "Customer")
    fields = ("about", "channel", "only_if_undelivered", "standby_message")
    schedule(
        s,
        {**{k: f[k] for k in fields}, "check_at": check, "contact_by": by.isoformat()},
        f"customer changed follow-up {f['id']}",
    )


def staff_command(s: Data, b: Data, actor: str, name: str) -> None:
    op = str(b.get("operation"))
    if op == "forget":
        end_memory(s, b["id"], "withdrawn", name)
        log(s, "Withdrew something Otto knew about this customer", name)
        return
    if op == "depot":
        set_depot(s, b["at_depot"] or None, name)
        return
    if op == "message":
        keeps = [find(s, "follow_ups", i, "follow-up") for i in b.get("keeps") or []]
        channel = b["channel"]
        require(channel in ("web", "sms"), "Choose a channel.")
        require(
            all(f["channel"] == channel for f in keeps), "That follow-up was promised another way."
        )
        for f in unconfirmed(s):
            f["seen"] = True
        send(s, channel, b["body"], name, keeps)
        s["risk"] = None
        return
    if op == "request":
        require(b["title"].strip() and b["details"].strip(), "Describe the request.")
        ask(s, b["title"].strip()[:90], b["details"].strip()[:900], False, name)
        return
    if op == "correct":
        answer(s, b, actor, name, None)
        return
    r = open_request(s)
    require(
        r and r["id"] == b["id"] and r["revision"] == b["request_revision"],
        "The request changed. Review the latest details.",
    )
    assert r
    mine = r.get("actor") == actor
    if op in ("wait", "answer_now"):
        agree_to_wait(s, r, op == "wait", name)
        r["revision"] += 1
        return
    match op:
        case "claim":
            require(not r["claimant"], "Already claimed.")
            r.update(claimant=name, actor=actor)
        case "release":
            require(mine, "Another operator holds this request.")
            r.update(claimant=None, actor=None)
        case "reassign":
            reason = b["reason"].strip()
            require(r.get("actor") and not mine and 0 < len(reason) <= 300, "Give a reason.")
            log(s, f"Request taken over from {r['claimant']} · {reason}", name, request=r["id"])
            r.update(claimant=name, actor=actor)
        case "no_answer":
            require(mine, "Claim the request first.")
            r["attempted"] = s["now"]
            if s["owner"] == "otto":
                wake(s, "request", f"Dispatch tried on request {r['id']} and has no answer yet.")
        case "escalate":
            r["escalated"] = s["now"]
        case "complete":
            require(mine, "Claim the request first.")
            answer(s, b, actor, name, r["id"])
            r.update(state="completed", ended=s["now"])
        case _:
            require(False, "Unknown action.")
    r["revision"] += 1
    log(s, f"{op.replace('_', ' ').capitalize()} · {r['title']}", name, request=r["id"])


def answer(s: Data, b: Data, actor: str, name: str, request: int | None) -> None:
    """What a colleague found out. The summary may reach the customer. The private note never does."""
    old = None
    if request is None:
        old = find(s, "answers", b["id"], "answer")
        old.update(state="corrected")
    require(b.get("verified") is True, "Confirm it with the source first.")
    summary, source, private = (
        str(b.get(k) or "").strip() for k in ("summary", "depot", "private")
    )
    require(
        0 < len(source) <= 60 and 0 < len(summary) <= 600 and len(private) <= 1600,
        "Fill in the source and what they said.",
    )
    row: Data = {
        "id": len(s["answers"]) + 1,
        "state": "active",
        "author": name,
        "actor": actor,
        "at": s["now"],
        "depot": source,
        "summary": summary,
        "private": private,
        "request": request,
        "corrects": old["id"] if old else None,
    }
    for field in ("review", "start", "end"):
        if b.get(field):
            row[field] = moment(b[field])
            require(
                dt(s["now"]) < dt(row[field]) <= dt(s["now"]) + timedelta(days=14),
                "Use a time in the next 14 days.",
            )
    require(("start" in row) == ("end" in row), "Give both ends of the window.")
    require("start" not in row or dt(row["start"]) < dt(row["end"]), "Check the window.")
    s["answers"].append(row)
    if b.get("at_depot"):
        set_depot(s, b["at_depot"], name)
    # For the overnight review. The parcel can move to another depot before then.
    row["handled_by"] = s.get("knowledge", {}).get("depot")
    if b.get("just_this_case"):
        row["just_this_case"] = True
    note = f" · Private: {private}" if private else ""
    log(
        s,
        f"{'Correction' if old else 'Answer'} · {source} · {summary}{note}",
        name,
        answer=row["id"],
    )
    if s["owner"] == "otto":
        what = f"corrected answer {old['id']}" if old else f"answered request {request}"
        wake(s, "answer", f"Dispatch {what}.")


# Portal view


def view(s: Data, revision: int, staff: bool) -> Data:
    def terms(f: Data) -> Data:
        keys = "id about check_at contact_by channel only_if_undelivered state blocked stage missed"
        return {k: f[k] for k in keys.split() if k in f}

    replies = active(s, "answers")
    r = open_request(s)
    result: Data = {
        "revision": revision,
        "offer": next((terms(o) for o in active(s, "offers")), None),
        "follow_ups": [terms(f) for f in active(s, "follow_ups")],
        "texts": bool(s["texts"]),
        "checked_at": s["read_at"] if s.get("unreachable") else s["now"],
        "asked": shown_status(r) if r and raised_by_otto(r) else None,
        "answer": None,
    }
    if "memory" in s:
        keys = ("id", "at", "note", "parcel", "message")
        result["known"] = [{k: i[k] for k in keys} for i in known(s)]
    if replies:
        keys = ("summary", "at", "depot", "start", "end")
        result["answer"] = {k: replies[-1][k] for k in keys if k in replies[-1]}
    if staff:
        result.update(
            request=r
            and {
                **r,
                "escalate_at": (dt(r["due"]) - CHASE).isoformat(),
                "check_wait": unchecked(s, r),
            },
            notes=[{**n, "sequence": sequence_of(s, n["message"])} for n in active(s, "notes")],
            answers=s["answers"],
            history=[terms(f) for f in s["follow_ups"] if f["state"] != "active"],
            reminders=active(s, "reminders"),
            risk=s["risk"] or (DOUBT if unconfirmed(s) else None),
            channel=s["channel"],
        )
        if "depot" in s.get("knowledge", {}):
            k = given(s)
            result["knowledge"] = {"depot": k["depot"], "facts": k["facts"]}
    return result


def sequence_of(s: Data, message: int) -> int:
    row: Any = next((m for m in s["history"] if m["id"] == message), {})
    return row.get("sequence") or -message

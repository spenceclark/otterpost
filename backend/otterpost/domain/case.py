"""What Otto and Dispatch can do to a case, and the guardrails on doing it.

One versioned document per parcel. No model, network or database here. The worker runs
`execute` on a copy while Otto works. The portal runs the same calls again on the live
document, under lock, before anything takes effect.

Every refusal below protects an effect listed in docs/otto.md. None of them reads the
wording of a message.
"""

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError

type Data = dict[str, Any]
LONDON = ZoneInfo("Europe/London")
HORIZON = timedelta(days=14)
RESPONSE = {False: timedelta(minutes=30), True: timedelta(minutes=10)}
CHASE = timedelta(minutes=10)
LEAD = timedelta(minutes=5)
VISIBLE = 40
REMEMBERED = 20  # Things kept about one customer at once.
GIVEN = 5  # Facts about a depot given to him at once.
AWAITING = "awaiting receipt"  # A promise whose text is written and may still not arrive.
dt = datetime.fromisoformat
SHOWN = "%a %d %b %Y %H:%M"


class Refused(ValueError):
    """A guardrail stopped an action. The reason goes back to whoever asked."""


def require(ok: Any, reason: str) -> None:
    if not ok:
        raise Refused(reason)


# Time


def moment(value: str) -> str:
    """Read a London wall-clock time, or an instant with an offset, as UTC."""
    try:
        t = dt(value)
    except TypeError, ValueError:
        try:
            t = datetime.strptime(str(value).strip(), SHOWN)  # As the case shows times.
        except ValueError:
            raise Refused("Write the time as YYYY-MM-DDTHH:MM, London.") from None
    if t.tzinfo:
        return t.astimezone(UTC).replace(second=0, microsecond=0).isoformat()
    # Reject the hour that is skipped or repeated when the clocks change.
    options = {t.replace(tzinfo=LONDON, fold=i).astimezone(UTC) for i in (0, 1)}
    valid = [v for v in options if v.astimezone(LONDON).replace(tzinfo=None) == t]
    require(len(valid) == 1, "The clocks change then. Choose an unambiguous London time.")
    return valid[0].replace(second=0, microsecond=0).isoformat()


def london(value: str | None) -> str | None:
    return dt(value).astimezone(LONDON).strftime(SHOWN) if value else None


def ago(s: Data, value: str) -> str:
    minutes = round((dt(s["now"]) - dt(value)).total_seconds() / 60)
    size = abs(minutes)
    text = (
        f"{size} min" if size < 120 else f"{size // 60} h" if size < 2880 else f"{size // 1440} d"
    )
    return f"{text} ago" if minutes >= 0 else f"in {text}"


# The document


def initial() -> Data:
    return {
        "schema": 1,
        "history": [],
        "follow_ups": [],
        "offers": [],
        "notes": [],
        "requests": [],
        "answers": [],
        "reminders": [],
        "effects": [],
        "reasons": [],
        "cursor": 0,
        "delivered_at": None,
        "turn": 0,
        "texts": None,
        "phone": "simulated",
        "channel": "web",
        "owner": "otto",
        "risk": None,
        "briefing": None,
        "redelivery": None,
    }


def log(s: Data, body: str, source: str = "Otto", *, shared: bool = False, **more: Any) -> Data:
    row = {
        "id": s["history"][-1]["id"] + 1 if s["history"] else 1,
        "at": s["now"],
        "body": body,
        "source": source,
        "shared": shared,
        **more,
    }
    s["history"].append(row)
    return row


def wake(s: Data, kind: str, detail: str, **about: Any) -> None:
    reason = {"kind": kind, "detail": detail, **about}
    if reason not in s["reasons"]:
        s["reasons"].append(reason)


def active(s: Data, key: str) -> list[Data]:
    return [r for r in s[key] if r["state"] == "active"]


def find(s: Data, key: str, number: int, noun: str) -> Data:
    row = next((r for r in active(s, key) if r["id"] == number), None)
    require(row, f"There is no open {noun} {number}.")
    assert row
    return row


def open_request(s: Data) -> Data | None:
    return next(iter(active(s, "requests")), None)


def messages(s: Data) -> list[Data]:
    return [m for m in s["history"] if m["shared"]]


def can_text(s: Data) -> bool:
    return bool(s["can_sms"] and s["texts"]) and not failing(s)


def reply_channel(s: Data) -> str:
    return "sms" if s["channel"] == "sms" and can_text(s) else "web"


def redact(text: str) -> str:
    """Mask phone numbers and email addresses. Nothing here interprets what was said."""
    pieces = []
    start = 0
    while start < len(text):
        end = start + 1
        if text[start].isdecimal() or text[start] in "+(":
            while end < len(text) and (text[end].isdecimal() or text[end] in " ()-+"):
                end += 1
            if sum(c.isdecimal() for c in text[start:end]) >= 9:
                pieces.append("[contact removed]" + (" " if text[end - 1] == " " else ""))
                start = end
                continue
        pieces.append(text[start])
        start += 1
    masked = "".join(pieces)
    if "@" not in masked:
        return masked
    return " ".join("[contact removed]" if "@" in p else p for p in masked.split(" "))


# What Otto can call


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Terms(Args):
    about: str = Field(
        min_length=1,
        max_length=160,
        description="What you will look into. Shown to the customer. An answer you're waiting "
        "for from someone else may not have come by then.",
    )
    check_at: str = Field(
        description="When you will next look at the case. London, YYYY-MM-DDTHH:MM."
    )
    contact_by: str = Field(
        description="The latest time the customer will hear from you, with news or without. "
        "Same format, at or after check_at."
    )
    channel: Literal["web", "sms"] = Field(
        description="web is this website conversation. sms is a text."
    )
    only_if_undelivered: bool = Field(
        default=False,
        description="True means the customer hears nothing if the parcel has been delivered by "
        "then. False means they hear either way.",
    )
    standby_message: str | None = Field(
        default=None,
        max_length=320,
        description="Optional. Your own message, sent for you at contact_by if you can't be reached.",
    )


class LookUp(Args):
    topic: str = Field(description="A topic from the list in this tool's description.")


class EndTexts(Args):
    message: int = Field(description="Id of the customer message that asks for no more texts.")


class Earlier(Args):
    before: int = Field(description="Message id. Returns up to 20 messages before it.")


class Remember(Args):
    note: str = Field(min_length=1)
    message: int = Field(description="Id of the customer message it came from.")
    replaces: int | None = Field(default=None, description="Id of an earlier note this corrects.")


class RememberCustomer(Args):
    note: str = Field(min_length=1, max_length=300)
    message: int = Field(description="Id of the customer message it came from.")
    replaces: int | None = Field(
        default=None, description="Id of something known about this customer that this corrects."
    )


class ForgetAboutCustomer(Args):
    item: int = Field(description="Id of something known about this customer.")
    message: int = Field(description="Id of the customer message that asks for it.")


class Ask(Args):
    title: str = Field(min_length=1, max_length=160, description="A short heading for the queue.")
    details: str = Field(
        min_length=1,
        description="What is wrong, what you already know and what you need from them.",
    )
    urgent: bool = False
    answer_from: str | None = Field(
        default=None,
        description="Only when the answer waits on something that happens at a known time: the "
        "earliest it could be known. Dispatch's time to answer runs from then. Left out, it runs "
        "from now, except that adding something that isn't urgent to an open request keeps its "
        "time. London, YYYY-MM-DDTHH:MM.",
    )


class CloseRequest(Args):
    request: int
    reason: str = Field(min_length=1)


class Agreed(Terms):
    agreed_in_message: int | None = Field(
        default=None,
        description="Id of the website message in which the customer asked for or agreed to texts. "
        "Needed the first time you use sms.",
    )


class Accept(Args):
    offer: int
    message: int = Field(description="Id of the customer message that accepts it.")


class Change(Agreed):
    follow_up: int


class Cancel(Args):
    follow_up: int
    reason: str = Field(min_length=1)


class Remind(Args):
    at: str = Field(description="London, YYYY-MM-DDTHH:MM.")
    note: str = Field(min_length=1, description="What to look at then.")


class AccessCheck(Args):
    reason: str = Field(min_length=1, max_length=1000)


class Book(Args):
    slot: Literal["standard-am", "premium-am"]


class Paid(Args):
    reason: str = Field(
        min_length=1, max_length=1000, description="Why the paid slot, for the approver."
    )


class HandOver(Args):
    reason: str = Field(
        min_length=1,
        description="What has happened and what the person needs to do.",
    )


class Reply(Args):
    # Written first, so the message follows from it. Dispatch can read it with the turn.
    so_far: str = Field(
        min_length=1,
        description="For the case record, not the customer: what has actually happened so far, "
        "who has it now, and what hasn't happened yet.",
    )
    body: str = Field(min_length=1, description="Your message, delivered exactly as written.")
    channel: Literal["web", "sms"] | None = Field(
        default=None, description="Leave out to answer where the customer last wrote."
    )
    keeps_follow_ups: list[int] = Field(
        default_factory=list,
        description="Ids of follow-ups this message fulfils, because it is the update you promised.",
    )


class Quiet(Args):
    reason: str = Field(min_length=1, description="For colleagues. The customer won't see it.")


TOOLS: dict[str, tuple[type[Args], str]] = {
    "look_up": (LookUp, "Read OtterPost's service guide: what the company can and can't do."),
    "read_earlier_messages": (Earlier, "Read older messages that are no longer shown in the case."),
    "remember": (
        Remember,
        "Save something the customer said, in your own words, for yourself and colleagues to use later in the case.",
    ),
    "remember_customer": (
        RememberCustomer,
        (
            "Save something about this customer that will still be true on their other parcels, in your own words. "
            "It comes with every case of theirs. They see it on their page and can delete it, and Dispatch can withdraw it. "
            "It never counts as their agreement to anything. "
            "It isn't for door or gate codes, health details or things that are only true for now."
        ),
    ),
    "forget_about_customer": (
        ForgetAboutCustomer,
        "Delete something known about this customer because they asked. It goes from all their parcels and can't be brought back.",
    ),
    "ask_colleague": (
        Ask,
        (
            "Ask Dispatch to find something out or do something. They read it exactly as you write it. "
            "If a request is already open this is added to it. The answer wakes you. It does not tell the customer anything. "
            "You have then asked Dispatch, not the depot, driver or sender. Only Dispatch can contact those."
        ),
    ),
    "close_request": (
        CloseRequest,
        "Withdraw an open request to Dispatch that is no longer needed.",
    ),
    "offer_follow_up": (
        Terms,
        (
            "Suggest a follow-up the customer hasn't asked for. They see Yes and No buttons with your reply. "
            "Nothing is scheduled until they accept."
        ),
    ),
    "accept_offer": (
        Accept,
        "Schedule the open offer on its exact terms, after the customer accepts it in a message.",
    ),
    "make_follow_up": (
        Agreed,
        "Promise the customer a follow-up. It is saved with your reply, shown to them, and wakes you at check_at.",
    ),
    "change_follow_up": (
        Change,
        "Replace the terms of a promised follow-up. Give the full new terms.",
    ),
    "cancel_follow_up": (Cancel, "Cancel a promised follow-up."),
    "end_texts": (
        EndTexts,
        "Record that the customer no longer wants texts on this case. The website conversation carries on.",
    ),
    "set_reminder": (
        Remind,
        "Wake yourself at a time to look at the case again. Private. Promises nothing.",
    ),
    "request_access_check": (
        AccessCheck,
        (
            "After a failed delivery attempt, have Dispatch confirm with the depot how the driver gets in. "
            "Redelivery slots become available once it is confirmed."
        ),
    ),
    "book_redelivery": (
        Book,
        "Send a redelivery booking to the courier. It is confirmed only when the courier's receipt arrives, which wakes you.",
    ),
    "propose_paid_redelivery": (
        Paid,
        "Ask Dispatch to approve the £5 premium morning slot. Their decision wakes you. Nothing is booked or charged yet.",
    ),
    "hand_over": (
        HandOver,
        "Ask a person in Dispatch to take over the conversation. You stay on it until they do.",
    ),
    "reply": (Reply, "Send the customer a message and finish this turn."),
    "stay_quiet": (Quiet, "Finish this turn without sending anything."),
}
FINAL = {"reply", "stay_quiet"}
MEMORY = {"remember_customer", "forget_about_customer"}


def tools_open(s: Data) -> list[str]:
    """With customer memory switched off the case has no `memory`, and Otto has no tools for it."""
    return [name for name in TOOLS if name not in MEMORY or "memory" in s]


BOOKING = {
    "pending": "Sent to the courier. Not confirmed.",
    "submitting": "Sent to the courier. Not confirmed.",
    "uncertain": "The courier hasn't answered. Dispatch has to check whether it exists.",
    "confirmed": "Confirmed by the courier.",
    "suppressed": "Closed without a booking.",
}


# Follow-ups, offers and consent


def check_terms(s: Data, a: Data) -> Data:
    check, by = moment(a["check_at"]), moment(a["contact_by"])
    require(dt(s["now"]) < dt(check), f"check_at must be later than now, {london(s['now'])}.")
    require(dt(check) <= dt(by), "contact_by can't be earlier than check_at.")
    require(dt(by) <= dt(s["now"]) + HORIZON, "Follow-ups can be at most 14 days ahead.")
    require(
        not (a["only_if_undelivered"] and s["delivered_at"]), "The parcel is already delivered."
    )
    if a["channel"] == "sms":
        require(s["can_sms"], "Texts are unavailable for this customer. Use web.")
        require(
            not a["standby_message"] or len(a["standby_message"]) <= 320,
            "Keep texts under 320 characters.",
        )
    fields = ("about", "channel", "only_if_undelivered", "standby_message")
    return {**{k: a[k] for k in fields}, "check_at": check, "contact_by": by}


def customer_message(s: Data, number: int) -> Data:
    m = next((m for m in s["history"] if m["id"] == number and m.get("inbound")), None)
    require(m, f"Message {number} is not from this customer.")
    assert m
    return m


def consent(s: Data, message: Data | None, basis: str) -> None:
    """Structural only. Whether the words amount to agreement is Otto's judgement."""
    if s["texts"]:
        return
    if message:
        require(
            message["channel"] == "web",
            "Texts can only be started from the website, because a text can't enrol a phone.",
        )
        require(message["id"] > s.get("texts_ended", 0), "Texts were stopped after that message.")
    s["texts"] = {"at": s["now"], "basis": basis, "message": message["id"] if message else None}
    log(s, f"Texts agreed · {basis}", message=s["texts"]["message"])


def end_texts(s: Data, message: int, basis: str) -> None:
    if s["texts"]:
        s["texts"] = None
        s["texts_ended"] = message
        log(s, f"Texts stopped · {basis}", "Customer")
    for o in active(s, "offers"):
        if o["channel"] == "sms":
            o.update(state="withdrawn", ended=s["now"])


def schedule(s: Data, terms: Data, basis: str) -> Data:
    require(
        len(active(s, "follow_ups")) < 3, "Three follow-ups are already open. Change one instead."
    )
    row = {
        **terms,
        "id": len(s["follow_ups"]) + 1,
        "state": "active",
        "basis": basis,
        "created": s["now"],
        "turn": s["turn"],
    }
    s["follow_ups"].append(row)
    log(s, "Follow-up · " + describe(row), follow_up=row["id"])
    if (r := open_request(s)) and answerable(s, r) < dt(row["contact_by"]) < dt(r["due"]):
        r["due"] = row["contact_by"]
        r["revision"] += 1
    return row


def replace_offers(offers: list[Data]) -> Data:
    for o in offers:
        o["state"] = "replaced"
    if not offers:
        return {}
    gone = " and ".join(f"offer {o['id']} ({describe(o)})" for o in offers)
    return {"no_longer_offered": f"This replaces {gone}. The customer can't accept it any more."}


def describe(f: Data) -> str:
    channel = "text" if f["channel"] == "sms" else "website"
    condition = " · only if undelivered" if f["only_if_undelivered"] else ""
    return f"{f['about']} · {channel} by {london(f['contact_by'])}{condition}"


def start_texts(s: Data, a: Data, basis: str) -> None:
    if a["channel"] != "sms" or s["texts"]:
        return
    require(
        a.get("agreed_in_message"),
        "The customer hasn't agreed to texts. Offer it, or give the website message where they agreed.",
    )
    consent(s, customer_message(s, a["agreed_in_message"]), basis)


def end_follow_up(s: Data, f: Data, state: str, note: str, source: str = "Service") -> None:
    f.update(state=state, ended=s["now"], ended_by=source)
    s["reasons"] = [r for r in s["reasons"] if r.get("follow_up") != f["id"]]
    log(s, f"Follow-up {f['id']} {note}", source, follow_up=f["id"])


def keep(s: Data, f: Data, m: Data) -> None:
    """The customer has this message. It is late only if it was written late, however slow the receipt."""
    late = dt(m["accepted_at"]) > dt(f["contact_by"])
    end_follow_up(s, f, "late" if late else "kept", "kept late" if late else "kept", m["source"])
    f.update(receipt=m["id"], ended=m["accepted_at"])


# What is known about the customer, whichever parcel it came from


def known(s: Data) -> list[Data]:
    return active(s["memory"], "items") if "memory" in s else []


def end_memory(s: Data, number: int, state: str, by: str) -> None:
    """Only this customer's items are ever loaded, so no other id can be found here."""
    row = next((i for i in known(s) if i["id"] == number), None)
    require(row, f"Nothing known about this customer has the id {number}.")
    assert row
    row.update(state=state, ended=s["now"], ended_by=by)
    if state != "replaced" and row["parcel"] == s["reference"]:
        s["memory"]["removed"].append(row["message"])


def remember_customer(s: Data, a: Data) -> Data:
    memory = s["memory"]
    customer_message(s, a["message"])
    require(
        a["message"] not in memory["removed"],
        "Something saved from that message was removed by the customer or Dispatch, so nothing "
        "more can be saved from it.",
    )
    if a["replaces"] is not None:
        end_memory(s, a["replaces"], "replaced", "Otto")
    require(
        len(known(s)) < REMEMBERED,
        f"{REMEMBERED} things are already kept about this customer. Replace one instead.",
    )
    memory["last"] += 1
    row = {
        "id": memory["last"],
        "state": "active",
        "at": s["now"],
        "note": a["note"],
        "parcel": s["reference"],
        "message": a["message"],
    }
    memory["items"].append(row)
    return {"saved": row["id"]}


# What Dispatch has approved about the depot that handles this parcel

SEEN = ("number", "fact", "source", "confirmed", "check_at", "disputed")


def given(s: Data) -> Data:
    """The facts a turn starts with. Only the depot selects them, and the newest confirmed go first.

    Built field by field, so nothing else about a fact reaches him.
    """
    k = s["knowledge"]
    if "unavailable" in k:
        return {"unavailable": k["unavailable"]}
    facts = [f for f in k["facts"] if dt(f["check_at"]) > dt(s["now"])]
    facts.sort(key=lambda f: (dt(f["confirmed"]), f["number"]), reverse=True)
    return {
        "depot": k["depot"],
        "facts": [{key: f.get(key) for key in SEEN} for f in facts[:GIVEN]],
        "left_out": k.get("left_out", []) + [f["number"] for f in facts[GIVEN:]],
    }


def set_depot(s: Data, depot: str | None, by: str) -> None:
    require("depot" in s.get("knowledge", {}), "Depots can't be recorded at the moment.")
    require(depot is None or isinstance(depot, str), "Choose a depot from the list.")
    k = s["knowledge"]
    if k["depot"] != depot:
        # The other depot's facts go with it. Saving the case brings in the right ones.
        k.update(depot=depot, by=by, at=s["now"], facts=[])
        log(s, f"Handled by {depot} depot" if depot else "Depot cleared", by)


# Requests to Dispatch


def answerable(s: Data, r: Data) -> datetime:
    """The earliest a colleague could have the answer. Nobody is late before then."""
    return max(dt(s["now"]), dt(r.get("answer_from") or s["now"]))


def ask(
    s: Data,
    title: str,
    details: str,
    urgent: bool,
    by: str,
    *,
    transfer: bool = False,
    answer_from: str | None = None,
) -> Data:
    r = open_request(s)
    entry = {"at": s["now"], "by": by, "body": details}
    pressing = urgent
    # The timing is Otto's to set only while everything on the request is his own question.
    his = by == "Otto" and not transfer
    if r:
        his = his and not r["transfer"] and all(e["by"] == "Otto" for e in r["entries"])
        his = his and not r.get("timed_by_dispatch")
        urgent = urgent or r["urgent"]
    moved = his and answer_from is not None
    if r and his and not moved and not pressing:
        answer_from = r.get("answer_from")
    start = answerable(s, {"answer_from": answer_from})
    due = start + RESPONSE[urgent]
    for f in active(s, "follow_ups"):
        if start < dt(f["contact_by"]) < due:
            due = dt(f["contact_by"])
    if r:
        if not moved:
            start = min(start, answerable(s, r))
            due = min(due, dt(r["due"]))
        elif due - CHASE > dt(s["now"]):
            r.pop("escalated", None)
            r.pop("overdue", None)
        r["entries"].append(entry)
        r["urgent"] = urgent
        r["revision"] += 1
        if transfer:
            r["title"] = title
    else:
        r = {
            "id": len(s["requests"]) + 1,
            "state": "active",
            "title": title,
            "entries": [entry],
            "urgent": urgent,
            "transfer": False,
            "revision": 1,
            "claimant": None,
            "created": s["now"],
        }
        s["requests"].append(r)
    r["due"] = due.isoformat()
    r["answer_from"] = start.isoformat() if start > dt(s["now"]) else None
    if moved or not r["answer_from"]:
        r.pop("hold", None)
    if moved and r["answer_from"] and (told := given(s).get("facts") if "knowledge" in s else None):
        # He may have put it off because of one of these, and any of them can be out of date.
        r["hold"] = {"told": told}
    r["transfer"] = r["transfer"] or transfer
    log(s, f"{title} · {details}", by, request=r["id"])
    return r


def unchecked(s: Data, r: Data) -> bool:
    """Held back by Otto, who had facts about the depot, and no dispatcher has agreed to the wait."""
    hold = r.get("hold")
    return bool(hold and not hold.get("by") and dt(r["answer_from"]) > dt(s["now"]))


def agree_to_wait(s: Data, r: Data, wait: bool, name: str) -> None:
    require(unchecked(s, r), "Nobody needs to decide on that wait any more.")
    until = london(r["answer_from"])
    if wait:
        r["hold"].update(by=name, at=s["now"])
        log(s, f"Agreed it waits until {until} · {r['title']}", name, request=r["id"])
        return
    # A dispatcher knows better, so Otto can't put this one off again. He sees it on his next turn.
    told = [f["number"] for f in r.pop("hold")["told"]]
    r["called_off"] = {"at": s["now"], "until": r["answer_from"], "told": told}
    r.update(answer_from=None, timed_by_dispatch=True)
    due = dt(s["now"]) + RESPONSE[r["urgent"]]
    for f in active(s, "follow_ups"):
        if dt(s["now"]) < dt(f["contact_by"]) < due:
            due = dt(f["contact_by"])
    r["due"] = due.isoformat()
    r.pop("escalated", None)
    r.pop("overdue", None)
    log(s, f"No need to wait until {until} · {r['title']}", name, request=r["id"])


def called_off(s: Data) -> Data | None:
    """Set once Dispatch has said that the open request needn't wait."""
    return (open_request(s) or {}).get("called_off")


def called_off_view(s: Data) -> Data:
    """What they said, and no more. They haven't said why, or that any fact is wrong."""
    c = called_off(s)
    if not c:
        return {}
    return {
        "wait_called_off": f"You asked for this to wait until {london(c['until'])}. At {london(c['at'])} "
        "Dispatch said it doesn't have to wait and can be looked at now."
    }


def doubted_wait(s: Data, f: Data) -> Data | None:
    """The last wait Dispatch called off, on this case, that Otto chose after being told this fact.

    It stays with the fact once the request is answered, until somebody confirms the fact again.
    """
    for r in reversed(s["requests"]):
        c = r.get("called_off")
        if c and f["number"] in c.get("told", []) and dt(f["confirmed"]) <= dt(c["at"]):
            return c
    return None


def doubted_wait_view(s: Data, f: Data) -> Data:
    """What happened, and no more. They may have had a reason that has nothing to do with the fact."""
    c = doubted_wait(s, f)
    if not c:
        return {}
    return {
        "wait_called_off": "You had been told this when you asked Dispatch to wait until "
        f"{london(c['until'])}. At {london(c['at'])} they were shown it beside that request, and said the "
        "request doesn't have to wait. They didn't say then whether this still holds."
    }


def progress(s: Data, r: Data) -> str:
    if s.get("unreachable"):
        return "Saved, but Dispatch can't open it until Logistics is back. Nothing in it has been done."
    if r.get("attempted"):
        return f"A colleague tried at {london(r['attempted'])} and has no answer yet."
    if r["claimant"]:
        return "A colleague in Dispatch has picked it up. No answer yet."
    return (
        "Nobody in Dispatch has picked this request up yet. So far you have only asked: nothing in "
        "it has been done, recorded or passed on to a depot, driver or sender."
    )


def answer_time(s: Data, r: Data) -> Data:
    """Dispatch can't aim for a time while they can't see the request."""
    return {} if s.get("unreachable") else {"dispatch_aims_to_answer_by": london(r["due"])}


def raised_by_otto(r: Data) -> bool:
    return any(e["by"] == "Otto" for e in r["entries"])


def shown_status(r: Data) -> str:
    """What the customer's page says about a request Otto made for them."""
    if r.get("attempted"):
        return "Request to Dispatch · tried, no answer yet"
    if r["claimant"]:
        return "Request to Dispatch · someone is working on it"
    return "Request to Dispatch · waiting for someone to open it"


# Messages


def send(s: Data, channel: str, body: str, source: str, keeps: list[Data], **more: Any) -> Data:
    """Deliver one authored message exactly as written, and settle the promises it keeps.

    A real text can still fail, so a promise it keeps waits for the receipt.
    """
    require(body.strip(), "Write a message.")
    require(
        channel == "web" or not failing(s),
        "The last two texts didn't reach the phone. Use the website instead.",
    )
    require(
        channel == "web" or can_text(s), "The customer hasn't agreed to texts, or has stopped them."
    )
    require(channel == "web" or len(body) <= 480, "Keep texts under 480 characters.")
    if channel == "sms" and s.get("phone", "simulated") != "simulated":
        more["text"] = {"id": str(uuid4()), "status": "waiting"}
    row = log(
        s,
        body,
        source,
        shared=True,
        channel=channel,
        accepted_at=s["now"],
        keeps=[f["id"] for f in keeps],
        **more,
    )
    for f in keeps:
        if row.get("text"):
            f["receipt"] = row["id"]
            end_follow_up(s, f, AWAITING, "answered by text · waiting for its receipt", source)
        else:
            keep(s, f, row)
    s["channel"] = channel
    return row


def failing(s: Data) -> bool:
    """Two real texts in a row never arrived, and the phone hasn't been heard from since."""
    recent: list[str] = []
    for m in s["history"]:
        if m.get("inbound") and m.get("channel") == "sms":
            recent = []
        elif m.get("text"):
            recent.append(m["text"]["status"])
    return len(recent) > 1 and recent[-2:] == ["failed", "failed"]


def execute(s: Data, name: str, args: Data) -> Data:
    """Run one tool against the document. Raises Refused with a reason Otto can act on."""
    require(name in tools_open(s), f"There is no tool called {name}.")
    require(not s.get("finished"), "This turn is already finished.")
    require(s["owner"] == "otto", "Dispatch has taken over this case.")
    try:
        a = TOOLS[name][0].model_validate(args).model_dump()
    except ValidationError as exc:
        raise Refused(
            "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        ) from None
    match name:
        case "read_earlier_messages":
            older = [m for m in messages(s) if m["id"] < a["before"]][-20:]
            return {"messages": [message_view(m) for m in older]}
        case "remember":
            customer_message(s, a["message"])
            if a["replaces"] is not None:
                find(s, "notes", a["replaces"], "note")["state"] = "replaced"
            row = {
                "id": len(s["notes"]) + 1,
                "state": "active",
                "at": s["now"],
                "note": a["note"],
                "message": a["message"],
            }
            s["notes"].append(row)
            return {"saved_note": row["id"]}
        case "remember_customer":
            return remember_customer(s, a)
        case "forget_about_customer":
            customer_message(s, a["message"])
            end_memory(s, a["item"], "deleted", "Otto")
            log(s, "Deleted something known about the customer, who asked", message=a["message"])
            return {
                "deleted": a["item"],
                "not_deleted": "Only this item went. The conversations, your notes on each parcel, "
                "follow-ups, and requests to Dispatch keep whatever they say about it.",
            }
        case "ask_colleague":
            joined = open_request(s)
            possible = moment(a["answer_from"]) if a["answer_from"] else None
            require(
                not possible or dt(possible) <= dt(s["now"]) + HORIZON,
                "answer_from can be at most 14 days ahead.",
            )
            r = ask(s, a["title"], a["details"], a["urgent"], "Otto", answer_from=possible)
            return {
                "request": r["id"],
                "result": "Added to the open request." if joined else "Added to Dispatch's queue.",
                "progress": progress(s, r),
                "customer_sees": shown_status(r),
                **answer_time(s, r),
            }
        case "close_request":
            r = find(s, "requests", a["request"], "request")
            r.update(state="withdrawn", ended=s["now"], revision=r["revision"] + 1)
            log(s, "Request withdrawn · " + a["reason"], request=r["id"])
            return {"closed_request": r["id"]}
        case "offer_follow_up":
            terms = check_terms(s, a)
            replaced = replace_offers(active(s, "offers"))
            row = {
                **terms,
                "id": len(s["offers"]) + 1,
                "state": "active",
                "expires": min(
                    dt(terms["check_at"]), dt(s["now"]) + timedelta(hours=2)
                ).isoformat(),
            }
            s["offers"].append(row)
            log(s, "Offered · " + describe(row), offer=row["id"])
            result = "Offered with your reply. Not scheduled yet."
            return {"offer": row["id"], "result": result, **replaced}
        case "accept_offer":
            offer = find(s, "offers", a["offer"], "offer")
            m = customer_message(s, a["message"])
            require(m["id"] > offer.get("sent", 0) > 0, "That message came before the offer.")
            f = accept(s, offer, m, f"message {m['id']}")
            return {"follow_up": f["id"], "scheduled": describe(f)}
        case "make_follow_up":
            terms = check_terms(s, a)
            start_texts(s, a, f"message {a['agreed_in_message']}")
            f = schedule(s, terms, "Otto")
            # An offer going out with this reply stands. An older one may be what he is now promising.
            replaced = replace_offers([o for o in active(s, "offers") if "sent" in o])
            return {"follow_up": f["id"], "scheduled": describe(f), **replaced}
        case "change_follow_up":
            f = find(s, "follow_ups", a["follow_up"], "follow-up")
            terms = check_terms(s, a)
            start_texts(s, a, f"message {a['agreed_in_message']}")
            overdue = dt(s["now"]) > dt(f["contact_by"])
            end_follow_up(s, f, "late" if overdue else "changed", "changed", "Otto")
            new = schedule(s, terms, f"follow-up {f['id']}")
            s["untold"] = "changed"
            return {"follow_up": new["id"], "scheduled": describe(new)}
        case "cancel_follow_up":
            f = find(s, "follow_ups", a["follow_up"], "follow-up")
            end_follow_up(s, f, "cancelled", "cancelled · " + a["reason"], "Otto")
            s["untold"] = "cancelled"
            return {"cancelled_follow_up": f["id"]}
        case "end_texts":
            message = customer_message(s, a["message"])
            require(s["texts"], "Texts are already off for this case.")
            for f in active(s, "follow_ups"):
                require(
                    f["channel"] != "sms",
                    f"Follow-up {f['id']} still goes by text. Change or cancel it first.",
                )
            end_texts(s, message["id"], "Customer asked")
            return {"texts": "Off for this case."}
        case "set_reminder":
            at = moment(a["at"])
            require(
                dt(s["now"]) < dt(at) <= dt(s["now"]) + HORIZON,
                f"Choose a time after now, {london(s['now'])}, and within 14 days.",
            )
            require(len(active(s, "reminders")) < 5, "Five reminders are already set.")
            s["reminders"].append(
                {"id": len(s["reminders"]) + 1, "state": "active", "at": at, "note": a["note"]}
            )
            log(s, f"Reminder · {london(at)} · {a['note']}")
            return {"reminder_at": london(at)}
        case "request_access_check" | "book_redelivery" | "propose_paid_redelivery":
            return redeliver(s, name, a)
        case "hand_over":
            r = ask(s, "Take over this conversation", a["reason"], True, "Otto", transfer=True)
            return {
                "request": r["id"],
                "result": "Added to Dispatch's queue. You stay on the conversation until they take over.",
                "progress": progress(s, r),
                "customer_sees": shown_status(r),
                **answer_time(s, r),
            }
        case "reply":
            channel = a["channel"] or reply_channel(s)
            # A garbled call can put the channel where the message belongs.
            require(
                a["body"].strip().lower() not in ("web", "sms", "text"),
                "The body is only the name of a channel. Write the message itself.",
            )
            keeps = []
            for number in dict.fromkeys(a["keeps_follow_ups"]):
                f = find(s, "follow_ups", number, "follow-up")
                require(
                    f["turn"] != s["turn"],
                    f"Follow-up {number} is new. This message can't also keep it.",
                )
                require(
                    f["channel"] == channel, f"Follow-up {number} was promised by {f['channel']}."
                )
                keeps.append(f)
            row = send(s, channel, a["body"], "Otto", keeps)
            for offer in active(s, "offers"):
                offer.setdefault("sent", row["id"])
            s.pop("untold", None)
            s["finished"] = True
            return {"sent": True}
        case "stay_quiet":
            require(
                not s.get("untold"),
                f"You {s.get('untold')} a follow-up the customer was told to expect. Tell them.",
            )
            for f in active(s, "follow_ups"):
                require(
                    f.get("blocked") or dt(s["now"]) < dt(f["contact_by"]),
                    f"Follow-up {f['id']} is due to the customer now.",
                )
            log(s, "No message · " + a["reason"])
            s["finished"] = True
            return {"finished": True}
    raise Refused(f"There is no tool called {name}.")


def accept(s: Data, offer: Data, message: Data | None, basis: str) -> Data:
    require(dt(s["now"]) < dt(offer["expires"]), "That offer has expired.")
    require(offer["channel"] == "web" or s["can_sms"], "Texts are unavailable for this customer.")
    if offer["channel"] == "sms":
        consent(s, message, basis)
    fields = (
        "about",
        "channel",
        "only_if_undelivered",
        "standby_message",
        "check_at",
        "contact_by",
    )
    f = schedule(s, {k: offer[k] for k in fields}, f"offer {offer['id']}, {basis}")
    offer.update(state="accepted", ended=s["now"], follow_up=f["id"])
    return f


def redeliver(s: Data, name: str, a: Data) -> Data:
    r = s["redelivery"] or {}
    require(not s["delivered_at"], "The parcel has been delivered.")
    require(
        not s.get("unreachable"),
        "Logistics can't be reached, so nothing can be booked or checked there. Nothing was sent.",
    )
    require(
        name != "request_access_check" or not checking_access(s),
        "An access check is already under way, so none of this was passed on. "
        "Dispatch can still be told new details with ask_colleague.",
    )
    require(
        not pending_effect(s), "Another redelivery step is still being sent. Its result wakes you."
    )
    effect: Data = {"id": str(uuid4()), "state": "pending", "at": s["now"]}
    if name == "request_access_check":
        require(r.get("can_check_access"), "No access check is needed or possible right now.")
        effect.update(action="assist", about="Access check")
        note = "Asked Dispatch to confirm access with the depot."
    elif name == "propose_paid_redelivery":
        require(r.get("slots"), "No redelivery slot is available. Access must be confirmed first.")
        effect.update(action="premium", slot="premium-am", about="Paid redelivery proposal")
        note = "Sent to Dispatch for approval. Nothing is booked or charged."
    else:
        paid = a["slot"] == "premium-am"
        require(
            not paid or r.get("paid_approved"), "The paid slot needs Dispatch's approval first."
        )
        require(paid or a["slot"] in r.get("slots", []), "That slot is not available.")
        effect.update(action="book", slot=a["slot"], about="Redelivery booking")
        note = "Sent to the courier. Not confirmed yet."
    s["effects"].append(effect)
    log(s, f"{effect['about']} · {a.get('reason') or a.get('slot')}")
    return {"result": note}


def checking_access(s: Data) -> bool:
    e = pending_effect(s)
    return bool((s["redelivery"] or {}).get("access_check") or (e and e["action"] == "assist"))


def pending_effect(s: Data) -> Data | None:
    return next((e for e in s["effects"] if e["state"] == "pending"), None)


def replay(s: Data, calls: list[Data]) -> None:
    """Commit a finished turn. Any refusal discards all of it."""
    require(0 < len(calls) <= 24, "Unexpected number of actions.")
    s["turn"] += 1
    for call in calls:
        execute(s, call["name"], call["args"])
    require(s.pop("finished", False), "The turn did not finish.")
    s.pop("untold", None)
    s["reasons"] = []
    s["briefing"] = None
    s["risk"] = None


# What Otto sees


NOT_SENT = {
    "failed": "This text did not reach the phone.",
    "stopped": "This text was not sent, because texts were stopped first.",
}


def message_view(m: Data) -> Data:
    status = (m.get("text") or {}).get("status")
    return {
        "id": m["id"],
        "from": "customer" if m.get("inbound") else "you" if m["source"] == "Otto" else m["source"],
        "at": london(m["at"]),
        "by": "text" if m.get("channel") == "sms" else "website",
        "text": redact(m["body"]),
        **({"delivery": NOT_SENT[status]} if status in NOT_SENT else {}),
    }


def follow_up_view(f: Data) -> Data:
    row = {
        "id": f["id"],
        "about": f["about"],
        "check_at": london(f["check_at"]),
        "contact_by": london(f["contact_by"]),
        "channel": f["channel"],
        "only_if_undelivered": f["only_if_undelivered"],
    }
    if f.get("blocked"):
        row["problem"] = "Texts are off for this customer, so this can't be sent by text."
    return row


ENDED = {
    "kept": "you were in touch as promised",
    "late": "not until after the time you promised",
    AWAITING: "you wrote the text you promised, and no delivery receipt has come back yet",
    "not needed": "it was only if undelivered, and the courier recorded delivery first",
    "standby sent": "you couldn't write in time, so your standby message was sent",
    "missed": "you couldn't write in time, so the customer got an automatic message",
}


def ended_view(f: Data) -> Data:
    """A promise that is over. Without it he can't see what the customer was told to expect."""
    by = "the customer" if f.get("ended_by") == "Customer" else "you"
    return {
        "id": f["id"],
        "terms_the_customer_saw": describe(f),
        "ended": london(f["ended"]),
        "how": ENDED.get(f["state"], f"cancelled by {by}"),
    }


def known_view(s: Data, i: Data) -> Data:
    here = i["parcel"] == s["reference"]
    return {
        "id": i["id"],
        "note": redact(i["note"]),
        "saved": f"{london(i['at'])} ({ago(s, i['at'])})",
        "from": f"message {i['message']} on this parcel" if here else f"their parcel {i['parcel']}",
    }


def depot_view(s: Data) -> Data:
    """Data in the case, like a colleague's answer. With no fact to give there is no block."""
    k = given(s) if "knowledge" in s else {}
    if not k.get("facts"):
        return {}
    return {
        "about_the_depot": {
            "depot_handling_this_parcel": k["depot"],
            "facts_approved_by_dispatch": [
                {
                    "fact": redact(f["fact"]),
                    "said_by": redact(f["source"]),
                    "last_confirmed": f"{london(f['confirmed'])} ({ago(s, f['confirmed'])})",
                    **(
                        {
                            "disputed": f"An answer Dispatch gave at {london(f['disputed'])} disagrees "
                            "with this. Nobody has decided yet which is right."
                        }
                        if f["disputed"]
                        else {}
                    ),
                    **doubted_wait_view(s, f),
                }
                for f in k["facts"]
            ],
        }
    }


OUTAGE = (
    "Logistics is the system that holds tracking and bookings. It has been out of reach since {}, and "
    "nobody knows yet when it will be back. The parcel details below are the last ones read. Anything "
    "since then can't be seen, including a delivery. Nothing can be booked, and Dispatch can't open "
    "requests or their own screens until it is back. If you write to the customer before then, you "
    "will be woken when it returns."
)


def brief(s: Data, internal_notes: list[str] | None = None) -> Data:
    """Everything Otto needs, from an allowlist. Staff-only text never enters this view."""
    shown = messages(s)
    r = open_request(s)
    parcel: Data = {
        "reference": s.get("reference"),
        "status": s["scan_status"].replace("_", " "),
        "last_scan": f"{london(s['scan_at'])} ({ago(s, s['scan_at'])})" if s["scan_at"] else None,
    }
    if s["delivered_at"]:
        parcel["courier_recorded_delivery_at"] = london(s["delivered_at"])
    else:
        parcel["courier_estimate"] = f"{london(s['eta'])} ({ago(s, s['eta'])}" + (
            ", passed)" if dt(s["eta"]) <= dt(s["now"]) else ")"
        )
    gone = s.get("unreachable")
    if gone:
        parcel["warning"] = f"Last read at {london(s.get('read_at'))}. It can't be refreshed now."
    elif s["tracking_uncertain"]:
        parcel["warning"] = "Courier scans conflict. The status is unverified."
    elif s.get("tracking_stale") and not s["delivered_at"]:
        parcel["warning"] = "Tracking hasn't refreshed. There may be a newer scan."
    red = s["redelivery"]
    if red and (red.get("needed") or red.get("booking")):
        parcel["redelivery"] = {
            **{k: v for k, v in red.items() if k not in ("needed", "paid_approved")},
            "booking": BOOKING.get(red.get("booking") or "", red.get("booking")),
            "access_confirmed": redact(red.get("access_confirmed") or "") or None,
        }
    return {
        "now": london(s["now"]) + " (London)",  # type: ignore[operator]
        "why_you_are_awake": [x["detail"] for x in s["reasons"]],
        **({"logistics_out_of_reach": OUTAGE.format(london(gone["since"]))} if gone else {}),
        "parcel": parcel,
        "conversation": [message_view(m) for m in shown[-VISIBLE:]],
        "earlier_messages_not_shown": max(0, len(shown) - VISIBLE),
        "notes": [
            {"id": n["id"], "note": redact(n["note"]), "from_message": n["message"]}
            for n in active(s, "notes")
        ],
        **(
            {"known_about_this_customer": [known_view(s, i) for i in known(s)]}
            if "memory" in s
            else {}
        ),
        "follow_ups_promised": [follow_up_view(f) for f in active(s, "follow_ups")],
        # A changed promise lives on as the one that replaced it.
        "follow_ups_ended": [
            ended_view(f)
            for f in s["follow_ups"]
            if f.get("ended") and f["state"] not in ("active", "changed")
        ][-3:],
        "offer_waiting_for_an_answer": next((follow_up_view(o) for o in active(s, "offers")), None),
        "texts": "Agreed. You can text this customer."
        if can_text(s)
        else "Unavailable. The customer has stopped texts or has no phone enrolled."
        if not s["can_sms"]
        else "The last two texts didn't reach the phone, so use the website."
        if failing(s)
        else "Possible, but the customer has not agreed to them.",
        "request_to_dispatch": r
        and {
            "id": r["id"],
            "title": redact(r["title"]),
            "entries": [
                {"by": e["by"], "at": london(e["at"]), "text": redact(e["body"])}
                for e in r["entries"]
            ],
            "progress": progress(s, r),
            **({"customer_sees": shown_status(r)} if raised_by_otto(r) else {}),
            **({"answer_possible_from": london(r["answer_from"])} if r.get("answer_from") else {}),
            **called_off_view(s),
            **answer_time(s, r),
        },
        "answers_from_colleagues": [
            {
                "at": f"{london(f['at'])} ({ago(s, f['at'])})",
                "source": redact(f["depot"]),
                "answer": redact(f["summary"]),
                **(
                    {"estimated_delivery_window": f"{london(f['start'])} to {london(f['end'])}"}
                    if f.get("start")
                    else {}
                ),
                **({"they_expect_more_at": london(f["review"])} if f.get("review") else {}),
            }
            for f in active(s, "answers")[-5:]
        ],
        **depot_view(s),
        "your_reminders": [
            {"at": london(x["at"]), "note": x["note"]} for x in active(s, "reminders")
        ],
        **({"handback_note_from_dispatch": redact(s["briefing"])} if s["briefing"] else {}),
        **(
            {"internal_notes_not_for_the_customer": [redact(n) for n in internal_notes]}
            if internal_notes
            else {}
        ),
    }


UNSEEN = ("private", "actor", "handled_by", "just_this_case")  # Parts of an answer kept from him.


def projection(s: Data) -> Data:
    """The document the worker simulates on. Drop every private or identifying field."""
    view = {k: v for k, v in s.items() if k not in ("history", "requests", "answers", "effects")}
    view["history"] = [
        {k: v for k, v in m.items() if k != "receipt"} | {"body": redact(m["body"])}
        for m in s["history"]
        if m["shared"]
    ]
    view["requests"] = [
        {k: v for k, v in r.items() if k not in ("actor", "hold")} for r in s["requests"]
    ]
    view["answers"] = [{k: v for k, v in f.items() if k not in UNSEEN} for f in s["answers"]]
    view["effects"] = [{"id": "", "state": e["state"]} for e in s["effects"]]
    if "memory" in s:
        view["memory"] = {
            "last": s["memory"]["last"],
            "removed": s["memory"]["removed"],
            "items": [{**i, "note": redact(i["note"])} for i in known(s)],
        }
    if "knowledge" in s:
        view["knowledge"] = given(s)
    return view

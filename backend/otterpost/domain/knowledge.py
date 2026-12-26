"""How a depot works: what people can do to a fact.

A fact is one wording. Changing the words makes another fact, so what was approved never changes.
Which facts reach Otto is in case.py. No model, network or database here.
"""

import re
from collections.abc import Collection
from datetime import timedelta
from typing import Any

from otterpost.domain.case import Data, dt, moment, require

AHEAD = timedelta(days=90)  # The furthest a fact can go without a person looking at it again.


def leaves_customers_out(text: str, cases: list[Data], sources: Collection[Any]) -> None:
    """A fact reaches other customers' cases. Names and references are checked against what is
    stored. A person still has to read it, because nothing here can tell what a sentence reveals."""
    words = set(re.findall(r"[\w'-]+", text.lower()))
    for c in cases:
        name = c["customer_name"].lower()
        named = c["reference"].lower() in text.lower() or name in text.lower()
        if c["reference"] in sources:
            named = named or bool(words & {w for w in name.split() if len(w) > 1})
        require(not named, "Leave customers and their parcels out of it.")


def find(facts: list[Data], number: Any, state: str, now_says: str) -> Data:
    row = next((f for f in facts if f["number"] == number), None)
    require(row and row["state"] == state, now_says)
    assert row
    return row


def next_check(b: Data, now: str) -> str:
    at = moment(b["check_at"])
    require(
        dt(now) < dt(at) <= dt(now) + AHEAD, "Choose a date to check it again in the next 90 days."
    )
    return at


def add(
    facts: list[Data],
    b: Data,
    cases: list[Data],
    now: str,
    name: str,
    sources: Collection[Any] = (),
    **more: Any,
) -> Data:
    fact, source = (" ".join(str(b.get(k) or "").split()) for k in ("fact", "source"))
    require(
        0 < len(fact) <= 300 and 0 < len(source) <= 60,
        "Say what is true, in up to 300 characters, and who said so.",
    )
    leaves_customers_out(
        f"{fact} {source} {more.get('question') or ''}", cases, sources or [more.get("reference")]
    )
    row = {
        "number": max((f["number"] for f in facts), default=0) + 1,
        "request_id": b["request_id"],
        "fact": fact,
        "source": source,
        "reference": None,
        "answer": None,
        "replaces": None,
        "state": "draft",
        "first_seen": now,
        "confirmed": now,
        "check_at": None,
        "written_by": name,
        "written": now,
        "approved_by": None,
        "approved": None,
        "ended_by": None,
        "ended": None,
        "question": None,  # What the review couldn't tell, for whoever decides.
        **more,
    }
    facts.append(row)
    return row


def end(row: Data, state: str, now: str, name: str) -> None:
    row.update(state=state, ended=now, ended_by=name)


def command(facts: list[Data], b: Data, cases: list[Data], now: str, name: str) -> Data:
    """One press on the Knowledge screen. Every decision names the exact wording it is about."""
    number = b.get("number")
    changed = "That wording has changed or been decided already. Look at the latest one."
    match b.get("operation"):
        case "write":
            more: Data = {"depot": b["depot"]}
            if b.get("answer") is not None:
                answers: list[Data] = next(
                    (c["answers"] or [] for c in cases if c["reference"] == b.get("reference")), []
                )
                said = next((a for a in answers if a["id"] == b["answer"]), None)
                require(said and said["state"] == "active", "That answer has been corrected.")
                assert said
                more.update(reference=b["reference"], answer=said["id"])
                more.update(first_seen=said["at"], confirmed=said["at"])
            return add(facts, b, cases, now, name, **more)
        case "edit":
            old = next((f for f in facts if f["number"] == number), None)
            require(old and old["state"] in ("draft", "approved"), changed)
            assert old
            if old["state"] == "approved":
                # What is true now rests on whoever says so today, not on the answer behind the old
                # words. The old ones stay in use until these are approved.
                return add(facts, b, cases, now, name, depot=old["depot"], replaces=number)
            keep = ("depot", "reference", "answer", "first_seen", "confirmed", "replaces")
            row = add(facts, b, cases, now, name, **{k: old[k] for k in keep})
            end(old, "replaced", now, name)
            return row
        case "approve":
            row = find(facts, number, "draft", changed)
            check = next_check(b, now)
            old = next((f for f in facts if f["number"] == row["replaces"]), None)
            require(not old or old["state"] != "replaced", changed)
            row.update(state="approved", approved=now, approved_by=name, check_at=check)
            if old and old["state"] == "approved":
                end(old, "replaced", now, name)
        case "reject":
            row = find(facts, number, "draft", changed)
            end(row, "rejected", now, name)
        case "withdraw":
            row = find(facts, number, "approved", changed)
            end(row, "withdrawn", now, name)
        case "confirm":
            row = find(facts, number, "approved", changed)
            row.update(confirmed=now, check_at=next_check(b, now))
        case _:
            require(False, "Unknown action.")
            raise AssertionError
    return row

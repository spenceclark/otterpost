"""The overnight review: which answers it reads, and what its findings may become.

It drafts facts and records evidence. Only a person can approve, replace or withdraw one, and that
is in knowledge.py. No model, network or database here.
"""

from datetime import UTC, time, timedelta
from typing import Any
from uuid import uuid4

from otterpost.domain.case import LONDON, Data, Refused, dt, london, redact, require
from otterpost.domain.knowledge import add

AT = time(2, 15)  # London. The clocks never skip or repeat this one.
BATCH = 30  # Answers read in one model call. A run goes on until none are left.
SHOWN = {
    "approved": "in use",
    "draft": "waiting for a decision",
    "rejected": "rejected",
    "withdrawn": "withdrawn",
}
PAST = 20  # Rejected and withdrawn facts shown for one depot, newest first.
NAME = "Overnight review"


def latest_night(now: str) -> str:
    """The last time a review fell due."""
    local = dt(now).astimezone(LONDON)
    due = local.replace(hour=AT.hour, minute=AT.minute, second=0, microsecond=0)
    if due > local:
        due -= timedelta(days=1)
    return due.astimezone(UTC).isoformat()


def next_night(now: str) -> str:
    due = dt(latest_night(now)).astimezone(LONDON) + timedelta(days=1)
    return due.astimezone(UTC).isoformat()


def unread(
    cases: list[Data], depots: dict[str, str | None], done: set[tuple[str, int]]
) -> tuple[list[Data], int]:
    """Answers nobody has looked at for facts yet, oldest first, and how many have no depot.

    `done` is every answer already read, or already behind a fact that a person wrote.
    Built field by field, so nothing private can come along.
    """
    rows, homeless = [], 0
    for c in cases:
        for a in c["answers"] or []:
            if a["state"] != "active" or a.get("just_this_case"):
                continue
            if (c["reference"], a["id"]) in done:
                continue
            depot = a.get("handled_by") or depots.get(c["reference"])
            if not depot:
                homeless += 1  # Still unread. It counts once somebody says which depot.
                continue
            rows.append(
                {
                    "reference": c["reference"],
                    "answer": a["id"],
                    "depot": depot,
                    "source": a["depot"],
                    "at": a["at"],
                    "words": a["summary"],
                }
            )
    rows.sort(key=lambda r: (dt(r["at"]), r["reference"], r["answer"]))
    return rows, homeless


def on_record(facts: list[Data], depot: str) -> list[Data]:
    kept = [f for f in facts if f["depot"] == depot and f["state"] in SHOWN]
    now = [f for f in kept if f["state"] in ("approved", "draft")]
    past = [f for f in kept if f["state"] not in ("approved", "draft")]
    return now + past[-PAST:]


def material(answers: list[Data], facts: list[Data]) -> list[Data]:
    """All the model is given: each depot's answers, and what is already on record for it."""
    ids = {id(a): f"A{n}" for n, a in enumerate(answers, 1)}
    return [
        {
            "depot": depot,
            "on_record": [
                {
                    "number": f["number"],
                    "status": SHOWN[f["state"]],
                    "fact": f["fact"],
                    "last_confirmed": london(f["confirmed"]),
                }
                for f in on_record(facts, depot)
            ],
            "answers": [
                {
                    "id": ids[id(a)],
                    "given": london(a["at"]),
                    "who_said_it": redact(a["source"]),
                    "answer": redact(a["words"]),
                }
                for a in answers
                if a["depot"] == depot
            ],
        }
        for depot in dict.fromkeys(a["depot"] for a in answers)
    ]


def same(a: str, b: str) -> bool:
    return " ".join(a.lower().split()).rstrip(".") == " ".join(b.lower().split()).rstrip(".")


def place(facts: list[Data], finding: Data, given: list[Data], cases: list[Data], now: str) -> Data:
    """Turn one finding into a draft, or into evidence beside a fact that is already there."""
    ids = {f"A{n}": a for n, a in enumerate(given, 1)}
    named = list(dict.fromkeys(finding["sources"]))
    require(named and all(i in ids for i in named), "It cited an answer it wasn't given.")
    sources = sorted((ids[i] for i in named), key=lambda a: dt(a["at"]))
    depot = sources[0]["depot"]
    require(all(a["depot"] == depot for a in sources), "It mixed answers about two depots.")
    kind, words = finding["kind"], (finding.get("fact") or "").strip()
    question = " ".join((finding.get("question") or "").split()) or None
    require(len(question or "") <= 300, "Its question was too long.")
    known = on_record(facts, depot)
    old = next((f for f in known if f["number"] == finding.get("fact_number")), None)
    if kind == "new":
        require(words, "It didn't say what is true.")
        old = next((f for f in known if same(f["fact"], words)), None)
        kind = "supports" if old else kind
    else:
        require(old, "It named a fact that isn't on record for that depot.")
    if old and kind == "contradicts" and old["state"] not in ("approved", "draft"):
        require(words, "It didn't say what is true.")
        old, kind = None, "new"  # Nobody is relying on the old one.

    evidence = [{"reference": a["reference"], "answer": a["answer"]} for a in sources]
    result: Data = {"kind": kind, "number": old and old["number"], "draft": None, "from": evidence}
    if old and kind == "supports" and old["state"] in ("approved", "draft"):
        if not question:
            # When it was last heard, which Otto is told. When to check it again stays as a person set it.
            old["confirmed"] = max(old["confirmed"], sources[-1]["at"], key=dt)
        return result
    if old and kind == "supports":
        # Said again since somebody turned it down. That is new evidence, so they decide again.
        result["kind"], words = "again", words or old["fact"]
    if not words:
        return result  # The old one is wrong, and nobody has said what is true instead.
    replaces = old["number"] if old and kind == "contradicts" else None
    if old and replaces and old["state"] == "draft":
        # Two drafts can disagree. Each replaces whatever is in use, and a person picks one.
        replaces = old["replaces"]
    row = add(
        facts,
        {"request_id": str(uuid4()), "fact": words, "source": sources[-1]["source"]},
        cases,
        now,
        NAME,
        sources=[a["reference"] for a in sources],
        depot=depot,
        replaces=replaces,
        question=question,
        **evidence[0],
        first_seen=sources[0]["at"],
        confirmed=sources[-1]["at"],
    )
    result["draft"] = row["number"]
    return result


def file(
    facts: list[Data], findings: list[Data], given: list[Data], cases: list[Data], now: str
) -> tuple[list[Data], list[Data]]:
    """Everything that can be kept, and why anything else was left out."""
    kept: list[Data] = []
    left_out: list[Data] = []
    ids = {f"A{n}": a for n, a in enumerate(given, 1)}
    for finding in findings:
        try:
            kept.append(place(facts, finding, given, cases, now))
        except Refused as exc:
            cited: list[Any] = [ids[i] for i in finding["sources"] if i in ids]
            left_out.append(
                {
                    "why": str(exc),
                    "from": [{k: a[k] for k in ("reference", "answer")} for a in cited],
                }
            )
    return kept, left_out

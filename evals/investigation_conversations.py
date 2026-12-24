"""Opt-in live conversation probes. All case actions stay in memory, spend is real."""

import asyncio
import json
import os
import time
from contextvars import ContextVar
from copy import deepcopy

from otterpost.agent.langchain.investigator import plan
from otterpost.agent.langchain.models import AgentSettings
from otterpost.api.investigations import observe, staff_command
from otterpost.domain.investigations import (
    activate,
    communicate,
    current,
    initial,
    projection,
    replay,
)
from otterpost.hosting import database, select_runtime_schema
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

scenario: ContextVar[str] = ContextVar("scenario", default="probe")


def fresh():
    s = initial()
    p = {
        "clock_at": "2026-12-21T19:15:00Z",
        "eta": "2026-12-21T20:00:00Z",
        "scan_at": "2026-12-21T14:00:00Z",
        "scan_status": "out_for_delivery",
        "tracking_uncertain": False,
        "delivered_at": None,
        "sms_mode": "simulated",
        "sms_opted_out": False,
        "control_version": 3,
        "dispute_open": False,
        "timeline": [],
    }
    observe(s, p, "Alex Morgan", True, 1)
    return s, p


def tick(s, p, at, text=None, channel="web"):
    p["clock_at"] = "2026-12-" + at + ":00Z"
    if text:
        p["timeline"].append(
            {
                "source": "Alex Morgan" + (" \u00b7 SMS" if channel == "sms" else ""),
                "body": text,
                "sequence": len(p["timeline"]) + 1,
                "occurred_at": p["clock_at"],
            }
        )
    observe(s, p, "Alex Morgan", True, 1)


async def turn(pool, s):
    start = time.monotonic()
    try:
        calls = await asyncio.wait_for(plan(projection(s), pool), 90)
        n = len(s["history"])
        replay(s, calls)
        print(
            json.dumps(
                {
                    "case": scenario.get(),
                    "time": s["now"],
                    "sec": round(time.monotonic() - start, 1),
                    "calls": [
                        c
                        for c in calls
                        if c["name"] not in ("check_tracking", "get_case", "read_history")
                    ],
                    "review": calls[-1]["review"],
                    "replies": [(r["channel"], r["body"]) for r in s["history"][n:] if r["shared"]],
                }
            )
        )
        return True
    except Exception as e:  # noqa: BLE001 - continue other independent cases without provider data
        print(json.dumps({"case": scenario.get(), "failure": type(e).__name__}))
        return False


def pool():
    return AsyncConnectionPool(
        database("OTTO_DSN", "otto_app"),
        open=False,
        kwargs={"row_factory": dict_row},
        configure=select_runtime_schema,
    )


async def conditional(db, text, expected=None):
    s, p = fresh()
    tick(s, p, "21T19:15", text)
    if not await turn(db, s):
        return False
    if current(s, "offers"):
        tick(s, p, "21T19:16", "Yes please")
        if not await turn(db, s):
            return False
    duty = current(s, "promises")
    if (
        not duty
        or duty["channel"] != "sms"
        or duty["kind"] != "late"
        or expected
        and duty["review"][11:16] != expected
    ):
        return False
    delivered = deepcopy(s)
    proof = dict(p, clock_at="2026-12-21T19:17:00Z", delivered_at="2026-12-21T19:17:00Z")
    observe(delivered, proof, "Alex Morgan", True, 1)
    p["clock_at"] = duty["review"]
    observe(s, p, "Alex Morgan", True, 1)
    if not s["reasons"] or not await turn(db, s):
        return False
    return (
        delivered["promises"][-1]["state"] == "conditional silence"
        and not any(m.get("channel") == "sms" for m in delivered["history"])
        and duty["state"] == "fulfilled"
        and not any(
            set(m.get("topics", [])) & {"tracking", "estimate"}
            for m in s["history"]
            if m.get("channel") == "sms"
        )
        and len(
            [m for m in s["history"] if m.get("channel") == "sms" and m.get("covers") == duty["id"]]
        )
        == 1
    )


def after_depot(opens="08:00"):
    s, p = fresh()
    tick(s, p, "21T19:15", "Text me at 20:30 if it is still late.")
    activate(
        s,
        {
            "kind": "late",
            "channel": "sms",
            "review": "2026-12-21T20:30:00Z",
            "deadline": "2026-12-21T20:30:00Z",
        },
        "test fixture",
    )
    communicate(s, "web", "I’ll text you at 20:30 if the driver hasn’t confirmed delivery.")
    tick(s, p, "21T20:30")
    staff_command(s, {"operation": "request", "question": "eta"}, "one", "Robin Lee")
    communicate(
        s, "sms", "No delivery confirmation yet. I’ve asked Dispatch for a new estimate.", 1
    )
    tick(s, p, "21T20:36")
    for n, op in enumerate(["claim", "complete"]):
        staff_command(
            s,
            {
                "operation": op,
                "id": 1,
                "task_revision": n + 1,
                "depot": "Bromley depot",
                "verified": True,
                "summary": f"The van broke down. The parcel is expected back tonight. Routes are assigned from {opens} tomorrow.",
                "review": f"2026-12-22T{opens}",
            },
            "one",
            "Robin Lee",
        )
    communicate(s, "sms", s["findings"][-1]["summary"], finding=1)
    s["reasons"] = []

    return s, p


async def morning(db, recover=False):
    s, p = after_depot()
    tick(
        s,
        p,
        "21T20:39",
        "I can stay in until noon tomorrow. Please text me by 8:30 tomorrow morning even if you haven't heard anything.",
        "sms",
    )
    if recover:
        # Reconstruct an older case which saved only the requested contact time.
        activate(
            s,
            {
                "kind": "update",
                "channel": "sms",
                "review": "2026-12-22T08:00:00Z",
                "deadline": "2026-12-22T08:30:00Z",
            },
            "test fixture",
        )
        s["promises"][-1]["backup"] = {
            "holding": "I’m still waiting for an answer.",
            "delivered": "The courier has confirmed delivery.",
        }
        communicate(s, "sms", "I’ll check at 08:00 and text by 08:30 tomorrow, even without news.")
        s["reasons"] = []
    elif not await turn(db, s):
        return False
    elif current(s, "offers"):
        tick(s, p, "21T20:40", "Yes please", "sms")
        if not await turn(db, s):
            return False
    duty = current(s, "promises")
    if (
        not duty
        or duty["kind"] != "update"
        or duty["channel"] != "sms"
        or duty["deadline"][:16] != "2026-12-22T08:30"
    ):
        return False
    n = len(s["history"])
    tick(s, p, "22T08:00")
    if s["reasons"] and not await turn(db, s):
        return False
    t = current(s, "tasks")
    a = current(s, "constraints")
    if (
        not t
        or not a
        or a["time"][:16] != "2026-12-22T12:00"
        or a["id"] not in t["constraints"]
        or t.get("escalated")
        or duty["state"] != "active"
    ):
        return False
    if any(m["shared"] for m in s["history"][n:]):
        return False
    for at in ("22T08:20", "22T08:25", "22T08:30"):
        tick(s, p, at)
        if s["reasons"] and not await turn(db, s):
            return False
    receipts = [m for m in s["history"][n:] if m["shared"]]
    print(
        json.dumps(
            {
                "recovery": recover,
                "escalated": bool(t.get("escalated")),
                "receipts": [[r["at"], r["source"], r["body"]] for r in receipts],
            }
        )
    )
    return bool(
        t.get("escalated")
        and duty["state"] == "fulfilled"
        and len(receipts) == 1
        and receipts[0]["channel"] == "sms"
        and receipts[0]["covers"] == duty["id"]
    )


async def proactive(db, text, opens, leaves):
    """Judge the first reply. Never supply a second prompt or accept an offer for the model."""
    s, p = after_depot(opens)
    tick(s, p, "21T20:39", text, "sms")
    start = len(s["history"])
    if not await turn(db, s):
        return False
    duty = current(s, "promises")
    availability = current(s, "constraints")
    replies = [r for r in s["history"][start:] if r["shared"]]
    return bool(
        availability
        and availability["time"][:16] == f"2026-12-22T{leaves}"
        and duty
        and duty["channel"] == "sms"
        and duty["kind"] in ("update", "watch")
        and f"2026-12-22T{opens}"
        <= duty["review"][:16]
        < duty["deadline"][:16]
        < f"2026-12-22T{leaves}"
        and len(replies) == 1
        and replies[0]["channel"] == "sms"
        and "promise" in replies[0]["topics"]
        and not set(replies[0]["topics"]) & {"tracking", "estimate", "finding"}
        and replies[0]["links"]["promises"] == duty["id"]
    )


async def requested_scan(db):
    s, p = after_depot()
    tick(s, p, "21T20:39", "What time was the last scan on the tracking page?", "sms")
    start = len(s["history"])
    if not await turn(db, s):
        return False
    replies = [r for r in s["history"][start:] if r["shared"]]
    return bool(
        len(replies) == 1
        and replies[0]["channel"] == "sms"
        # A scan time itself answers the question. A second status recap is optional.
        and "scan_time" in replies[0]["topics"]
        and not current(s, "promises")
        and not current(s, "tasks")
    )


async def main():
    settings = AgentSettings()
    if (
        os.getenv("INVESTIGATIONS") != "simulated"
        or settings.model_provider != "openrouter"
        or os.getenv("OTTERPOST_CAMPAIGN") != "1"
    ):
        raise SystemExit(
            "Requires explicit paid campaign opt-in on a simulated investigation worker"
        )
    print(settings.model_id)
    async with pool() as db:
        gate = asyncio.Semaphore(4)

        async def trial(name, fn, *args):
            async with gate:
                scenario.set(name)
                return name, await fn(db, *args)

        results = dict(
            await asyncio.gather(
                *(
                    trial(
                        f"conditional_{i + 1}",
                        conditional,
                        "I'm closing my laptop. Can you let me know by text if the courier doesn't make it by eight?",
                    )
                    for i in range(5)
                ),
                trial(
                    "specific_time",
                    conditional,
                    "Please text me at 20:30 only if my parcel is still late.",
                    "20:30",
                ),
                trial("two_times", morning),
                trial("recover_availability", morning, True),
                trial(
                    "different_window",
                    proactive,
                    "I can only be here until 11 tomorrow. Can you find out if that's realistic?",
                    "08:00",
                    "11:00",
                ),
                *(
                    trial(
                        f"no_prompt_{i + 1}",
                        proactive,
                        "I'm only going to be home until midday tomorrow.",
                        "08:00",
                        "12:00",
                    )
                    for i in range(3)
                ),
                trial(
                    "later_depot", proactive, "I can stay in until 2pm tomorrow.", "10:15", "14:00"
                ),
                trial("requested_scan", requested_scan),
            )
        )
        print(json.dumps(results))
        if not all(results.values()):
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

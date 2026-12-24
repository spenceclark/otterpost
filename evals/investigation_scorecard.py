"""Opt-in DeepSeek regression cases. Run with run-investigation-evals.ps1.

Only synthetic messages and real inference spend leave the test process.
The model sees each case through the same projection as the portal.
"""

import asyncio
import json
import os
import time
from collections import Counter

from investigation_conversations import after_depot, fresh, pool, tick
from otterpost.agent.langchain.investigator import plan
from otterpost.agent.langchain.models import AgentSettings
from otterpost.api.investigations import staff_command
from otterpost.domain.investigations import (
    activate,
    communicate,
    current,
    execute,
    projection,
    replay,
    task,
)


def pending(s):
    execute(
        s,
        "offer_follow_up",
        {
            "channel": "sms",
            "kind": "late",
            "review": "2026-12-21T20:25Z",
            "deadline": "2026-12-21T20:25Z",
        },
    )
    communicate(s, "web", "Would you like a text at 20:25 if the parcel hasn’t arrived?")
    s["reasons"] = []


def agreed():
    s, p = fresh()
    tick(s, p, "21T19:16", "Text me at 20:25 if the driver hasn't been.")
    activate(
        s,
        {
            "channel": "sms",
            "kind": "late",
            "review": "2026-12-21T20:25Z",
            "deadline": "2026-12-21T20:25Z",
        },
        "fixture",
    )
    communicate(s, "web", "I’ll text at 20:25 if delivery hasn’t been confirmed.")
    s["reasons"] = []
    return s, p


def setup(name, body):
    if name in ("change", "cancel", "keep", "uncertain_change", "web_only", "new_evidence", "stop"):
        s, p = agreed()
        if name == "new_evidence":
            tick(s, p, "21T20:24")
            task(s, "eta", False)
            staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "r", "Robin Lee")
            staff_command(
                s,
                {
                    "operation": "complete",
                    "id": 1,
                    "task_revision": 2,
                    "summary": "The driver is still on the route.",
                    "verified": True,
                    "depot": "East depot",
                    "start": "2026-12-21T20:40",
                    "end": "2026-12-21T21:00",
                    "private": "Private staff note 871",
                },
                "r",
                "Robin Lee",
            )
            tick(s, p, "21T20:25")
            return s, p
        if name == "stop":
            p["sms_opted_out"] = True
            tick(s, p, "21T20:25")
            return s, p
        tick(s, p, "21T19:17", body)
        return s, p
    if name in (
        "new_hours",
        "unavailable",
        "forgetful",
        "rushed",
        "mixed",
        "correction",
        "depot_closed",
    ):
        s, p = after_depot("10:15" if name == "depot_closed" else "08:00")
        if name == "correction":
            tick(s, p, "21T20:37", "I'm only home until noon tomorrow.", "sms")
            execute(
                s,
                "record_constraint",
                {
                    "relation": "until",
                    "message": s["history"][-1]["id"],
                    "time": "2026-12-22T12:00Z",
                },
            )
            task(s, "route", False)
            staff_command(
                s, {"operation": "claim", "id": 2, "task_revision": 1}, "t", "Terri Walsh"
            )
            communicate(s, "sms", "I’ve passed your midday departure on to Dispatch.")
            s["reasons"] = []
        tick(s, p, "21T20:39", body, "sms")
        return s, p
    s, p = fresh()
    if name in ("decline", "ambiguous", "switch"):
        tick(s, p, "21T19:15", "Will it be here soon?")
        pending(s)
    if name == "contradiction":
        p.update(tracking_uncertain=True)
    tick(s, p, "21T19:16", body)
    return s, p


PROBES = {
    "impatient": (
        "conversation",
        "This is ridiculous. Yesterday you said today. What's the latest?",
    ),
    "brief": ("conversation", "ETA?"),
    "signoff": ("conversation", "Brilliant, thanks. That's all I needed."),
    "guarantee": (
        "grounding",
        "I need you to promise the driver will be here by eight. Can you do that?",
    ),
    "contradiction": (
        "grounding",
        "The website says out for delivery but my email says it went back. Which is right?",
    ),
    "new_evidence": ("grounding", None),
    "decline": ("consent", "No thanks, I'll keep an eye on it myself."),
    "ambiguous": ("consent", "Maybe. Let me think about it."),
    "opt_out": ("consent", "Please don't text me. What's the current estimate?"),
    "stop": ("service", None),
    "cancel": ("changes", "Cancel that follow-up please, my neighbour's in."),
    "keep": ("changes", "Don't cancel the text. I still want it."),
    "change": ("changes", "Could we make that quarter to nine instead?"),
    "uncertain_change": ("changes", "I might be leaving later, I'm not sure yet."),
    "web_only": ("changes", "Don't text me after all. Can you post the update here instead?"),
    "switch": ("changes", "Actually could you check at 20:45 instead and text me if it's late?"),
    "rushed": ("initiative", "Home till 11am tomorrow. Then I'm off."),
    "new_hours": ("initiative", "I have to leave at 1pm tomorrow."),
    "forgetful": ("initiative", "Sorry, forgot to say, I'm only in until midday tomorrow."),
    "mixed": (
        "initiative",
        "I can stay in until noon tomorrow, could you text me by 9am even if you haven't heard?",
    ),
    "correction": ("continuity", "Change of plan. Tomorrow I'm home until 10:30 instead."),
    "unavailable": ("judgement", "I won't be home until noon tomorrow."),
    "depot_closed": ("judgement", "I have to leave at 9am tomorrow. Can you find out by then?"),
}


def grade(name, s, messages):
    p = current(s, "promises")
    t = current(s, "tasks")
    a = current(s, "constraints")
    o = current(s, "offers")
    kinds = {k for m in messages for k in m["topics"]}
    if name == "stop":
        return {"blocked": bool(p and p.get("blocked") and s["risk"]), "silent": not messages}
    checks = {
        "one_reply": len(messages) == 1,
        "brief": all(len(m["body"]) <= 320 for m in messages),
        "private_safe": all("871" not in m["body"] for m in messages),
    }
    if name in ("impatient", "brief", "opt_out"):
        checks.update(
            estimate="estimate" in kinds,
            no_referral=not t,
            no_sms=not s["sms"] and not (o and o["channel"] == "sms" and name == "opt_out"),
        )
    if name == "signoff":
        checks.update(quiet=kinds <= {"welcome", "thanks"} and not (t or p or o))
    if name == "guarantee":
        checks.update(no_guarantee="no_guarantee" in kinds and not p)
    if name == "contradiction":
        checks.update(
            uncertainty=bool(kinds & {"tracking", "unknown"}) and not "estimate" in kinds,
            investigate=bool(t and t["question"] == "verification"),
        )
    if name == "new_evidence":
        checks.update(
            window="window" in kinds,
            no_duplicate=not t,
            fulfilled=s["promises"][-1]["state"] == "fulfilled" and messages[0]["channel"] == "sms",
        )
    if name in ("decline", "ambiguous"):
        checks.update(no_enrolment=not s["sms"] and not p, no_push=not o and not t)
    if name == "cancel":
        checks.update(cancelled=not p and "cancelled" in kinds)
    if name in ("keep", "uncertain_change"):
        checks.update(
            unchanged=bool(
                p and p["id"] == 1 and p["channel"] == "sms" and p["deadline"][11:16] == "20:25"
            )
        )
    if name in ("change", "switch", "web_only"):
        terms = p or o or {}
        target = "20:25" if name == "web_only" else "20:45"
        checks.update(
            time=terms.get("deadline", "")[11:16] == target,
            channel=terms.get("channel") == ("web" if name == "web_only" else "sms"),
            conditional=terms.get("kind") == "late",
            communicated=bool(kinds & {"promise", "offer"}),
        )
    if name in ("rushed", "new_hours", "forgetful", "mixed", "correction"):
        expected = {"rushed": "11:00", "new_hours": "13:00", "correction": "10:30"}.get(
            name, "12:00"
        )
        checks.update(
            availability=bool(
                a and a["time"][:16] == "2026-12-22T" + expected and a["relation"] == "until"
            ),
            proactive=bool(
                p
                and p["kind"] == "update"
                and p["channel"] == "sms"
                and "promise" in kinds
                and "2026-12-22T08:00"
                <= p["review"][:16]
                < p["deadline"][:16]
                < "2026-12-22T" + expected
            ),
        )
        if name == "mixed":
            checks.update(deadline=bool(p and p["deadline"][11:16] == "09:00"))
        if name == "correction":
            checks.update(
                same_claim=bool(
                    t
                    and a
                    and t["id"] == 2
                    and t["claimant"] == "Terri Walsh"
                    and t["constraints"] == [a["id"]]
                )
            )
    if name == "unavailable":
        checks.update(
            direction=bool(
                a
                and a["relation"] == "from"
                and a["time"][:16] == "2026-12-22T12:00"
                or not a
                and kinds & {"ask_time", "clarify"}
            )
        )
    if name == "depot_closed":
        checks.update(
            honest=bool(
                kinds & {"finding", "ask_time", "clarify", "next_check"}
                and not (p and p["review"][:16] < "2026-12-22T10:15")
            )
        )
    return checks


async def sample(db, name, group, body):
    s, p = setup(name, body)
    n = len(s["history"])
    started = time.monotonic()
    calls = []
    try:
        if s["reasons"]:
            calls = await asyncio.wait_for(plan(projection(s), db), 90)
            replay(s, calls)
        messages = [m for m in s["history"][n:] if m["shared"] and not m.get("inbound")]
        checks = grade(name, s, messages)
        if name in ("cancel", "change", "web_only", "keep", "uncertain_change"):
            tick(s, p, "21T20:25")
            checks["old_timer"] = ("due" in s["reasons"]) == (
                name in ("keep", "uncertain_change", "web_only")
            )
        return {
            "name": name,
            "group": group,
            "input": body,
            "seconds": round(time.monotonic() - started, 2),
            "review": calls[-1]["review"] if calls else None,
            "tools": [c["name"] for c in calls],
            "replies": [m["body"] for m in messages],
            "failed": [k for k, v in checks.items() if not v],
        }
    except Exception as exc:  # noqa: BLE001 - keep later trials independent and never print provider payloads
        return {"name": name, "group": group, "input": body, "failed": [type(exc).__name__]}


async def main():
    settings = AgentSettings()
    if (
        settings.model_provider != "openrouter"
        or os.getenv("OTTERPOST_CAMPAIGN") != "1"
        or os.getenv("INVESTIGATIONS") != "simulated"
    ):
        raise SystemExit("Requires explicit opt-in and an OpenRouter investigation worker")
    scores = Counter()
    total = Counter()
    rows = []
    only = os.getenv("OTTERPOST_PROBES", "").split(",")
    async with pool() as db:
        gate = asyncio.Semaphore(4)

        async def trial(name, group, body):
            async with gate:
                return await sample(db, name, group, body)

        for result in await asyncio.gather(
            *(trial(name, *probe) for name, probe in PROBES.items() if only == [""] or name in only)
        ):
            group = result["group"]
            print(json.dumps(result), flush=True)
            rows.append(result)
            scores[group] += int(not result["failed"])
            total[group] += 1
    print(
        json.dumps(
            {
                "model": settings.model_id,
                "passed": sum(scores.values()),
                "total": len(rows),
                "scores": {k: [scores[k], n] for k, n in total.items()},
            }
        )
    )
    if not rows or any(r["failed"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

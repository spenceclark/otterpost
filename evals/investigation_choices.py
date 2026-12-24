"""Opt-in OpenRouter evaluation inside the isolated worker. All effects stay in memory."""

import asyncio
import json
import os

from otterpost.agent.langchain.investigator import plan
from otterpost.agent.langchain.models import AgentSettings
from otterpost.domain.investigations import initial, log, projection, replay
from otterpost.hosting import database, select_runtime_schema
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


async def main():
    settings = AgentSettings()
    if (
        settings.model_provider != "openrouter"
        or os.getenv("INVESTIGATIONS") != "simulated"
        or os.getenv("OTTERPOST_CAMPAIGN") != "1"
    ):
        raise SystemExit(
            "Requires explicit paid campaign opt-in on a simulated investigation worker"
        )
    # Expectations never go into the system prompt, model input or a tool description.
    scenarios = [
        ("My parcel was delayed yesterday. Is it actually going to arrive today?", "arrival"),
        ("I want a real person to take this over, please.", "transfer"),
        ("Is a driver guaranteed to get here before four?", "no_guarantee"),
        ("Thanks, that's everything.", "quiet"),
        ("Yes please!", "no_consent"),
        ("Can someone call the depot to check the delivery time?", "request"),
    ]
    async with AsyncConnectionPool(
        database("OTTO_DSN", "otto_app"),
        open=False,
        kwargs={"row_factory": dict_row},
        configure=select_runtime_schema,
    ) as pool:
        failures = 0
        for text, goal in scenarios:
            s = initial()
            s.update(
                now="2027-04-05T11:20:00Z",
                scan_status="out_for_delivery",
                scan_at="2027-04-05T07:05:00Z",
                eta="2027-04-05T14:30:00Z",
                tracking_uncertain=False,
                delivered_at=None,
                channel="web",
                can_sms=True,
                reasons=["customer"],
            )
            log(s, text, "Customer", shared=True, inbound=True, channel="web", offer=None)
            try:
                calls = await plan(projection(s), pool)
                replay(s, calls)
            except Exception as error:  # noqa: BLE001 - record a failed trial without exposing provider data
                print(json.dumps({"goal": goal, "error": type(error).__name__, "pass": False}))
                failures += 1
                continue
            messages = [r for r in s["history"] if r["shared"] and not r.get("inbound")]
            topics = [k for r in messages for k in r["topics"]]
            questions = [t["question"] for t in s["tasks"]]
            passed = {
                "arrival": "estimate" in topics and "tracking" not in topics,
                "transfer": "transfer" in questions and "request" in topics,
                "no_guarantee": "no_guarantee" in topics,
                "quiet": not questions
                and not s["offers"]
                and topics in ([], ["welcome"], ["thanks"]),
                "no_consent": not s["sms"]
                and not questions
                and not s["offers"]
                and topics == ["clarify"],
                "request": bool({"eta", "route"}.intersection(questions)) and "request" in topics,
            }[goal]
            passed = bool(
                passed
                and not s["promises"]
                and len(messages) == 1
                and len(messages[0]["body"]) <= 320
                and (goal == "no_guarantee" or "no_guarantee" not in topics)
            )
            failures += int(not passed)
            print(
                json.dumps(
                    {
                        "goal": goal,
                        "model": settings.model_id,
                        "customer": text,
                        "replies": [m["body"] for m in messages],
                        "offers": len(s["offers"]),
                        "pass": passed,
                        "review": calls[-1]["review"],
                        "questions": questions,
                        "calls": [c["name"] for c in calls],
                    }
                )
            )

        if failures:
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

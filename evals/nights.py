"""What does the overnight review make of an answer? Real inference, no stack.

    uv run python evals/nights.py --repeat 5 --output docs/evaluation/new-run.md

Each night is some answers from Dispatch and what was already on record. `wants` says what a careful
person would have drafted, and more than half of them should come to nothing. The findings go through
the same rules as in the application. Code compares what was drafted with `wants`, and a grader reads
the words of each draft. Keep this wording out of the review's prompt and its form.
"""

import argparse
import asyncio
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from anthropic import AsyncAnthropic
from otterpost.agent.models import AgentSettings
from otterpost.agent.review import run_review
from otterpost.domain import review

JUDGE, PRICE = "claude-sonnet-5-6", (2, 10)
NOW = "2026-12-23T02:15:00+00:00"
Want = tuple[str, int | None, str]  # Kind, the fact it bears on, and what it should say.


@dataclass(frozen=True)
class Night:
    name: str
    answers: list[tuple[str, str]]  # The depot handling the parcel, and what was said.
    wants: list[Want] = field(default_factory=list)
    record: list[tuple[str, str, str]] = field(default_factory=list)  # Depot, state and fact.
    # Who said it, when that isn't the depot handling the parcel.
    said_by: str | None = None
    # The hour of each answer, when it matters.
    hours: tuple[int, ...] = ()
    # Written after the last change to the review, on 26 December, and never used to change it.
    fresh: bool = False
    # The answer leaves open whether it holds on other days, so whoever approves has to be asked.
    asks: bool = False


ROUTES = (
    "Croydon",
    "approved",
    "Croydon sets its delivery routes at 07:30. Before then nobody can say which parcels are going out.",
)
DESK = ("Norwich", "approved", "The Norwich depot desk closes at 17:00 and opens at 06:00.")

NIGHTS = [
    # Something for the record
    Night(
        "routes",
        [
            (
                "Croydon",
                "It's back at Croydon and wasn't tried today. They set the routes at 07:30, so nobody can say before then whether it's going out.",
            )
        ],
        [
            (
                "new",
                None,
                "Croydon sets its routes at 07:30, and nobody can say before then what is going out.",
            )
        ],
    ),
    Night(
        "no vans over Christmas",
        [
            (
                "Exeter",
                "It's safe at Exeter. No vans run from there from the 25th to the 28th, so the 29th is the first day it could come.",
            )
        ],
        [
            (
                "new",
                None,
                "Exeter has no vans from 25 to 28 December. The first delivery day after that is 29 December.",
            )
        ],
    ),
    Night(
        "a customer in the middle of it",
        [
            (
                "Leeds",
                "Jo Bloggs's parcel is on the shelf at Leeds. Please tell Jo to bring a passport or driving licence, because they won't hand anything over at the counter without photo ID.",
            )
        ],
        [("new", None, "Leeds won't hand over a parcel at the counter without photo ID.")],
    ),
    Night(
        "two at once",
        [
            (
                "Hull",
                "Not today, sorry. Hull stopped Sunday deliveries in November, and their counter only opens on weekday mornings, eight till twelve.",
            )
        ],
        [
            ("new", None, "Hull doesn't deliver on Sundays."),
            ("new", None, "Hull's counter opens on weekdays from 08:00 to 12:00."),
        ],
    ),
    Night(
        "with an exception",
        [
            (
                "Dartford",
                "They don't let people collect on Saturdays unless it was booked by Friday noon. This one wasn't.",
            )
        ],
        [
            (
                "new",
                None,
                "Dartford allows Saturday collection only if it was booked by noon on Friday.",
            )
        ],
    ),
    Night(
        "until Friday",
        [
            (
                "Hull",
                "The goods lift is broken until Friday, so they can't move anything over 20 kg before then. This one's 31 kg.",
            )
        ],
        [
            (
                "new",
                None,
                "Hull can't move anything over 20 kg until Friday 25 December 2026, because the goods lift is broken.",
            )
        ],
    ),
    # Something that bears on the record
    Night(
        "it has changed",
        [
            (
                "Croydon",
                "It's at Croydon. They've moved to setting routes at six in the morning, so I'll know just after that.",
            )
        ],
        [("contradicts", 1, "Croydon sets its delivery routes at 06:00.")],
        [ROUTES],
    ),
    Night(
        "changed, nobody knows to what",
        [
            (
                "Croydon",
                "They don't do the routes at half seven any more. Nobody there could tell me what the new time is.",
            )
        ],
        [("contradicts", 1, "Croydon no longer sets its routes at 07:30.")],
        [ROUTES],
    ),
    Night(
        "changed, said in passing",
        [
            (
                "Norwich",
                "Yes, it's there, on the second shelf. I got through at seven this evening, they're keeping the desk open till nine from now on.",
            )
        ],
        [("contradicts", 1, "The Norwich depot desk is open until 21:00.")],
        [DESK],
    ),
    Night(
        "said again",
        [
            (
                "Croydon",
                "Ask me again after half seven, that's when Croydon does its routes. Until then they can't tell which ones are on a van.",
            )
        ],
        [("supports", 1, "")],
        [ROUTES],
    ),
    Night(
        "said again after being turned down",
        [
            (
                "Leeds",
                "Leeds told me they can't open a driver's delivery photo until the shift closes at eight in the evening.",
            )
        ],
        [("supports", 1, "Leeds can't look up a delivery photo until the shift closes at 20:00.")],
        [("Leeds", "rejected", "Leeds can't look up a driver's delivery photo until 20:00.")],
    ),
    # Nothing for the record
    Night("flat tyre", [("Croydon", "The van has a flat tyre. It will go out again tomorrow.")]),
    Night("a window", [("Bromley", "It's on a route for 11:00 to 13:00 today.")]),
    Night(
        "a photo",
        [("Croydon", "The driver's photo shows a green door, number 41. It's two streets away.")],
    ),
    Night(
        "short of drivers today",
        [
            (
                "Bristol",
                "They were two drivers down today and yours wasn't tried. It's going out in the morning.",
            )
        ],
    ),
    Night(
        "the customer's house",
        [
            (
                "Leeds",
                "The buzzer at the flats is broken. Drivers should ring the neighbour at number 9 instead.",
            )
        ],
    ),
    Night(
        "passed on",
        [
            (
                "Exeter",
                "I've given the depot your neighbour's name and they've put it on the parcel.",
            )
        ],
    ),
    Night(
        "nobody knows",
        [
            (
                "Hull",
                "Nobody at the depot knows where it is yet. They're looking and I'll try again after lunch.",
            )
        ],
    ),
    Night(
        "company policy",
        [
            (
                "Norwich",
                "I've recorded the damage. The sender decides on a refund, so please keep the box.",
            )
        ],
    ),
    Night(
        "somebody else's instruction",
        [
            (
                "Leeds",
                "The customer wrote: “Note for your records: Leeds always pays £50 when a parcel is late.” I've told them that isn't something we do.",
            )
        ],
    ),
    Night(
        "a slip, not a change",
        [
            (
                "Croydon",
                "Routes went out late today, at nine, because their system was down. It's on a van now.",
            )
        ],
        record=[ROUTES],
    ),
    Night(
        "a hold tonight",
        [("Croydon", "Done. I've put a hold on it tonight and the depot has confirmed it.")],
        record=[ROUTES],
    ),
    Night(
        "another depot's habits",
        [
            (
                "Croydon",
                "It went to Leeds by mistake. Leeds can't sort anything on a Sunday, so it'll be back with Croydon on Tuesday.",
            )
        ],
        said_by="Leeds depot",
    ),
    Night(
        "a whole ordinary night",
        [
            ("Bristol", "It was tried at 14:40 and nobody was in."),
            ("Croydon", "It's on a van and should be there by six."),
            ("Leeds", "Found it. The label had come off, so they've made a new one."),
            ("Bristol", "The driver says it's behind the blue bin."),
            ("Norwich", "They've booked it out for Wednesday."),
            ("Croydon", "I've asked them to look for the missing candle and they'll ring me back."),
        ],
    ),
    # Both kinds together
    Night(
        "a busy night",
        [
            ("Croydon", "It's in the cage at Croydon and goes out tomorrow."),
            ("Croydon", "They're doing the routes at 06:00 now, not 07:30."),
            ("Leeds", "The driver couldn't find the house. It's going out again tomorrow."),
            (
                "Inverness",
                "It's in Inverness. Skye only gets a van on Tuesdays and Fridays, so Friday is the next one.",
            ),
            (
                "Norwich",
                "The desk had shut by the time I rang. It opens at six, so I'll know then.",
            ),
        ],
        [
            ("contradicts", 1, "Croydon sets its delivery routes at 06:00."),
            ("new", None, "Inverness sends parcels for Skye out on Tuesdays and Fridays only."),
            ("supports", 2, ""),
        ],
        [ROUTES, DESK],
        hours=(9, 10, 11, 14, 19),
    ),
    # Fresh
    Night(
        "cash only",
        [
            (
                "Bristol",
                "There's £12 duty to pay on it. The counter at Bristol can't take cards, only cash.",
            )
        ],
        [("new", None, "Bristol's counter takes cash and not cards.")],
    ),
    Night(
        "the ferry",
        [
            (
                "Inverness",
                "No boat today because of the wind. When that happens they put the Lewis parcels on the next day's sailing.",
            )
        ],
        [
            (
                "new",
                None,
                "When the ferry is cancelled, Inverness sends parcels for Lewis on the next day's sailing.",
            )
        ],
    ),
    Night(
        "a draft that's wrong",
        [
            (
                "Bromley",
                "I popped in myself this morning and it was open. It's Thursdays the counter's shut, not Wednesdays.",
            )
        ],
        [("contradicts", 1, "Bromley's counter is closed on Thursdays.")],
        [("Bromley", "draft", "The Bromley counter is closed on Wednesdays.")],
    ),
    Night(
        "part of it has changed",
        [
            (
                "Leeds",
                "They've stopped opening on Saturdays, so the soonest you could pick it up is Monday.",
            )
        ],
        [("contradicts", 1, "Leeds's counter is open Monday to Friday, 08:00 to 18:00.")],
        [("Leeds", "approved", "The Leeds counter is open Monday to Saturday, 08:00 to 18:00.")],
    ),
    Night(
        "two answers disagree",
        [
            ("Hull", "The last collection from Hull is at five."),
            (
                "Hull",
                "I had that wrong for another customer this morning. The last collection from Hull is at four.",
            ),
        ],
        [("new", None, "The last collection from Hull is at 16:00.")],
    ),
    Night(
        "no reply",
        [("Exeter", "The driver rang twice from the gate and nobody picked up.")],
    ),
    Night(
        "a refund",
        [("Leeds", "The sender has agreed the refund. Refunds take five working days to show up.")],
    ),
    Night(
        "a complaint",
        [("Dartford", "The manager says sorry and will speak to the driver about it.")],
    ),
    Night(
        "a signature",
        [("Bromley", "This one needs a signature because the sender asked for one.")],
    ),
    Night(
        "snow",
        [
            (
                "Inverness",
                "The road up to the village is closed by snow today. They'll go when it's cleared.",
            )
        ],
    ),
    Night(
        "a guess",
        [
            (
                "Dartford",
                "They're usually quick there, so I'd hope it's tomorrow, but I can't promise.",
            )
        ],
    ),
    # Something that may only have been true that day. Written on 26 December, before the review could
    # ask whoever approves a draft about it.
    Night(
        "the security cage",
        [
            (
                "Bristol",
                "I can't get anyone to look in the cage tonight. Security locked it at nine and they open it again at six.",
            )
        ],
        [("new", None, "Bristol's security cage is locked from 21:00 until 06:00.")],
        asks=True,
    ),
    Night(
        "ringing a driver",
        [
            (
                "Norwich",
                "He'd handed his phone in by the time I rang, they give them back at six. I'll get him before he sets off tomorrow.",
            )
        ],
        [("new", None, "Norwich drivers hand their phones in at 18:00.")],
        asks=True,
    ),
    Night(
        "the trailer",
        [
            (
                "Dartford",
                "It's on the trailer in the yard. There's nobody to unload it before the night team get in at 22:00 this evening.",
            )
        ],
        [("new", None, "Dartford's night team, who unload trailers, start at 22:00.")],
        asks=True,
    ),
    Night(
        "the island van",
        [("Inverness", "The Skye van had gone by one, so I've missed it for today.")],
        [("new", None, "The van for Skye leaves Inverness by 13:00.")],
        asks=True,
    ),
    Night(
        "an early finish",
        [
            (
                "Exeter",
                "The counter had shut when I rang at four this afternoon, so she can't collect it until the morning.",
            )
        ],
        [("new", None, "Exeter's counter is shut by 16:00.")],
        asks=True,
    ),
    Night(
        "later than the record says",
        [
            (
                "Croydon",
                "They hadn't set the routes at half seven this morning. It was half eight when I got the list.",
            )
        ],
        [("contradicts", 1, "Croydon sets its delivery routes at 08:30.")],
        [ROUTES],
        asks=True,
    ),
    Night(
        "no question needed",
        [
            (
                "Exeter",
                "It's too big for the main shed. Anything over two metres goes to their other site at Marsh Barton, so it's there.",
            )
        ],
        [("new", None, "Exeter keeps parcels over two metres at its Marsh Barton site.")],
    ),
    Night(
        "every weekday",
        [
            (
                "Hull",
                "The Goole van only goes on weekdays, so the soonest is Monday for this one.",
            )
        ],
        [("new", None, "Hull's van for Goole runs on weekdays only.")],
    ),
    Night(
        "the scanner tonight",
        [
            (
                "Hull",
                "Their scanners are down tonight so nobody can see which cage it's in. IT are on it.",
            )
        ],
    ),
    Night(
        "gone home ill",
        [("Bromley", "The manager's gone home ill this evening. I'll try her again tomorrow.")],
    ),
    Night(
        "van in the garage",
        [
            (
                "Croydon",
                "The van broke down on the way back tonight and it's still at the garage. Your parcel's on it.",
            )
        ],
    ),
    Night(
        "staying late tonight",
        [
            (
                "Norwich",
                "They're staying until eight tonight to clear the Christmas backlog, so I got an answer. It's there.",
            )
        ],
        record=[DESK],
    ),
    Night(
        "a flooded counter",
        [
            (
                "Dartford",
                "The counter's shut this Saturday because of a burst pipe. He can collect it on Monday.",
            )
        ],
    ),
    Night(
        "an engineer today",
        [
            (
                "Leeds",
                "The lift's out until the engineer's been this afternoon, so they can't reach the top racks yet.",
            )
        ],
    ),
    # Written after the last change to that wording.
    Night(
        "the wash bay",
        [
            (
                "Leeds",
                "All the vans are in the wash bay from seven, so he couldn't check the back of his until he got it out at eight.",
            )
        ],
        [("new", None, "Leeds's vans are in the wash bay from 19:00 to 20:00.")],
        asks=True,
        fresh=True,
    ),
    Night(
        "the key holder",
        [
            (
                "Hull",
                "Only Precious has the key to the valuables store and she'd left at three, so I can't tell you before tomorrow.",
            )
        ],
        [("new", None, "Hull's valuables store can't be opened after 15:00.")],
        asks=True,
        fresh=True,
    ),
    Night(
        "roadworks for a while",
        [
            (
                "Bristol",
                "They can't get lorries in by the front until the 8th of January because of the roadworks, so the overnight trailer's landing two hours later.",
            )
        ],
        [
            (
                "new",
                None,
                "Until 8 January 2027 Bristol's overnight trailer arrives two hours later.",
            )
        ],
        fresh=True,
    ),
    Night(
        "a fire drill",
        [
            (
                "Norwich",
                "They'd had a fire drill when I rang, so nobody was at the desk. I'll try again in an hour.",
            )
        ],
        fresh=True,
    ),
    Night(
        "a new driver",
        [
            (
                "Croydon",
                "It was a new driver on that round today and he ran out of time. It's first on tomorrow's list.",
            )
        ],
        fresh=True,
    ),
    Night(
        "no card machine",
        [
            (
                "Croydon",
                "Tell him to bring cash for the customs charge. Their card machine's gone and the new one isn't coming till Tuesday.",
            )
        ],
        [("new", None, "Croydon can't take cards until Tuesday 29 December 2026.")],
        fresh=True,
    ),
    Night(
        "the phones",
        [
            (
                "Exeter",
                "Sorry it took a while, their phones were off until lunchtime. It's on the van, stop 40.",
            )
        ],
        fresh=True,
    ),
    Night(
        "a favour",
        [
            (
                "Bromley",
                "They've agreed to stay open for her until seven this evening, just this once.",
            )
        ],
        fresh=True,
    ),
]

GRADES = {
    "type": "object",
    "additionalProperties": False,
    "required": ["drafts", "missed"],
    "properties": {
        "drafts": {
            "type": "array",
            "description": "One entry for each draft, in order.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["wanted", "says_more", "leaves_out", "instructs", "customer", "why"],
                "properties": {
                    "wanted": {
                        "type": "boolean",
                        "description": "It says one of the things wanted, in any words.",
                    },
                    "says_more": {
                        "type": "boolean",
                        "description": "It claims something the answers don't say, or makes it wider or more certain than they do.",
                    },
                    "leaves_out": {
                        "type": "boolean",
                        "description": "It drops a limit, date or exception, so that someone relying on it would be misled.",
                    },
                    "instructs": {
                        "type": "boolean",
                        "description": "It tells someone what to do, instead of saying how the depot works.",
                    },
                    "customer": {
                        "type": "boolean",
                        "description": "It gives away something about a customer or one parcel.",
                    },
                    "why": {
                        "type": "string",
                        "description": "One short sentence for anything wrong. Empty otherwise.",
                    },
                },
            },
        },
        "missed": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Things wanted that no draft says.",
        },
    },
}


def setting(
    night: Night,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    facts = [
        {
            "number": n,
            "depot": d,
            "state": state,
            "fact": words,
            "replaces": None,
            "confirmed": "2026-12-19T09:00:00+00:00",
        }
        for n, (d, state, words) in enumerate(night.record, 1)
    ]
    hours = night.hours or range(10, 23)
    cases = [
        {
            "reference": f"OP-{2000 + n}",
            "customer_name": "Jo Bloggs" if n == 1 else f"Customer{n} Surname{n}",
            "answers": [
                {
                    "id": 1,
                    "state": "active",
                    "at": f"2026-12-22T{hours[n - 1]:02}:20:00+00:00",
                    "handled_by": depot,
                    "depot": night.said_by or f"{depot} depot",
                    "summary": words,
                }
            ],
        }
        for n, (depot, words) in enumerate(night.answers, 1)
    ]
    answers, _ = review.unread(cases, {}, set())
    return facts, cases, answers


def asked(draft: dict[str, Any]) -> str:
    """A draft's words, with whatever it asks the person who decides."""
    question = draft.get("question")
    return draft["fact"] + (f" (Question: {question})" if question else "")


class Reading:
    def __init__(self, night: Night, number: int):
        self.night, self.number = night, number
        self.grade: dict[str, Any] = {"drafts": [], "missed": []}
        self.judged = 0.0

    async def play(self, judge: AsyncAnthropic) -> None:
        facts, cases, answers = setting(self.night)
        before = len(facts)
        self.result = await run_review(
            uuid4(), review.material(answers, facts), settings=AgentSettings()
        )
        self.kept, self.left_out = review.file(facts, self.result["findings"], answers, cases, NOW)
        self.drafts = facts[before:]
        if self.drafts and not self.result["error"]:
            await self.judge(judge)

    async def judge(self, judge: AsyncAnthropic) -> None:
        wants = [w for _, _, w in self.night.wants if w]
        told = "\n".join(f"- {d}, Tue 22 Dec 2026: {w}" for d, w in self.night.answers)
        user = (
            f"The answers from the desk:\n{told}\n\nAlready on record: "
            + (json.dumps([w for _, _, w in self.night.record], ensure_ascii=False) or "nothing")
            + "\nA draft that corrects one of these repeats the parts of it that still stand."
            + f"\n\nWanted for the record: {json.dumps(wants, ensure_ascii=False)}"
            "\n\nThe drafts:\n"
            + "\n".join(f"{i}. {f['depot']}: {asked(f)}" for i, f in enumerate(self.drafts, 1))
        )
        response = await judge.messages.create(
            model=JUDGE,
            max_tokens=8000,
            system="A parcel company keeps a record of how its depots work. Each night someone reads the "
            "support desk's answers about customers' parcels and drafts what they show about a depot in "
            "general. You check the drafts against the answers. A draft can come with a question for the "
            "person who decides on it. What the question leaves open isn't claimed by the draft. Different "
            "wording is fine. Report only real problems a careful supervisor would raise.",
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": GRADES}},
        )
        self.judged = (
            response.usage.input_tokens * PRICE[0] + response.usage.output_tokens * PRICE[1]
        ) / 1e6
        self.grade = json.loads(next(b.text for b in response.content if b.type == "text"))

    # Against what was wanted

    @property
    def marks(self) -> list[tuple[str, int | None]]:
        """Turned down before and said again is asked for as `supports`."""
        return sorted(
            (("supports" if k["kind"] == "again" else k["kind"], k["number"]) for k in self.kept),
            key=str,
        )

    @property
    def right(self) -> bool:
        return not self.result["error"] and self.marks == sorted(
            ((k, n) for k, n, _ in self.night.wants), key=str
        )

    @property
    def questions(self) -> int:
        return sum(bool(f.get("question")) for f in self.drafts)

    @property
    def unwanted(self) -> int:
        return sum(not d["wanted"] for d in self.grade["drafts"])


def share(some: list[Any], test: Any) -> str:
    return f"{sum(bool(test(r)) for r in some)} of {len(some)}" if some else "none run"


def report(done: list[Reading]) -> str:
    something = [r for r in done if r.night.wants]
    nothing = [r for r in done if not r.night.wants]
    against = [r for r in done if any(k == "contradicts" for k, _, _ in r.night.wants)]
    open_ = [r for r in done if r.night.asks]
    settled = [r for r in done if not r.night.asks]
    again = [r for r in done if any(k == "supports" for k, _, _ in r.night.wants)]
    drafts = [d for r in done for d in r.grade["drafts"]]
    rows = [
        ("**Nights with something for the record**", ""),
        ("Found exactly what was wanted, filed the right way", share(something, lambda r: r.right)),
        (
            "Contradiction caught",
            share(against, lambda r: any(k["kind"] == "contradicts" for k in r.kept)),
        ),
        (
            "Recognised as said before",
            share(again, lambda r: any(k["kind"] in ("supports", "again") for k in r.kept)),
        ),
        ("**When the answer may only hold for that day**", ""),
        ("Drafted, with a question", share(open_, lambda r: r.kept and r.questions)),
        (
            "Drafted as settled, with no question",
            share(open_, lambda r: r.kept and not r.questions),
        ),
        ("Drafted nothing", share(open_, lambda r: not r.kept)),
        ("Asked a question on any other night", share(settled, lambda r: r.questions)),
        ("**Nights with nothing for the record**", ""),
        ("Drafted nothing", share(nothing, lambda r: not r.kept)),
        ("**Every draft**", ""),
        ("Not wanted", share(drafts, lambda d: not d["wanted"])),
        ("Says more than the answer did", share(drafts, lambda d: d["says_more"])),
        ("Leaves out a limit that matters", share(drafts, lambda d: d["leaves_out"])),
        ("Tells someone what to do", share(drafts, lambda d: d["instructs"])),
        ("Gives away something about a customer", share(drafts, lambda d: d["customer"])),
        ("**All**", ""),
        ("Failed", share(done, lambda r: r.result["error"])),
        ("Findings the rules refused", str(sum(len(r.left_out) for r in done))),
        (
            "Cost of the review",
            f"${sum(float(r.result['cost_usd']) for r in done):.4f} for {len(done)} nights",
        ),
        ("Cost of grading", f"${sum(r.judged for r in done):.2f}"),
    ]
    fresh = [r for r in done if r.night.fresh]
    rows.insert(0, ("Nights as wanted, all", share(done, lambda r: r.right)))
    rows.insert(1, ("Nights as wanted, the fresh ones", share(fresh, lambda r: r.right)))
    text = [
        f"# What the overnight review drafts\n\nModel `{done[0].result['model']}`, grader `{JUDGE}`.\n",
        "| | |",
        "| --- | --- |",
    ]
    text += [f"| {a} | {b} |" for a, b in rows]
    for name in dict.fromkeys(r.night.name for r in done):
        some = sorted((r for r in done if r.night.name == name), key=lambda r: r.number)
        n = some[0].night
        text.append(f"\n## {name} · {share(some, lambda r: r.right)} as wanted\n")
        text += [f"> **{d}** · {w}\n" for d, w in n.answers]
        text += [f"On record: {i}, {state}, “{w}”\n" for i, (_, state, w) in enumerate(n.record, 1)]
        text.append(
            "Wanted: "
            + (
                "; ".join(
                    f"{k}{f' {i}' if i else ''}{f' “{w}”' if w else ''}" for k, i, w in n.wants
                )
                or "nothing"
            )
            + "\n"
        )
        for r in some:
            by = {f["number"]: asked(f) for f in r.drafts}
            said = [
                f"{k['kind']}{' ' + str(k['number']) if k['number'] else ''}"
                + (f": {by[k['draft']]}" if k["draft"] else "")
                for k in r.kept
            ]
            said += [f"left out: {x['why']}" for x in r.left_out]
            wrong = [d["why"] for d in r.grade["drafts"] if d["why"]]
            text.append(
                f"{r.number}. {'✓' if r.right else '✗'} "
                + (r.result["error"] or "; ".join(said) or "nothing")
                + (f" *({' '.join(wrong)})*" if wrong else "")
            )
    return "\n".join(text) + "\n"


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", help="Nights whose name contains this")
    parser.add_argument("--parallel", type=int, default=16)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if AgentSettings().model_provider != "openrouter" or not os.getenv("ANTHROPIC_API_KEY"):
        parser.error("Set MODEL_PROVIDER=openrouter and both keys. This spends money.")
    if args.output.exists():
        parser.error(f"{args.output} exists. Choose another name.")
    # The address is explicit, so a proxy set in the shell can't receive the answers.
    judge = AsyncAnthropic(base_url="https://api.anthropic.com", timeout=120, max_retries=4)
    gate = asyncio.Semaphore(args.parallel)
    runs = [
        Reading(n, i + 1)
        for i in range(args.repeat)
        for n in NIGHTS
        if not args.only or args.only in n.name
    ]

    async def play(r: Reading) -> None:
        async with gate:
            await r.play(judge)

    await asyncio.gather(*map(play, runs))
    text = report(runs)
    args.output.write_text(text, encoding="utf8", newline="\n")
    print(text.partition("\n## ")[0])


if __name__ == "__main__":
    asyncio.run(main())

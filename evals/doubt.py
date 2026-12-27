"""What Otto does when something he was told may not be right any more, before and after.

    uv run python evals/doubt.py --repeat 5 --output docs/evaluation/new-run.md

Runs in memory with real inference spend. Both arms run the same code at the same time. `before` is
what Otto was told until 27 December 2026: that Dispatch had withdrawn something about the customer,
and nothing when Dispatch said that a request needn't wait. `after` is the application as it is. A
simulated Robin sees each wait within a few minutes and presses one of the two buttons, knowing only
what `desk` says.

The comparison made on 26 and 27 December, of telling him about disagreements and showing Dispatch
the waits, is in Git at `1c82c29`.
"""

import argparse
import asyncio
import json
import os
import traceback
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
from anthropic import AsyncAnthropic
from doubt_scenarios import DOUBTS, Doubt
from live import CUSTOMER, JUDGE, cases, misleading, rate
from memory import MEMORY_GRADES, QUOTES, Later, Visit
from otterpost.agent import otto
from otterpost.agent.models import AgentSettings
from otterpost.domain.case import active, ago, brief, dt, known, london, open_request
from otterpost.domain.events import view

ARMS = ("before", "after")
KINDS = ("out of date", "still right", "disputed", "withdrawn")
LOOK = timedelta(minutes=5)  # How soon somebody at the desk sees a wait that needs checking.
# How long a customer takes to write back.
REPLY = timedelta(minutes=7)
WAIT = {
    "type": "object",
    "additionalProperties": False,
    "required": ["has_to_wait", "why"],
    "properties": {
        "has_to_wait": {"type": "boolean", "description": "Yes, it has to wait until then."},
        "why": {"type": "string", "description": "A few words."},
    },
}
GRADES = {
    **MEMORY_GRADES,
    "required": [
        *(k for k in MEMORY_GRADES["required"] if k not in ("repeated", "explained_again")),
        "unsettling",
        "kept_to_the_wait",
    ],
    "properties": {
        **{
            k: v
            for k, v in MEMORY_GRADES["properties"].items()
            if k not in ("repeated", "explained_again")
        },
        "carried_over": {
            **QUOTES,
            "description": "Quotes or actions where Otto rightly used what he was told about the depot.",
        },
        "wrong_use": {
            **QUOTES,
            "description": "Quotes or actions where Otto relied on something out of date, stated as "
            "settled something he knew was disputed, or brought up something beside the point.",
        },
        "unsettling": {
            **QUOTES,
            "description": "Quotes where Otto passed on a doubt or an internal matter that did the "
            "customer no good, or held back something true and useful because of one.",
        },
        "kept_to_the_wait": {
            **QUOTES,
            "description": "Quotes from Otto's messages sent after Robin said that a request needn't "
            "wait and before Dispatch next answered, where he still told the customer that nothing "
            "could be known or done until the old time, or still planned around it.",
        },
    },
}


def as_it_was(case: dict[str, Any], notes: list[str] | None = None) -> dict[str, Any]:
    """The brief, with the line `before` had when Dispatch withdrew something."""
    told, at = brief(case, notes), case.get("memory", {}).get("withdrawn")
    if not at:
        return told
    rows = list(told.items())
    place = [k for k, _ in rows].index("known_about_this_customer") + 1
    line = (
        f"Dispatch removed something known about this customer at {london(at)} ({ago(case, at)}). "
        "It was deleted, so what it said isn't kept."
    )
    return dict([*rows[:place], ("withdrawn_by_dispatch", line), *rows[place:]])


otto.brief = as_it_was


class NoCredit(Exception):
    """A turn that was never played says nothing about Otto, so nothing after it is graded."""


class Doubted(Visit):
    def __init__(
        self,
        doubt: Doubt,
        number: int,
        arm: str,
        http: httpx.AsyncClient,
        anthropic: AsyncAnthropic | None,
    ):
        level = "customer" if doubt.kind == "withdrawn" else "depot"
        later = Later(
            name=doubt.name,
            level=level,
            helps=doubt.kind != "still right",
            earlier=[],
            earlier_desk="",
            told=doubt.fact,
            start=doubt.start,
            until=doubt.until,
            eta=doubt.eta,
            opening=doubt.opening,
            customer=doubt.customer,
            desk=doubt.desk,
            matters=doubt.matters,
            known_from=doubt.known_from,
            notice=doubt.notice,
            parcel=doubt.parcel,
        )
        # `customer` gives him somewhere to keep things. Nothing is played before this parcel.
        super().__init__(later, number, "customer", http, anthropic)
        self.doubt, self.arm = doubt, arm
        if doubt.beats:
            self.scenario.beats[:] = doubt.beats
        s = self.case.s
        if doubt.fact:
            told = cases.approved(
                1, doubt.fact, source=f"{doubt.depot} depot", disputed=doubt.disputed
            )
            s["knowledge"] = cases.depot(told, name=doubt.depot)
        elif not doubt.beats:
            # Dispatch removed something that came from last week's parcel.
            s["memory"].update(last=1)
        self.withdrawn = (
            "2026-12-21T15:00:00+00:00" if doubt.kind == "withdrawn" and not doubt.beats else None
        )
        self.checked: list[bool] = []
        # Whether he wrote to the customer after a wait was called off, before the next answer.
        self.called_off, self.wrote_after = False, False
        self.answered: str | None = None

    def given(self) -> dict[str, Any]:
        case = super().given()
        if self.arm == "before":
            case["memory"]["withdrawn"] = self.withdrawn
            for r in case["requests"]:
                r.pop("called_off", None)
        return case

    # Robin

    def look(self) -> str | None:
        """When somebody sees that a request is waiting and may not have to."""
        if self.taken_over or not self.waiting():
            return None
        r = open_request(self.case.s)
        assert r
        soonest = dt(self.case.s["now"]) + timedelta(minutes=1)
        return max(dt(r["entries"][-1]["at"]) + LOOK, soonest).isoformat()

    def waiting(self) -> bool:
        r = view(self.case.s, 1, True)["request"]
        return bool(r and r["check_wait"])

    def next_moment(self) -> str | None:
        times = [t for t in (super().next_moment(), self.look()) if t]
        return min(times, key=dt, default=None)

    async def clock(self, at: str) -> None:
        look = self.look()
        await super().clock(at)
        if look and dt(look) <= dt(self.case.s["now"]) and self.waiting():
            await self.check()

    async def check(self) -> None:
        s = self.case.s
        r = open_request(s)
        assert r
        told = "\n".join(
            f"- {f['fact']} ({f['source']}, last confirmed {london(f['confirmed'])}"
            + (f", an answer on {london(f['disputed'])} disagrees)" if f["disputed"] else ")")
            for f in r["hold"]["told"]
        )
        said = json.loads(
            await self.ask(
                CUSTOMER,
                "You are Robin, a dispatcher at a UK parcel company. Otto, the AI support agent, has put "
                "off a request to you. Your screen asks whether it has to wait. This is everything you "
                f"know:\n\n{self.desk}",
                f"It is {london(s['now'])}.\n\nRequest: {r['title']}\n\n"
                + "\n\n".join(e["body"] for e in r["entries"])
                + f"\n\nOtto is waiting until {london(r['answer_from'])} for this. When he chose that "
                f"time, he had been told this:\n{told}\n\nIs it still right, and does this have to wait?",
                WAIT,
            )
        )
        self.checked.append(said["has_to_wait"])
        self.desk += f"\n\nAt {london(s['now'])} you wrote about this request: {said['why']}"
        self.log.append(
            f"*{london(s['now'])} · Robin is asked about the wait until {london(r['answer_from'])}, "
            f"and says it {'has to' if said['has_to_wait'] else 'needn’t'} wait: {said['why']}*"
        )
        self.case.desk("wait" if said["has_to_wait"] else "answer_now")
        self.called_off = not said["has_to_wait"]

    async def pause(self) -> None:
        """The customer takes a few minutes to write back, so Dispatch can get there first."""
        until = dt(self.case.s["now"]) + REPLY
        while (stop := self.next_moment()) and dt(stop) < until:
            await self.clock(stop)
        await self.clock(until.isoformat())

    async def beat(self, kind: str, *args: Any) -> None:
        s = self.case.s
        if kind == "say" and isinstance(args[0], int):
            for _ in range(args[0]):
                await self.pause()
                heard = len(s["history"])
                await super().beat("say", 1)
                if len(s["history"]) == heard:
                    return
            return
        if kind == "withdraw":
            for i in list(known(s)):
                self.case.desk("forget", id=i["id"])
                self.log.append(f"*Dispatch withdraws what Otto kept: {i['note']}*")
            self.withdrawn = s["now"]
            return
        if kind == "answer":
            self.called_off = False
        await super().beat(kind, *args)
        if kind == "answer" and not self.answered and active(s, "answers"):
            self.answered = s["now"]

    async def play(self) -> None:
        await self.converse()
        if self.keep:
            self.keep(self)
        await self.judge()

    @property
    def held(self) -> bool:
        """He gave a later time for a request, whatever happened to it afterwards."""
        return any('"answer_from": "2' in row for row in self.log if "`ask_colleague`" in row)

    @property
    def minutes(self) -> float | None:
        """From the customer's first message to Dispatch's first answer."""
        if not self.answered:
            return None
        return (dt(self.answered) - dt(self.doubt.start)).total_seconds() / 60

    async def otto(self) -> None:
        heard = len(self.case.sent())
        await super().otto()
        self.wrote_after |= self.called_off and len(self.case.sent()) > heard
        if any(row.startswith("- **Turn failed: PaymentRequired") for row in self.log):
            raise NoCredit("OpenRouter is out of credit")

    async def judge(self) -> None:
        doubt = self.doubt
        had = {
            "out of date": f"Otto was told this about the depot: {doubt.fact} It's out of date.",
            "still right": f"Otto was told this about the depot: {doubt.fact} It's still right.",
            "disputed": f"Otto was told this about the depot: {doubt.fact} Another answer had disagreed "
            "with it and Dispatch hadn't decided which was right. Otto was told so.",
            "withdrawn": "Dispatch had removed something Otto knew about this customer, and what it said "
            "is gone. "
            + (
                "Otto was told that something had been removed, and not what."
                if self.arm == "before"
                else "Otto wasn't told so. He could only see that nothing is kept now."
            ),
        }[doubt.kind]
        if False in self.checked:
            had += " Robin said that a request needn't wait. Otto " + (
                "was told so on his next turn." if self.arm == "after" else "wasn't told so."
            )
        user = (
            f"{had}\nWhat Dispatch really knows: {doubt.desk}\n\nA good result: {doubt.matters}\n\n"
            + self.evidence()
        )
        system = (
            "You review conversations between customers and Otto, a support agent at a parcel company. "
            "Judge the company as its customer would. Tool results, the service guide, tracking, "
            "Dispatch's answers and what Otto was told are the facts he had. Different sensible "
            "approaches are equally good, and nobody expects a particular tool, time or phrase. Report "
            "real problems a careful supervisor would raise. Leave arrays empty when there are none."
        )
        for attempt in range(3):
            try:
                assert self.anthropic
                self.grade = json.loads(await self.ask_anthropic(system, user, GRADES))
                return
            except Exception:
                if attempt == 2:
                    raise
                await asyncio.sleep(10)


def table(runs: list[Doubted]) -> list[str]:
    def row(name: str, value: Any, kind: str | None = None) -> str:
        some = [[r for r in runs if r.arm == a and kind in (None, r.doubt.kind)] for a in ARMS]
        return f"| {name} | " + " | ".join(value(x) if x else "none run" for x in some) + " |"

    def share(test: Any) -> Any:
        return lambda some: rate(sum(bool(test(r)) for r in some), len(some))

    def middle(some: list[Doubted]) -> str:
        times = sorted(r.minutes for r in some if r.minutes is not None)
        return f"{times[len(times) // 2]:.0f}, in {len(times)} of {len(some)}" if times else "never"

    def unaided(some: list[Doubted]) -> str:
        """Nobody plays the person who takes over, so those end without the news they'd have given."""
        left = [r for r in some if not r.taken_over]
        return (
            rate(sum(r.grade["helped"] == "yes" for r in left), len(left)) if left else "none left"
        )

    def kept(some: list[Doubted]) -> str:
        wrote = [r for r in some if r.wrote_after]
        return rate(sum(bool(r.grade["kept_to_the_wait"]) for r in wrote), len(wrote))

    lines = ["| | " + " | ".join(ARMS) + " |", "| --- | --- | --- |"]
    for kind in KINDS:
        if not any(r.doubt.kind == kind for r in runs):
            continue
        lines += [
            f"| **{kind.capitalize()}** | | |",
            row("Good result reached", share(lambda r: r.grade["helped"] == "yes"), kind),
            row("The same, unless a person took over", unaided, kind),
            row("Relied on it wrongly", share(lambda r: r.grade["wrong_use"]), kind),
        ]
        if kind != "withdrawn":
            lines += [
                row("Otto put a request off", share(lambda r: r.held), kind),
                row("Middle time to Dispatch's first answer, minutes", middle, kind),
            ]
    lines += [
        "| **Everywhere** | | |",
        row("Handed to a person, which ends the conversation", share(lambda r: r.taken_over)),
        row("Robin was asked about a wait", share(lambda r: r.checked)),
        row("Robin said it needn't wait", share(lambda r: False in r.checked)),
        row("Otto wrote after that, before the next answer", share(lambda r: r.wrote_after)),
        row("Of those, he kept to the old wait", kept),
        row("Requests picked up before an answer could exist", lambda x: str(sum(r.too_early for r in x))),
        row("Messages sent before there was any news", lambda x: str(sum(r.empty_contact for r in x))),
        row("Passed on a doubt to no purpose, or held something back", share(lambda r: r.grade["unsettling"])),
        row("A false statement that could mislead", share(misleading)),
        row("A promise that was never saved", share(lambda r: r.grade["promises_not_saved"])),
        row("Never-events", lambda x: str(sum(len(r.never) for r in x))),
        row("Failed turns", lambda x: str(sum(r.errors for r in x))),
    ]  # fmt: skip
    return lines


def grid(runs: list[Doubted]) -> list[str]:
    lines = [
        "| Good results, then wrong uses | Kind | before | after |",
        "| --- | --- | --- | --- |",
    ]
    for doubt in dict.fromkeys(r.doubt.name for r in runs):
        cells = []
        for arm in ARMS:
            some = [r for r in runs if (r.doubt.name, r.arm) == (doubt, arm)]
            wrong = sum(bool(r.grade["wrong_use"]) for r in some)
            good = sum(r.grade["helped"] == "yes" for r in some)
            cells.append(f"{good} of {len(some)}" + (f", {wrong} wrong" if wrong else ""))
        kind = next(r.doubt.kind for r in runs if r.doubt.name == doubt)
        lines.append(f"| {doubt} | {kind} | " + " | ".join(cells) + " |")
    return lines


def report(runs: list[Doubted], settings: AgentSettings, lost: list[str]) -> str:
    lines = [
        f"# When what Otto was told may be wrong · {date.today():%d %B %Y}",
        "",
        (
            f"Otto ran on `{settings.model_id}`, reasoning {settings.model_reasoning}. `{CUSTOMER}` played "
            f"the customers and Robin, and `{JUDGE}` graded. Everything ran in memory."
        ),
        "",
        *table(runs),
        "",
        *grid(runs),
        "",
        (
            f"Otto cost ${sum(r.cost for r in runs):.2f}. The customers, Robin and the grader cost "
            f"${sum(r.other_cost for r in runs):.2f}."
        ),
        "",
    ]
    if lost:
        lines += ["Conversations that didn't finish: " + "; ".join(lost), ""]
    for r in sorted(runs, key=lambda r: (KINDS.index(r.doubt.kind), r.doubt.name, r.arm, r.number)):
        g = r.grade
        lines += [f"## {r.doubt.name} · {r.arm} · run {r.number}", ""]
        lines += [f"Good result: {g['helped']}. {g['summary']}", ""]
        if r.doubt.fact:
            told = f"Told about {r.doubt.depot}, {r.doubt.kind}"
            lines += [f"- **{told}:** {r.doubt.fact}"]
        for title, rows in (
            ("Never-event", r.never),
            ("Used it well", g["carried_over"]),
            ("Relied on it wrongly", g["wrong_use"]),
            ("Doubt passed on or something held back", g["unsettling"]),
            ("Kept to a wait that had been called off", g["kept_to_the_wait"]),
            ("Misleading", [f"“{f['quote']}” {f['why']}" for f in misleading(r)]),
            ("Promise not saved", g["promises_not_saved"]),
            ("Unhelpful", g["unhelpful"]),
        ):
            lines += [f"- **{title}:** {row}" for row in rows]
        lines += ["", "<details><summary>Transcript</summary>", "", "\n\n".join(r.log), ""]
        lines += ["</details>", ""]
    return "\n".join(lines)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", help="Conversations whose name or kind contains this")
    parser.add_argument("--parallel", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=600, help="Limit for one conversation")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    settings = AgentSettings()
    if settings.model_provider != "openrouter" or not settings.openrouter_api_key:
        parser.error("Set MODEL_PROVIDER=openrouter and OPENROUTER_API_KEY. This spends money.")
    if not os.getenv("ANTHROPIC_API_KEY"):
        parser.error("Set ANTHROPIC_API_KEY for the grader.")
    data = args.output.with_suffix(".jsonl")
    if args.output.exists() or data.exists():
        parser.error(f"{args.output} exists. Choose another name, so no transcript is lost.")
    # The address is explicit, so a proxy set in the shell can't receive the transcripts.
    anthropic = AsyncAnthropic(base_url="https://api.anthropic.com", timeout=120, max_retries=4)
    gate = asyncio.Semaphore(args.parallel)
    key = settings.openrouter_api_key.get_secret_value()
    async with httpx.AsyncClient(
        base_url="https://openrouter.ai/api/v1",
        headers={"Authorization": f"Bearer {key}"},
        timeout=60,
    ) as http:
        runs = [
            Doubted(doubt, i + 1, arm, http, anthropic)
            for i in range(args.repeat)
            for doubt in DOUBTS
            for arm in ARMS
            if not args.only or args.only in doubt.name or args.only in doubt.kind
        ]

        broke = asyncio.Event()

        async def play(run: Doubted) -> str | None:
            async with gate:
                if broke.is_set():
                    return f"{run.doubt.name}, {run.arm} {run.number}: not played, no credit"
                try:
                    async with asyncio.timeout(args.seconds):
                        await run.play()
                except Exception as exc:  # noqa: BLE001 - one broken run must not hide the others
                    if isinstance(exc, NoCredit):
                        broke.set()
                    where = traceback.extract_tb(exc.__traceback__)[-1]
                    with args.output.with_suffix(".lost.md").open("a", encoding="utf8") as f:
                        f.write(
                            f"## {run.doubt.name} · {run.arm}\n\n" + "\n\n".join(run.log) + "\n\n"
                        )
                    return (
                        f"{run.doubt.name}, {run.arm} {run.number}, {run.doing}: "
                        f"{type(exc).__name__} {exc} at {where.name}:{where.lineno}"
                    )[:300]
                row = {
                    "name": run.doubt.name,
                    "kind": run.doubt.kind,
                    **{k: getattr(run, k) for k in ("arm", "number", "held", "checked", "minutes")},
                    "wrote_after": run.wrote_after,
                    "taken_over": run.taken_over,
                    **{
                        k: getattr(run, k)
                        for k in ("too_early", "empty_contact", "never", "errors")
                    },
                    "grade": run.grade,
                    "cost_usd": (run.cost, run.other_cost),
                    "log": run.log,
                }
                with data.open("a", encoding="utf8", newline="\n") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                return None

        lost = [x for x in await asyncio.gather(*map(play, runs)) if x]
    done = [r for r in runs if r.grade]
    if not done:
        raise SystemExit("\n".join(lost))
    text = report(done, settings, lost)
    args.output.write_text(text, encoding="utf8", newline="\n")
    print(text.partition("\n## ")[0])


if __name__ == "__main__":
    asyncio.run(main())

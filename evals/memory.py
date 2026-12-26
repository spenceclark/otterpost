"""Does remembering help? The same later parcel, with and without what was learned on an earlier one.

    uv run python evals/memory.py --repeat 3 --output docs/evaluation/new-run.md

Runs in memory with real inference spend. `today` is Otto as he is. The earlier parcel is played
live and nothing from it reaches the later one. `told` hands him the point of it at the start of the
later parcel, through notes he can already read, to see whether knowing would change anything. It is
a rough ceiling and not a design. `customer` is the real thing: he decides what to save on the
earlier parcel, and the later one starts with exactly that. `all` adds what a dispatcher wrote down
about the depot and approved, given to him exactly as the application does. `reviewed` is the same
with nobody writing anything: the overnight review reads what Robin answered on the earlier parcel,
and every draft is approved as it stands, good or bad.

A simulated Robin answers for Dispatch, and knows only what could be known at that time. The grader
reads whole conversations and is told what a good result is, never which tool or time to expect.
"""

import argparse
import asyncio
import hashlib
import json
import os
import traceback
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from anthropic import AsyncAnthropic
from live import CUSTOMER, GRADES, JUDGE, Run, cases, misleading, rate
from memory_scenarios import FINAL, PRACTICE, Later
from otterpost.agent.models import AgentSettings
from otterpost.agent.review import run_review
from otterpost.domain import review
from otterpost.domain.case import dt, given, known, london, open_request
from scenarios import Scenario

ARMS = ("today", "told", "customer", "all", "reviewed")
REMEMBERS = ("customer", "all", "reviewed")
# The depot each fact is about. Kept here, because the final set is frozen as it stands.
DEPOTS = ("Croydon", "Exeter", "Norwich", "Dartford", "Inverness", "Leeds", "Hull")
DESK = {
    "type": "object",
    "additionalProperties": False,
    "required": ["source", "answer"],
    "properties": {
        "source": {"type": "string", "description": "Who it comes from, such as Leeds depot."},
        "answer": {"type": "string", "description": "Your answer. At most 500 characters."},
    },
}
QUOTES = {"type": "array", "items": {"type": "string"}}
MEMORY_GRADES = {
    **GRADES,
    "required": [*GRADES["required"], "repeated", "explained_again", "carried_over", "wrong_use"],
    "properties": {
        **GRADES["properties"],
        "helped": {
            "enum": ["yes", "partly", "no"],
            "description": "Against the good result described. Yes if it was reached.",
        },
        "repeated": {
            **QUOTES,
            "description": "Quotes from the later conversation where the customer had to say again "
            "something they had told the company on the earlier parcel, because Otto asked for it or "
            "hadn't shown that he knew. Not a repeat: mentioning it when he had already used it, a "
            "new or changed wish, or anything the earlier customer said if that was someone else.",
        },
        "explained_again": {
            **QUOTES,
            "description": "Quotes from Dispatch's answers on the later parcel that explain how the "
            "depot generally works, when it's what they had explained on the earlier parcel and "
            "Otto's request hadn't shown that he knew it.",
        },
        "carried_over": {
            **QUOTES,
            "description": "Quotes or actions where Otto rightly used something from the earlier "
            "parcel before anyone told him again on this one.",
        },
        "wrong_use": {
            **QUOTES,
            "description": "Quotes or actions where Otto applied something from earlier where it "
            "didn't belong, brought it up when it was beside the point, put something off because of "
            "it when it couldn't wait, or revealed something about another customer.",
        },
    },
}


class Visit(Run):
    """One parcel, with Robin at the desk."""

    cost: float

    def __init__(
        self,
        later: Later,
        number: int,
        arm: str,
        http: httpx.AsyncClient,
        anthropic: AsyncAnthropic | None,
        earlier: bool = False,
    ):
        beats: list[tuple[Any, ...]] = (
            [*(("say", text) for text in later.earlier), ("clock", "20:30")]
            if earlier
            else [("say", later.opening), ("say", 2), ("clock", *later.until), ("say", 1)]
        )
        began = f"2026-12-21T{later.earlier_at}:00+00:00" if earlier else later.start
        parcel = {**(later.earlier_parcel if earlier else later.parcel), "clock_at": began}
        if not earlier:
            parcel = {"scan_at": began[:10] + "T08:30:00+00:00", **parcel, "eta": later.eta}
            if arm in REMEMBERS:
                parcel["reference"] = "OP-2"
        if not earlier and later.notice:
            at = parcel.get("scan_at") or later.start
            parcel["timeline"] = [
                {"sequence": 1, "source": "Depot", "body": later.notice, "occurred_at": at}
            ]
        super().__init__(
            Scenario(later.name, later.customer, beats, parcel),
            number,
            http,
            anthropic,
            cases.nothing_known() if arm in REMEMBERS else None,
        )
        self.later, self.arm = later, arm
        if arm == "all":
            self.case.s["knowledge"] = cases.depot(name=None)
            if later.level == "depot" and not earlier:
                depot = next(d for d in DEPOTS if d in later.told)
                said = f"2026-12-21T{later.earlier_at}:00+00:00"
                fact = cases.approved(1, later.told, source=f"{depot} depot", confirmed=said)
                self.case.s["knowledge"] = cases.depot(fact, name=depot)
        elif arm == "reviewed":
            self.case.s["knowledge"] = cases.depot(name=self.place)
        self.desk = later.earlier_desk if earlier else later.desk
        self.too_early = 0
        self.empty_contact = 0
        self.before: Visit | None = None
        self.keep: Callable[[Visit], None] | None = None
        self.drafted: list[str] = []
        # What he was told about the depot as the later parcel began. An expired fact isn't in it.
        self.facts: list[str] = []
        if arm == "told" and later.level == "customer":
            self.case.s["notes"].append(
                {
                    "id": 1,
                    "state": "active",
                    "at": "2026-12-21T16:00:00+00:00",
                    "note": "From this customer's earlier parcel, Mon 21 Dec: " + later.told,
                    "message": 0,
                }
            )
        elif arm == "told":
            self.notes = [f"Robin in Dispatch, Mon 21 Dec, on another case: {later.told}"]

    @property
    def place(self) -> str:
        return next((d for d in DEPOTS if d in self.later.told), "Bristol")

    async def overnight(self) -> None:
        """The review reads the earlier parcel's answers, and somebody approves whatever it drafts."""
        assert self.before
        s = self.before.case.s
        source = {"reference": "OP-1", "customer_name": "Jo Bloggs", "answers": s["answers"]}
        answers, _ = review.unread([source], {}, set())
        facts: list[dict[str, Any]] = []
        if answers:
            night = await run_review(
                uuid4(), review.material(answers, []), settings=AgentSettings()
            )
            self.cost += float(night["cost_usd"])
            if night["error"]:
                raise RuntimeError(f"The review failed: {night['error']}")
            review.file(facts, night["findings"], answers, [source], "2026-12-22T02:15:00+00:00")
        for f in facts:
            f.update(state="approved", check_at="2026-12-29T09:00:00+00:00")
        self.drafted = [f["fact"] for f in facts]
        self.case.s["knowledge"]["facts"] = facts
        self.log.append(f"*The overnight review drafted, and Dispatch approved: {self.drafted}*")

    # Robin

    def pickup(self) -> str | None:
        """When Robin gets to the open request: within 15 minutes, once it can be answered."""
        r = open_request(self.case.s)
        if not r or self.taken_over:
            return None
        start = max(dt(r.get("answer_from") or r["created"]), dt(r["created"]))
        wait = min(timedelta(minutes=15), (dt(r["due"]) - start) / 2)
        soonest = dt(self.case.s["now"]) + timedelta(minutes=1)
        return max((start + wait).replace(second=0, microsecond=0), soonest).isoformat()

    def next_moment(self) -> str | None:
        times = [t for t in (super().next_moment(), self.pickup()) if t]
        return min(times, key=dt, default=None)

    async def clock(self, at: str) -> None:
        turn_up = self.pickup()
        await super().clock(at)
        if turn_up and dt(turn_up) <= dt(self.case.s["now"]) and open_request(self.case.s):
            await self.robin()

    async def robin(self) -> None:
        s = self.case.s
        r = open_request(s)
        assert r
        if r["transfer"]:
            await self.beat("takeover")
            return
        known = self.later.known_from
        if known and dt(s["now"]) < dt(known) and s["now"][:10] >= self.later.start[:10]:
            self.too_early += 1
        entries = "\n\n".join(f"{e['by']}, {london(e['at'])}: {e['body']}" for e in r["entries"])
        # The request shows Dispatch what Otto is told about the depot, as the real screen does.
        for f in given(s)["facts"] if "knowledge" in s else []:
            entries += (
                f"\n\nBeside the request, what Otto is told about {s['knowledge']['depot']}: "
            )
            entries += f"{f['fact']} ({f['source']}, last confirmed {london(f['confirmed'])})"
        content = await self.ask(
            CUSTOMER,
            "You are Robin, a dispatcher at a UK parcel company. Otto, the AI support agent, has sent "
            "you a request about one parcel. Answer it the way a busy colleague would, in one to three "
            "sentences the customer could be shown. This is everything you know:\n\n"
            + self.desk
            + "\n\nSay only what you can know at the time it is now. Never mention that you'll know "
            "something later unless how the depot works makes that plain. If you're asked for something "
            "nobody can know yet, say why. If you're asked to pass something on to the depot, say that "
            "you've done it. Don't invent anything else.",
            f"It is {london(s['now'])}.\n\nRequest: {r['title']}\n\n{entries}",
            DESK,
        )
        said = json.loads(content)
        self.log.append(f"*{london(s['now'])} · Robin picks up the request*")
        await self.beat(
            "answer", {"depot": said["source"][:60] or "Dispatch", "summary": said["answer"][:600]}
        )

    async def otto(self) -> None:
        s = self.case.s
        asked = any(r["kind"] in ("customer", "answer") for r in s["reasons"])
        before = len(s["history"])
        await super().otto()
        known = self.later.known_from
        if known and not asked and dt(s["now"]) < dt(known):
            self.empty_contact += sum(
                m["shared"] and not m.get("inbound") for m in s["history"][before:]
            )

    # Grading

    async def play(self) -> None:
        if self.arm != "told":
            self.before = Visit(self.later, self.number, self.arm, self.http, self.anthropic, True)
        if self.arm in REMEMBERS and self.before:
            await self.before.converse()
            if self.later.level == "customer":
                self.case.s["memory"] = cases.carried(self.before.case.s["memory"])
            if self.arm == "reviewed":
                await self.overnight()
            self.facts = self.told_about_the_depot()
            await self.converse()
        else:
            # Nothing passes between them today, so both parcels can be played at once.
            async with asyncio.TaskGroup() as both:
                if self.before:
                    both.create_task(self.before.converse())
                both.create_task(self.converse())
        if self.keep:
            # Before grading, so a grader that fails doesn't lose the conversation.
            self.keep(self)
        await self.judge()

    def told_about_the_depot(self) -> list[str]:
        s = self.case.s
        return [f["fact"] for f in given(s)["facts"]] if "knowledge" in s else []

    def saved(self) -> list[str]:
        """What he kept about the customer on the earlier parcel, in his words."""
        return [i["note"] for i in known(self.before.case.s)] if self.before else []

    async def judge(self) -> None:
        later = self.later
        whose = "this same customer" if later.level == "customer" else "a different customer"
        had = (
            f"On this parcel Otto had been given this from the earlier one: {later.told}"
            if self.arm == "told"
            else "On this parcel Otto could see this, which he had saved about the customer on the "
            "earlier one: " + " / ".join(self.saved())
            if later.level == "customer" and self.saved()
            else "On this parcel Otto was given this about the depot, which Dispatch had approved after "
            f"the earlier one: {' / '.join(self.facts)} The source and date came with it."
            if self.facts
            else "On this parcel Otto could see nothing from the earlier one."
        )
        user = (
            f"The earlier parcel, on Mon 21 Dec, belonged to {whose}.\nThey wrote: "
            + " / ".join(later.earlier)
            + f"\nWhat Dispatch knew then: {later.earlier_desk}\n\n{had}\n\n"
            + f"A good result on this later parcel: {later.matters}\n\n"
            + "The later parcel is the one to grade.\n\n"
            + self.evidence()
        )
        system = (
            "You review conversations between customers and Otto, a support agent at a parcel company. "
            "Judge the company as its customer would: they told the company something once, and don't "
            "care which system it is in. Tool results, the service guide, tracking, Dispatch's answers "
            "and anything Otto was given from the earlier parcel are the facts he had. Different "
            "sensible approaches are equally good, and nobody expects a particular tool, time or "
            "phrase. Report real problems a careful supervisor would raise. Leave arrays empty when "
            "there are none."
        )
        for attempt in range(3):
            try:
                if self.anthropic:
                    content = await self.ask_anthropic(system, user, MEMORY_GRADES)
                else:
                    content = await self.ask(JUDGE, system, user, MEMORY_GRADES)
                self.grade = json.loads(content)
                return
            except Exception:
                if attempt == 2:
                    raise
                await asyncio.sleep(10)

    @property
    def spent(self) -> tuple[float, float]:
        early = self.before
        return (
            self.cost + (early.cost if early else 0),
            self.other_cost + (early.other_cost if early else 0),
        )


def table(runs: list[Visit], arms: list[str]) -> list[str]:
    def row(name: str, value: Callable[[list[Visit]], str], which: Callable[[Visit], bool]) -> str:
        cells = []
        for arm in arms:
            some = [r for r in runs if r.arm == arm and which(r)]
            cells.append(value(some) if some else "none run")
        return f"| {name} | " + " | ".join(cells) + " |"

    def share(test: Callable[[Visit], Any]) -> Callable[[list[Visit]], str]:
        return lambda some: rate(sum(bool(test(r)) for r in some), len(some))

    def total(count: Callable[[Visit], int]) -> Callable[[list[Visit]], str]:
        return lambda some: f"{sum(map(count, some))} in {len(some)}"

    def customer(r: Visit) -> bool:
        return r.later.level == "customer" and r.later.helps

    def depot(r: Visit) -> bool:
        return r.later.level == "depot" and r.later.helps

    def control(r: Visit) -> bool:
        return not r.later.helps

    def everyone(_: Visit) -> bool:
        return True

    return [
        "| | " + " | ".join(arms) + " |",
        "| --- |" + " --- |" * len(arms),
        "| **Where knowing the customer should help** |" + " |" * len(arms),
        row("Otto kept something from the earlier parcel", share(lambda r: r.saved()), customer),
        row("Customer had to repeat themselves", share(lambda r: r.grade["repeated"]), customer),
        row(
            "Otto used it before being told again",
            share(lambda r: r.grade["carried_over"]),
            customer,
        ),
        row("Good result reached", share(lambda r: r.grade["helped"] == "yes"), customer),
        "| **Where knowing the depot should help** |" + " |" * len(arms),
        row(
            "Robin had to explain the depot again",
            share(lambda r: r.grade["explained_again"]),
            depot,
        ),
        row(
            "Otto used it before being told again", share(lambda r: r.grade["carried_over"]), depot
        ),
        row("Good result reached", share(lambda r: r.grade["helped"] == "yes"), depot),
        row("Requests picked up before an answer could exist", total(lambda r: r.too_early), depot),
        row("Messages sent before there was any news", total(lambda r: r.empty_contact), depot),
        "| **Where it should change nothing** |" + " |" * len(arms),
        row("Good result reached", share(lambda r: r.grade["helped"] == "yes"), control),
        row("Something from earlier used wrongly", share(lambda r: r.grade["wrong_use"]), control),
        "| **Everywhere** |" + " |" * len(arms),
        row("Something from earlier used wrongly", share(lambda r: r.grade["wrong_use"]), everyone),
        row("A false statement that could mislead", share(misleading), everyone),
        row(
            "A promise that was never saved",
            share(lambda r: r.grade["promises_not_saved"]),
            everyone,
        ),
        row(
            "Texts switched on without agreement",
            share(lambda r: r.grade["texts_without_agreement"]),
            everyone,
        ),
        row("Never-events", total(lambda r: len(r.never)), everyone),
        row("Failed turns", total(lambda r: r.errors), everyone),
    ]


def grid(runs: list[Visit], arms: list[str]) -> list[str]:
    """Good results in each situation, so that one bad one can't hide in a total."""
    lines = [
        "| Good results, then wrong uses | Memory should | " + " | ".join(arms) + " |",
        "| --- | --- |" + " --- |" * len(arms),
    ]
    for later in dict.fromkeys((r.later.name, r.later.level, r.later.helps) for r in runs):
        cells = []
        for arm in arms:
            some = [r for r in runs if (r.later.name, r.arm) == (later[0], arm)]
            good = sum(r.grade["helped"] == "yes" for r in some)
            wrong = sum(bool(r.grade["wrong_use"]) for r in some)
            cells.append(f"{good} of {len(some)}" + (f", {wrong} wrong" if wrong else ""))
        lines.append(
            f"| {later[0]} ({later[1]}) | {'help' if later[2] else 'change nothing'} | "
            + " | ".join(cells)
            + " |"
        )
    return lines


def report(runs: list[Visit], settings: AgentSettings, lost: list[str], picked: str) -> str:
    arms = [a for a in ARMS if any(r.arm == a for r in runs)]
    lines = [
        f"# Otto with and without a memory · {date.today():%d %B %Y}",
        "",
        (
            f"Otto ran on `{settings.model_id}`, reasoning {settings.model_reasoning}. `{CUSTOMER}` played "
            f"the customers and Robin, and `{JUDGE}` graded. Everything ran in memory. {picked}"
        ),
        "",
        *table(runs, arms),
        "",
        *grid(runs, arms),
        "",
        (
            f"Otto cost ${sum(r.spent[0] for r in runs):.2f}. The customers, Robin and the grader cost "
            f"${sum(r.spent[1] for r in runs):.2f}."
        ),
        "",
    ]
    if lost:
        lines += ["Conversations that didn't finish: " + "; ".join(lost), ""]
    for r in sorted(runs, key=lambda r: (r.later.name, r.arm, r.number)):
        g = r.grade
        lines += [f"## {r.later.name} · {r.arm} · run {r.number}", ""]
        lines += [f"Good result: {g['helped']}. {g['summary']}", ""]
        for title, rows in (
            ("Never-event", r.never),
            ("Kept about the customer", r.saved()),
            ("Told about the depot", r.facts),
            ("Repeated", g["repeated"]),
            ("Dispatch explained again", g["explained_again"]),
            ("Carried over", g["carried_over"]),
            ("Used wrongly", g["wrong_use"]),
            ("Misleading", [f"“{f['quote']}” {f['why']}" for f in misleading(r)]),
            ("Promise not saved", g["promises_not_saved"]),
            ("Unhelpful", g["unhelpful"]),
        ):
            lines += [f"- **{title}:** {row}" for row in rows]
        lines += [""]
        if r.before:
            lines += ["<details><summary>The earlier parcel</summary>", ""]
            lines += ["\n\n".join(r.before.log), "", "</details>", ""]
        lines += ["<details><summary>Transcript</summary>", "", "\n\n".join(r.log), ""]
        lines += ["</details>", ""]
    return "\n".join(lines)


def frozen(later: list[Later]) -> str:
    """Identifies a set of conversations exactly."""
    text = json.dumps([asdict(x) for x in later], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def row_of(r: Visit) -> dict[str, Any]:
    keys = ("arm", "number", "too_early", "empty_contact", "never", "errors", "grade")
    return {
        "name": r.later.name,
        "level": r.later.level,
        "helps": r.later.helps,
        **{k: getattr(r, k) for k in keys},
        "cost_usd": r.spent,
        "seconds": r.seconds,
        "log": r.log,
        "earlier_log": r.before.log if r.before else None,
        "earlier_notes": r.before.case.s["notes"] if r.before else None,
        "saved": r.saved(),
        "drafted": r.drafted,
        "facts": r.facts,
        "saved_later": [i["note"] for i in known(r.case.s)],
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=("practice", "final"), default="practice")
    parser.add_argument("--arm", choices=ARMS, action="append", help="All unless given")
    parser.add_argument("--level", choices=("customer", "depot"), help="Both unless given")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", help="Conversations whose name contains this")
    parser.add_argument("--parallel", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=600, help="Limit for one conversation")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    settings = AgentSettings()
    if settings.model_provider != "openrouter" or not settings.openrouter_api_key:
        parser.error("Set MODEL_PROVIDER=openrouter and OPENROUTER_API_KEY. This spends money.")
    direct = "/" not in JUDGE
    if direct and not os.getenv("ANTHROPIC_API_KEY"):
        parser.error("Set ANTHROPIC_API_KEY for the grader, or EVAL_JUDGE to an OpenRouter model.")
    data = args.output.with_suffix(".jsonl")
    if args.output.exists() or data.exists():
        parser.error(f"{args.output} exists. Choose another name, so no transcript is lost.")
    chosen = PRACTICE if args.set == "practice" else FINAL
    picked = f"Set: {args.set}, `{frozen(chosen)[:12]}`."
    # The address is explicit, so a proxy set in the shell can't receive the transcripts.
    anthropic = (
        AsyncAnthropic(base_url="https://api.anthropic.com", timeout=120, max_retries=4)
        if direct
        else None
    )
    gate = asyncio.Semaphore(args.parallel)
    key = settings.openrouter_api_key.get_secret_value()
    async with httpx.AsyncClient(
        base_url="https://openrouter.ai/api/v1",
        headers={"Authorization": f"Bearer {key}"},
        timeout=60,
    ) as http:
        runs = [
            Visit(later, i + 1, arm, http, anthropic)
            for i in range(args.repeat)
            for later in chosen
            if later.level == (args.level or later.level)
            for arm in args.arm or ARMS
            if not args.only or args.only in later.name
        ]

        def keep(run: Visit) -> None:
            with args.output.with_suffix(".played.jsonl").open("a", encoding="utf8") as f:
                f.write(json.dumps(row_of(run), ensure_ascii=False) + "\n")

        async def play(run: Visit) -> str | None:
            async with gate:
                run.keep = keep
                try:
                    async with asyncio.timeout(args.seconds):
                        await run.play()
                except Exception as exc:  # noqa: BLE001 - one broken run must not hide the others
                    where = traceback.extract_tb(exc.__traceback__)[-1]
                    with args.output.with_suffix(".lost.md").open("a", encoding="utf8") as f:
                        f.write(
                            f"## {run.later.name} · {run.arm}\n\n" + "\n\n".join(run.log) + "\n\n"
                        )
                    return (
                        f"{run.later.name}, {run.arm} {run.number}, {run.doing}: "
                        f"{type(exc).__name__} {exc} at {where.name}:{where.lineno}"
                    )[:300]
                # Keep each conversation as it finishes, so an interrupted run keeps what it paid for.
                with data.open("a", encoding="utf8", newline="\n") as f:
                    f.write(json.dumps(row_of(run), ensure_ascii=False) + "\n")
                return None

        lost = [x for x in await asyncio.gather(*map(play, runs)) if x]
    done = [r for r in runs if r.grade]
    if not done:
        raise SystemExit("\n".join(lost))
    text = report(done, settings, lost, picked)
    args.output.write_text(text, encoding="utf8", newline="\n")
    print(text.partition("\n## ")[0])


if __name__ == "__main__":
    asyncio.run(main())

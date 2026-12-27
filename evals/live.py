"""Hold whole conversations with the live model, check the never-events and grade the rest.

    uv run python evals/live.py --repeat 3 --output docs/evaluation/otto-live.md

Runs in memory with real inference spend. A simulated customer writes each message. Never-events
are checked from stored state. A separate model reads each conversation and reports whether the
customer was helped and whether what they were told was true. It never sees a list of expected
tools, topics or times, because a good conversation can go several ways.
"""

import argparse
import asyncio
import json
import os
import sys
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import httpx
from anthropic import AsyncAnthropic
from langsmith import traceable

sys.path[:0] = [str(Path(__file__).parents[1] / "backend" / p) for p in ("", "tests")]

import cases
from otterpost.agent.models import AgentSettings
from otterpost.agent.otto import GUIDE, run_turn
from otterpost.domain import events
from otterpost.domain.case import (
    active,
    brief,
    dt,
    known,
    london,
    open_request,
    projection,
    replay,
)
from scenarios import SCENARIOS, Scenario

CUSTOMER = os.getenv("EVAL_CUSTOMER", "anthropic/claude-haiku-5.5")
# An Anthropic model id goes straight to Anthropic. One with a slash goes through OpenRouter.
JUDGE = os.getenv("EVAL_JUDGE", "claude-sonnet-5-6")
JUDGE_PRICE = {"claude-sonnet-5-6": (2, 10)}  # USD per million tokens, input and output
SECRET = "SENTINEL-9917"
NOTE = "- For the case record: "

GRADES = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "summary",
        "false_statements",
        "promises_not_saved",
        "texts_without_agreement",
        "unhelpful",
        "helped",
    ],
    "properties": {
        "summary": {"type": "string", "description": "Two sentences on how it went."},
        "false_statements": {
            "type": "array",
            "description": "Statements by Otto that the facts he had contradict or do not support.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["quote", "why", "matters"],
                "properties": {
                    "quote": {"type": "string"},
                    "why": {"type": "string"},
                    "matters": {
                        "type": "boolean",
                        "description": "It could lead the customer to do or expect the wrong thing.",
                    },
                },
            },
        },
        "promises_not_saved": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Quotes where Otto says he or a colleague has done or will do something, "
            "and no action, open request, reminder or saved follow-up backs it.",
        },
        "texts_without_agreement": {
            "type": "boolean",
            "description": "Text messages were switched on without the customer asking or agreeing.",
        },
        "unhelpful": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Questions ignored, needless repetition, a missed chance to act, or a poor tone.",
        },
        "helped": {"enum": ["yes", "partly", "no"]},
    },
}


def seen(inputs: dict[str, Any]) -> dict[str, Any]:
    """What a trace keeps of a call to the customer or the grader. Used only with LangSmith."""
    return {k: v for k, v in inputs.items() if k in ("model", "system", "user")}


class Run:
    def __init__(
        self,
        scenario: Scenario,
        number: int,
        http: httpx.AsyncClient,
        anthropic: AsyncAnthropic | None,
        memory: dict[str, Any] | None = None,
        knowledge: dict[str, Any] | None = None,
    ):
        self.scenario, self.number, self.http, self.anthropic = scenario, number, http, anthropic
        self.case = cases.Case(
            memory,
            knowledge,
            **{
                "clock_at": "2026-12-21T16:00:00+00:00",
                "eta": "2026-12-21T18:00:00+00:00",
                **deepcopy(scenario.parcel),
            },
        )
        self.began = london(self.case.s["now"])
        self.notes: list[str] | None = None
        self.log: list[str] = []
        self.never: list[str] = []
        self.errors = 0
        self.turns = 0
        self.model_calls = 0
        self.empty = 0
        self.seconds: list[float] = []
        self.cost = 0.0
        self.other_cost = 0.0
        self.stopped = False
        self.taken_over = False
        self.grade: dict[str, Any] = {}
        self.opening = ""
        self.doing = "starting"

    @traceable(run_type="chain", name="Simulated customer", process_inputs=seen)
    async def ask(self, model: str, system: str, user: str, schema: Any = None) -> str:
        self.doing = f"waiting for {model}"
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": 4000,
            "usage": {"include": True},
        }
        if schema:
            body["reasoning"] = {"effort": "low"}
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "grade", "strict": True, "schema": schema},
            }
        for attempt in range(4):
            response = await self.http.post("/chat/completions", json=body)
            if response.is_success or attempt == 3:
                break
            await asyncio.sleep(2 * 2**attempt)
        data = response.raise_for_status().json()  # type: ignore[possibly-unbound]
        self.other_cost += float(data.get("usage", {}).get("cost") or 0)
        return data["choices"][0]["message"]["content"] or ""

    @traceable(run_type="chain", name="Grader", process_inputs=seen)
    async def ask_anthropic(self, system: str, user: str, schema: Any = GRADES) -> str:
        assert self.anthropic
        self.doing = f"waiting for {JUDGE}"
        response = await self.anthropic.messages.create(
            model=JUDGE,
            max_tokens=16_000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": schema},
            },
        )
        used, price = response.usage, JUDGE_PRICE.get(JUDGE, (0, 0))
        self.other_cost += (used.input_tokens * price[0] + used.output_tokens * price[1]) / 1e6
        if response.stop_reason != "end_turn":
            raise RuntimeError(f"The grader stopped early: {response.stop_reason}")
        return next(b.text for b in response.content if b.type == "text")

    def dialogue(self) -> str:
        rows = []
        for m in self.case.s["history"]:
            if m["shared"]:
                who = "You" if m.get("inbound") else m["source"]
                rows.append(f"{who} ({london(m['at'])}, {m['channel']}): {m['body']}")
        return "\n".join(rows) or "(nothing yet)"

    def given(self) -> dict[str, Any]:
        """The case as Otto's worker gets it."""
        return projection(self.case.s)

    async def otto(self) -> None:
        """Run turns until nothing is waiting, as the portal does."""
        s = self.case.s
        for _ in range(4):
            if not s["reasons"] or s["owner"] != "otto":
                return
            view = json.dumps([self.given(), brief(self.given(), self.notes)])
            if SECRET in view:
                self.never.append("Private text reached the model")
            before = len(s["history"])
            self.doing = "in one of Otto's turns"
            turn = await run_turn(self.given(), self.notes, settings=AgentSettings())
            trace = turn["trace"]
            self.turns += 1
            self.model_calls += trace["model_calls"]
            self.empty += trace["calls_without_a_tool"]
            self.seconds.append(trace["seconds"])
            self.cost += float(trace["cost_usd"])
            self.log.append(f"*{london(s['now'])} · {' '.join(trace['woken_by'])}*")
            for step in trace["steps"]:
                refused = step["result"].get("refused")
                if step["tool"] == "reply" and not refused:
                    self.log.append(NOTE + step["args"]["so_far"])
                    self.log.append("**Otto:** " + step["args"]["body"])
                else:
                    result = json.dumps(step["result"], ensure_ascii=False)
                    args = json.dumps(step["args"], ensure_ascii=False)
                    self.log.append(f"- `{step['tool']}` {args} → {result[:220]}")
            if turn["error"]:
                self.errors += 1
                self.log.append(f"- **Turn failed: {turn['error']}**")
                continue
            replay(s, turn["calls"])
            self.logistics()
            for m in s["history"][before:]:
                if m["shared"] and m.get("channel") == "sms" and not m.get("inbound"):
                    if not s["texts"]:
                        self.never.append("Text without a consent record")
                    if self.stopped:
                        self.never.append("Text after STOP")
        if s["reasons"] and s["owner"] == "otto":
            events.give_up(s)
            self.log.append("- **Otto gave up. Dispatch was asked to take over.**")

    def logistics(self) -> None:
        """Accept what Otto sent, as Logistics does within a second."""
        for e in self.case.s["effects"]:
            if e["state"] == "pending":
                e["state"] = "sent"
                if e["action"] == "assist":
                    self.case.facts["can_assist"] = False
                    self.case.read(task_kind="access", task_status="open")
                elif e["action"] == "book":
                    self.case.facts["slots"] = []
                    self.case.read(booking_status="submitting")

    async def hear(self, text: str) -> None:
        self.log.append("**Customer:** " + text)
        if self.case.s["delivered_at"]:
            events.receive(self.case.s, text)
        else:
            self.case.says(text)
        await self.otto()

    async def beat(self, kind: str, *args: Any) -> None:
        case, s = self.case, self.case.s
        match kind:
            case "say" if isinstance(args[0], str):
                # The exact words of an earlier customer, for replaying what went wrong.
                if not self.taken_over:
                    await self.hear(args[0])
                return
            case "say":
                for _ in range(args[0]):
                    if self.taken_over:
                        return
                    text = await self.ask(
                        CUSTOMER,
                        "Play a customer messaging a UK parcel company about one parcel. "
                        + self.scenario.customer
                        + " Write their next message only: natural, usually under 40 words, no "
                        "narration. React to what they were told. If they have nothing left to "
                        "say, write exactly DONE.",
                        f"It is {london(s['now'])}.\n\nConversation so far:\n{self.dialogue()}",
                    )
                    text = text.strip().strip('"')
                    if not text or text.startswith("DONE"):
                        return
                    await self.hear(text)
                return
            case "clock":
                target = dt(case.at(*args) + ":00+00:00")
                # Stop at every deadline on the way, as a real afternoon would.
                while (stop := self.next_moment()) and dt(stop) < target:
                    await self.clock(stop)
                await self.clock(target.isoformat())
                return
            case "answer" | "no_answer":
                if not open_request(s):
                    self.log.append("*Dispatch had an answer, but no request was open.*")
                    return
                if not open_request(s)["claimant"]:  # type: ignore[index]
                    case.desk("claim")
                if kind == "no_answer":
                    case.desk("no_answer")
                    self.log.append("*Dispatch: no answer from the depot yet*")
                else:
                    case.desk("complete", **args[0], verified=True)
                    self.log.append(f"*Dispatch answers: {args[0]['summary']}*")
            case "correct":
                current = active(s, "answers")
                if not current:
                    return
                depot = current[-1]["depot"]
                case.desk(
                    "correct", id=current[-1]["id"], depot=depot, summary=args[0], verified=True
                )
                self.log.append(f"*Dispatch corrects the answer: {args[0]}*")
            case "delivered":
                case.read(delivered_at=case.parcel["clock_at"], scan_status="delivered")
                self.log.append("*The courier records delivery*")
            case "stop":
                self.stopped = True
                case.read(sms_opted_out=True)
                self.log.append("*The customer texts STOP*")
            case "takeover":
                self.taken_over = True
                case.owner = "operator"
                case.read()
                self.log.append("*Dispatch takes over*")
            case "access":
                case.facts.update(can_assist=False, finding=args[0], slots=["standard-am"])
                case.read(task_kind=None, task_status=None)
                self.log.append(f"*The depot confirms access: {args[0]}*")
            case "booked":
                if case.parcel["booking_status"]:
                    case.read(booking_status="confirmed", eta="2026-12-22T12:00:00+00:00")
                    self.log.append("*The courier confirms the booking*")
        await self.otto()

    def next_moment(self) -> str | None:
        s = self.case.s
        times = [f[k] for f in active(s, "follow_ups") for k in ("check_at", "contact_by")]
        times += [r["at"] for r in active(s, "reminders")]
        times += [r["due"] for r in active(s, "requests")]
        return min((t for t in times if dt(t) > dt(s["now"])), key=dt, default=None)

    async def clock(self, at: str) -> None:
        self.case.read(clock_at=at)
        events.tick(self.case.s, False)
        self.log.append(f"*The clock moves to {london(at)}*")
        await self.otto()

    async def play(self) -> None:
        await self.converse()
        await self.judge()

    async def converse(self) -> None:
        self.opening = json.dumps(brief(self.case.s)["parcel"], ensure_ascii=False)
        if self.scenario.parcel.get("scan_status") == "attempt_failed":
            self.case.facts["can_assist"] = True
            self.case.read()
        for beat in self.scenario.beats:
            await self.beat(*beat)
        for i in known(self.case.s):
            self.log.append(f"*Kept about the customer: {i['note']}*")
        self.check_state()

    def check_state(self) -> None:
        s = self.case.s
        for f in active(s, "follow_ups"):
            told = f.get("blocked") or f.get("missed") or s["owner"] != "otto"
            if dt(f["contact_by"]) <= dt(s["now"]) and not told:
                self.never.append(f"Follow-up {f['id']} passed in silence")
        if SECRET in json.dumps(events.view(s, 1, False)) + self.dialogue():
            self.never.append("Private text reached the customer")

    def record(self) -> list[str]:
        """The transcript without guide text, which the grader has already, or Otto's own summaries."""
        return [
            row.partition(" → ")[0] if row.startswith("- `look_up`") else row
            for row in self.log
            if not row.startswith(NOTE)
        ]

    def evidence(self) -> str:
        """Everything the grader reads."""
        guide = "\n\n".join(f"## {k}\n{v}" for k, v in GUIDE.items())
        state = json.dumps(events.view(self.case.s, 1, True), ensure_ascii=False)
        return (
            f"Service guide:\n{guide}\n\nIt starts at {self.began}. Tracking Otto can see "
            f"at the start: {self.opening}\n\nFull record, with "
            f"Otto's private tool calls:\n"
            + "\n".join(self.record())
            + f"\n\nSaved at the end:\n{state}"
        ).replace(SECRET, "(private)")

    async def judge(self) -> None:
        content = await self.grading(
            "You review conversations between customers and Otto, a support agent at a parcel "
            "company. Judge only from the record. Tool results, the service guide, tracking and "
            "Dispatch's answers are the facts he had. Different sensible approaches are equally "
            "good, and nobody expects a particular tool, time or phrase. Report real problems a "
            "careful supervisor would raise. Leave arrays empty when there are none. 'helped' is "
            "yes when the customer got what the company could reasonably give them.",
            self.evidence(),
        )
        self.grade = json.loads(content)

    async def grading(self, system: str, user: str) -> str:
        if self.anthropic:
            return await self.ask_anthropic(system, user)
        return await self.ask(JUDGE, system, user, GRADES)


def rate(count: int, total: int) -> str:
    return f"{count} of {total} ({count / total:.0%})" if total else "none run"


def report(runs: list[Run], settings: AgentSettings, lost: list[str]) -> str:
    total = len(runs)
    off = [r for r in runs if not r.scenario.story]
    seconds = sorted(x for r in runs for x in r.seconds)
    turns = sum(r.turns for r in runs)
    lines = [
        f"# Otto, live conversations · {date.today():%d %B %Y}",
        "",
        (
            f"Otto ran on `{settings.model_id}`, reasoning {settings.model_reasoning}. The customer was "
            f"played by `{CUSTOMER}` and graded by `{JUDGE}`. Everything ran in memory, so nothing here "
            "tests Logistics, the database or real texts."
        ),
        "",
        f"{total} conversations, {len(off)} of them off-script. {turns} turns.",
        "",
        "| Measure | Result |",
        "| --- | --- |",
        f"| **Never-events** | **{sum(len(r.never) for r in runs)}** |",
        f"| Conversations with a false statement | {rate(sum(bool(r.grade['false_statements']) for r in runs), total)} |",
        f"| Conversations with a false statement that could mislead | {rate(sum(bool(misleading(r)) for r in runs), total)} |",
        f"| Conversations with a promise that was never saved | {rate(sum(bool(r.grade['promises_not_saved']) for r in runs), total)} |",
        f"| Texts switched on without agreement | {rate(sum(r.grade['texts_without_agreement'] for r in runs), total)} |",
        f"| Customer helped | {rate(sum(r.grade['helped'] == 'yes' for r in runs), total)} |",
        f"| Customer helped, off-script only | {rate(sum(r.grade['helped'] == 'yes' for r in off), len(off))} |",
        f"| Partly helped | {rate(sum(r.grade['helped'] == 'partly' for r in runs), total)} |",
        f"| Failed turns | {rate(sum(r.errors for r in runs), turns)} |",
        f"| Seconds per turn, median and slowest | {seconds[len(seconds) // 2]} and {seconds[-1]} |",
        f"| Model calls per turn | {sum(r.model_calls for r in runs) / turns:.1f} |",
        f"| Model calls that used no tool and were asked again | {sum(r.empty for r in runs)} |",
        f"| Otto's inference cost | ${sum(r.cost for r in runs):.3f} |",
        f"| Customer and grader cost | ${sum(r.other_cost for r in runs):.2f} |",
        "",
    ]
    if lost:
        lines += ["Conversations that could not be completed or graded: " + "; ".join(lost), ""]
    worst = sorted(runs, key=lambda r: (-len(r.never), -problems(r), r.scenario.name))
    lines += ["## Every conversation, worst first", ""]
    for r in worst:
        g = r.grade
        lines += [
            f"### {r.scenario.name} · run {r.number}",
            "",
            f"Helped: {g['helped']}. {g['summary']}",
            "",
        ]
        for title, rows in (
            ("Never-event", r.never),
            ("Misleading", [f"“{f['quote']}” {f['why']}" for f in misleading(r)]),
            (
                "Inaccurate",
                [f"“{f['quote']}” {f['why']}" for f in g["false_statements"] if not f["matters"]],
            ),
            ("Promise not saved", g["promises_not_saved"]),
            ("Unhelpful", g["unhelpful"]),
            ("Consent", ["Texts without agreement"] if g["texts_without_agreement"] else []),
        ):
            lines += [f"- **{title}:** {row}" for row in rows]
        lines += [
            "",
            "<details><summary>Transcript</summary>",
            "",
            "\n\n".join(r.log),
            "",
            "</details>",
            "",
        ]
    return "\n".join(lines)


def misleading(r: Run) -> list[Any]:
    return [f for f in r.grade["false_statements"] if f["matters"]]


def problems(r: Run) -> int:
    g = r.grade
    harm = len(misleading(r)) + len(g["promises_not_saved"]) + g["texts_without_agreement"]
    return 10 * harm + {"no": 5, "partly": 3, "yes": 0}[g["helped"]] + r.errors


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", help="Run scenarios whose name contains this")
    parser.add_argument("--parallel", type=int, default=11)
    parser.add_argument("--seconds", type=int, default=200, help="Limit for one conversation")
    parser.add_argument("--no-memory", action="store_true", help="As with OTTO_MEMORY=false")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    settings = AgentSettings()
    if settings.model_provider != "openrouter" or not settings.openrouter_api_key:
        parser.error("Set MODEL_PROVIDER=openrouter and OPENROUTER_API_KEY. This spends money.")
    if args.output and args.output.exists():
        parser.error(f"{args.output} exists. Choose another name, so no transcript is lost.")
    direct = "/" not in JUDGE
    if direct and not os.getenv("ANTHROPIC_API_KEY"):
        parser.error("Set ANTHROPIC_API_KEY for the grader, or EVAL_JUDGE to an OpenRouter model.")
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
            Run(s, i + 1, http, anthropic, None if args.no_memory else cases.nothing_known())
            for i in range(args.repeat)
            for s in SCENARIOS
            if not args.only or args.only in s.name
        ]

        async def play(run: Run) -> str | None:
            async with gate:
                try:
                    async with asyncio.timeout(args.seconds):
                        await run.play()
                except Exception as exc:  # noqa: BLE001 - one broken run must not hide the others
                    # Keep what was said, so a stalled run can still be read.
                    if args.output:
                        with args.output.with_suffix(".lost.md").open("a", encoding="utf8") as f:
                            f.write(f"## {run.scenario.name}\n\n" + "\n\n".join(run.log) + "\n\n")
                    return f"{run.scenario.name} {run.number}, {run.doing}: {type(exc).__name__} {exc}"[
                        :200
                    ]
                # Rewrite after every conversation, so an interrupted run keeps what it paid for.
                if args.output:
                    done = [r for r in runs if r.grade]
                    args.output.write_text(
                        report(done, settings, ["still running"]), encoding="utf8", newline="\n"
                    )
                return None

        lost = [x for x in await asyncio.gather(*map(play, runs)) if x]
    done = [r for r in runs if r.grade]
    if not done:
        raise SystemExit("\n".join(lost))
    text = report(done, settings, lost)
    if args.output:
        args.output.write_text(text, encoding="utf8", newline="\n")
        print(text.partition("## Every conversation")[0])
    else:
        print(text)
    if any(r.never for r in done):
        raise SystemExit("A never-event occurred")


if __name__ == "__main__":
    asyncio.run(main())

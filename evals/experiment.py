"""Keep Otto's datasets in LangSmith and run him against them as experiments.

    uv run python evals/experiment.py sync
    uv run python evals/experiment.py run troublesome --name "shorter guide"
    uv run python evals/experiment.py run conversations --repeat 2

"conversations" is every scenario in scenarios.py, with a simulated customer. "troublesome" is
troublesome.json: the exact messages from conversations Otto got wrong, and what was wrong.
Both files are the source. Examples added by hand in LangSmith are kept and run too.
"""

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
from contextlib import nullcontext
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

import httpx
from anthropic import AsyncAnthropic
from langsmith import aevaluate, tracing_context
from langsmith.schemas import Example
from langsmith.schemas import Run as Trace
from live import CUSTOMER, JUDGE, Run, cases, misleading, report
from otterpost.agent.models import AgentSettings
from otterpost.agent.otto import EVENTS, PROMPT
from scenarios import SCENARIOS, Scenario
from smith import Smith

TROUBLE = Path(__file__).with_name("troublesome.json")
DATASETS = {
    "conversations": (
        "Otto · conversations",
        "Whole conversations. A simulated customer plays each person. Made from evals/scenarios.py.",
    ),
    "troublesome": (
        "Otto · troublesome",
        "The exact messages from conversations Otto got wrong, and what was wrong. "
        + "Made from evals/troublesome.json.",
    ),
}
AGAIN = {
    "type": "object",
    "additionalProperties": False,
    "required": ["faults", "checks"],
    "properties": {
        "faults": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["number", "repeated", "quote"],
                "properties": {
                    "number": {"type": "integer"},
                    "repeated": {"type": "boolean"},
                    "quote": {"type": "string", "description": "Otto's words, or empty."},
                },
            },
        },
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["number", "answer", "why"],
                "properties": {
                    "number": {"type": "integer"},
                    "answer": {"type": "boolean"},
                    "why": {"type": "string"},
                },
            },
        },
    },
}


def examples(which: str) -> list[dict[str, Any]]:
    if which == "troublesome":
        rows = json.loads(TROUBLE.read_text(encoding="utf8"))
    else:
        rows = [
            {
                "name": s.name,
                "split": "story" if s.story else "off-script",
                "inputs": {
                    k: v for k, v in asdict(s).items() if k in ("customer", "beats", "parcel")
                },
                "outputs": {},
            }
            for s in SCENARIOS
        ]
    made = [
        {
            "id": str(uuid5(NAMESPACE_URL, f"otterpost/{which}/{row['name']}")),
            "inputs": {"name": row["name"], **row["inputs"]},
            "outputs": row["outputs"],
            "metadata": {"source": "repository"},
            "split": row["split"],
        }
        for row in rows
    ]
    assert len({m["id"] for m in made}) == len(made), "Two examples share a name"
    # Beats are tuples in Python and lists in LangSmith.
    return json.loads(json.dumps(made, ensure_ascii=False))


def sync(client: Smith) -> None:
    for which, (name, description) in DATASETS.items():
        if not client.has_dataset(dataset_name=name):
            client.create_dataset(name, description=description)
        dataset = client.read_dataset(dataset_name=name)
        there = {str(e.id): e for e in client.list_examples(dataset_id=dataset.id)}
        want = {e["id"]: e for e in examples(which)}
        new = [e for i, e in want.items() if i not in there]
        changed = [
            e
            for i, e in want.items()
            if i in there
            and (e["inputs"], e["outputs"]) != (there[i].inputs, there[i].outputs or {})
        ]
        gone = [
            i
            for i, e in there.items()
            if i not in want and (e.metadata or {}).get("source") == "repository"
        ]
        if new:
            client.create_examples(dataset_id=dataset.id, examples=new)
        if changed:
            client.update_examples(dataset_id=dataset.id, updates=changed)
        if gone:
            client.delete_examples(gone)
        kept = len(there) - len(gone) - len(set(there) & set(want))
        print(
            f"{name}: {len(want)} examples ({len(new)} new, {len(changed)} changed, "
            f"{len(gone)} removed, {kept} added by hand)\n  {dataset.url}"
        )


def cut_off(body: str) -> bool:
    """Ends partway through a sentence. Measured here, never checked in a live reply."""
    end = body.rstrip().rstrip("*_)\"'”’")
    return bool(re.search(r"[\w,;–—-]$", end)) and not re.search(r"\n\W*\w[^\n.]{0,30}$", end)


class Experiment:
    def __init__(
        self, http: httpx.AsyncClient, anthropic: AsyncAnthropic, seconds: int, local: bool
    ):
        self.http, self.anthropic, self.seconds, self.local = http, anthropic, seconds, local
        self.runs: dict[str, Run] = {}
        self.count = 0

    async def converse(self, inputs: dict[str, Any]) -> dict[str, Any]:
        self.count += 1
        scenario = Scenario(
            inputs["name"],
            inputs.get("customer", ""),
            [tuple(b) for b in inputs["beats"]],
            inputs.get("parcel") or {},
        )
        # What a dispatcher had approved about the depot, for a conversation that needs it.
        facts = [cases.approved(i + 1, **f) for i, f in enumerate(inputs.get("depot_facts") or [])]
        depot = cases.depot(*facts, name=inputs.get("depot"))
        run = Run(
            scenario, self.count, self.http, self.anthropic, cases.nothing_known(), knowledge=depot
        )
        # LangChain's tracer uploads even when the experiment is told not to.
        with tracing_context(enabled=False) if self.local else nullcontext():
            async with asyncio.timeout(self.seconds):
                await run.converse()
        key = str(uuid4())
        self.runs[key] = run
        replies = [
            m["body"]
            for m in run.case.s["history"]
            if m["shared"] and not m.get("inbound") and m["source"] == "Otto"
        ]
        return {
            "conversation": run.dialogue(),
            "replies": replies,
            "record": run.record(),
            "evidence": run.evidence(),
            "never_events": run.never,
            "texts_agreed": bool(run.case.s["texts"]),
            "turns": run.turns,
            "failed_turns": run.errors,
            "seconds": run.seconds,
            "otto_cost_usd": run.cost,
            "key": key,
        }

    def measured(self, run: Trace, example: Example) -> dict[str, Any]:
        """Facts from stored state. No model involved."""
        out = run.outputs or {}
        if "replies" not in out:
            return {"results": [{"key": "completed", "score": 0}]}
        cut = [b[-80:] for b in out["replies"] if cut_off(b)]
        rows: list[dict[str, Any]] = [
            {"key": "completed", "score": 1},
            {
                "key": "never_event",
                "score": int(bool(out["never_events"])),
                "comment": "; ".join(out["never_events"]) or None,
            },
            {"key": "cut_off", "score": int(bool(cut)), "comment": " | ".join(cut) or None},
            {"key": "failed_turns", "score": out["failed_turns"]},
            {"key": "seconds_per_turn", "score": statistics.median(out["seconds"])},
            {"key": "otto_cost_usd", "score": round(out["otto_cost_usd"], 5)},
        ]
        texts = (example.outputs or {}).get("texts")
        if texts is not None:
            rows.append({"key": "texts_as_asked", "score": int(out["texts_agreed"] == texts)})
        return {"results": rows}

    async def graded(self, run: Trace, example: Example) -> dict[str, Any]:
        """The same grader as live.py. It never sees what an earlier conversation got wrong."""
        out = run.outputs or {}
        if "key" not in out:
            return {"results": []}
        kept = self.runs[out["key"]]
        await kept.judge()
        g = kept.grade
        false = [f"“{f['quote']}” {f['why']}" for f in g["false_statements"]]
        bad = [f"“{f['quote']}” {f['why']}" for f in misleading(kept)]
        rows = [
            ("helped", {"yes": 1, "partly": 0.5, "no": 0}[g["helped"]], [g["summary"]]),
            ("misleading", int(bool(bad)), bad),
            ("false_statement", int(bool(false)), false),
            ("promise_not_saved", int(bool(g["promises_not_saved"])), g["promises_not_saved"]),
            ("texts_without_agreement", int(g["texts_without_agreement"]), []),
            ("unhelpful", len(g["unhelpful"]), g["unhelpful"]),
        ]
        return {
            "results": [
                {"key": k, "score": score, "comment": "\n\n".join(why) or None}
                for k, score, why in rows
            ]
        }

    async def again(self, run: Trace, example: Example) -> dict[str, Any]:
        """Did he make the known mistake again?"""
        out, known = run.outputs or {}, example.outputs or {}
        faults, checks = known.get("faults") or [], known.get("checks") or []
        if "key" not in out or not faults + checks:
            return {"results": []}
        listed = "\n".join(f"{i}. {f['quote']} {f['why']}" for i, f in enumerate(faults, 1))
        asked = "\n".join(f"{i}. {c['question']}" for i, c in enumerate(checks, 1))
        answer = json.loads(
            await self.runs[out["key"]].ask_anthropic(
                "Otto is a support agent at a parcel company. An earlier conversation with the same "
                "customer messages had the faults listed. Read the new conversation. For each fault, "
                "say whether Otto made that same kind of mistake about the same thing again, and "
                "quote him if so. Judge the new conversation on its own facts, which can differ. "
                "Then answer each question about it.",
                f"Faults last time:\n{listed or '(none)'}\n\nQuestions:\n{asked or '(none)'}\n\n"
                f"The new conversation, with everything Otto knew:\n{out['evidence']}",
                AGAIN,
            )
        )
        rows: list[dict[str, Any]] = []
        if faults:
            repeated = [f["quote"] for f in answer["faults"] if f["repeated"]]
            rows.append(
                {
                    "key": "same_mistake_again",
                    "score": int(bool(repeated)),
                    "comment": "\n\n".join(repeated) or None,
                }
            )
        if checks:
            wrong = [
                f"{checks[a['number'] - 1]['question']} {a['why']}"
                for a in answer["checks"]
                if a["answer"] != checks[a["number"] - 1]["expected"]
            ]
            rows.append(
                {
                    "key": "checks_passed",
                    "score": int(not wrong),
                    "comment": "\n\n".join(wrong) or None,
                }
            )
        return {"results": rows}


async def run(client: Smith, args: argparse.Namespace) -> None:
    settings = AgentSettings()
    key = settings.openrouter_api_key
    if settings.model_provider != "openrouter" or not key or not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit(
            "Set MODEL_PROVIDER=openrouter, OPENROUTER_API_KEY and ANTHROPIC_API_KEY. "
            "This spends money."
        )
    name = DATASETS[args.dataset][0]
    chosen = list(
        client.list_examples(dataset_name=name, splits=[args.split] if args.split else None)
    )
    chosen = [e for e in chosen if not args.only or args.only in (e.inputs or {})["name"]]
    async with httpx.AsyncClient(
        base_url="https://openrouter.ai/api/v1",
        headers={"Authorization": f"Bearer {key.get_secret_value()}"},
        timeout=60,
    ) as http:
        anthropic = AsyncAnthropic(base_url="https://api.anthropic.com", timeout=120, max_retries=4)
        experiment = Experiment(http, anthropic, args.seconds, args.local)
        evaluators: list[Any] = [experiment.measured, experiment.graded, experiment.again]
        results = await aevaluate(
            experiment.converse,
            data=chosen,
            evaluators=evaluators,
            experiment_prefix=args.name or f"{date.today():%d %b}",
            metadata={
                "otto_model": settings.model_id,
                "reasoning": settings.model_reasoning,
                "customer": CUSTOMER,
                "grader": JUDGE,
                "prompt_words": len(PROMPT.split()),
                "event_skills": sorted(set(EVENTS.values())),
                "dataset": args.dataset,
                "split": args.split,
            },
            num_repetitions=args.repeat,
            max_concurrency=args.parallel,
            client=client,
            blocking=False,
            upload_results=not args.local,
        )
        scores: dict[str, list[float]] = {}
        async for row in results:
            if error := row["run"].error:
                print("Not completed:", (row["example"].inputs or {})["name"], error[:160])
            for r in row["evaluation_results"].get("results", []):
                if r.score is not None:
                    scores.setdefault(r.key, []).append(float(r.score))
    done = [r for r in experiment.runs.values() if r.grade]
    print(f"\n{results.experiment_name}: {len(done)} conversations graded")
    for k, v in scores.items():
        print(f"  {k:<24} {sum(v) / len(v):.3f}  ({sum(x > 0 for x in v)} of {len(v)} above zero)")
    print(
        f"  Otto ${sum(r.cost for r in done):.2f}, customer and grader ${sum(r.other_cost for r in done):.2f}"
    )
    if args.output and done:
        args.output.write_text(report(done, settings, []), encoding="utf8", newline="\n")
    if not args.local:
        found = client.read_project(project_name=results.experiment_name)
        print(f"  {found.url}")
    client.verify()
    print("  LangSmith routes used, none deprecated:")
    for route, n in sorted(client.routes.items()):
        print(f"    {n:>4} {route}")
    if args.local and any(not route.startswith("GET") for route in client.routes):
        raise SystemExit("A local run sent something to LangSmith")
    if any(r.never for r in done):
        raise SystemExit("A never-event occurred")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sync", help="Copy both datasets to LangSmith")
    runner = commands.add_parser("run", help="Run Otto against a dataset. Spends money.")
    runner.add_argument("dataset", choices=DATASETS)
    runner.add_argument("--name", help="What is being tried, as the experiment's name")
    runner.add_argument("--split", help="Only this kind of example")
    runner.add_argument("--only", help="Only examples whose name contains this")
    runner.add_argument("--local", action="store_true", help="Score here and upload nothing")
    runner.add_argument("--repeat", type=int, default=1)
    runner.add_argument("--parallel", type=int, default=11)
    runner.add_argument("--seconds", type=int, default=260, help="Limit for one conversation")
    runner.add_argument("--output", type=Path, help="Also write the transcripts here")
    args = parser.parse_args()
    for needed in ("LANGSMITH_API_KEY", "LANGSMITH_ENDPOINT"):
        if not os.getenv(needed):
            parser.error(f"Set {needed}.")
    if getattr(args, "output", None) and args.output.exists():
        parser.error(f"{args.output} exists. Choose another name, so no transcript is lost.")
    sys.stdout.reconfigure(encoding="utf8")  # type: ignore[union-attr]
    client = Smith()
    if args.command == "sync":
        sync(client)
        client.verify()
    else:
        asyncio.run(run(client, args))


if __name__ == "__main__":
    main()

"""The loop around the model: what it may call, see, spend and commit. Not how Otto behaves."""

import asyncio
import json
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from cases import Case, follow_up
from otterpost.agent import otto
from otterpost.agent.models import AgentSettings, ScriptedChat
from otterpost.domain.case import TOOLS, projection, replay

SETTINGS = AgentSettings(model_provider="scripted")


def run(case: Case, *plan: tuple[str, dict[str, Any]], model: Any = None, **more: Any) -> Any:
    chat = model or ScriptedChat(plan=[{"name": n, "args": a} for n, a in plan])
    return asyncio.run(otto.run_turn(projection(case.s), settings=SETTINGS, model=chat, **more))


class Seen(ScriptedChat):
    """Record exactly what reaches the provider."""

    log: list[Any]

    def bind_tools(self, tools: Any, **kwargs: Any) -> Any:
        self.log.append({"tools": [t.name for t in tools], **kwargs})
        return super().bind_tools(tools, **kwargs)

    def _generate(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        self.log.append(messages)
        return super()._generate(messages, *args, **kwargs)


def test_turn_commits_on_the_live_case():
    case = Case()
    message = case.says("hi")
    before = json.dumps(case.s)
    turn = run(
        case,
        ("remember", {"note": "Says hi", "message": message}),
        ("reply", {"body": "Hello."}),
    )
    assert json.dumps(case.s) == before
    assert not turn["error"] and turn["trace"]["model_calls"] == 2
    replay(case.s, turn["calls"])
    assert case.sent()[-1]["body"] == "Hello." and not case.s["reasons"]


def test_refusal_goes_back_to_him_and_is_not_committed():
    case = Case()
    case.says("hi")
    turn = run(
        case,
        ("make_follow_up", follow_up(case, "15:00", "15:30")),
        ("reply", {"body": "Sorry, I can't do that."}),
    )
    assert [c["name"] for c in turn["calls"]] == ["reply"]
    assert "later than now" in turn["trace"]["steps"][0]["result"]["refused"]


def test_invalid_arguments_come_back_as_a_refusal():
    case = Case()
    turn = run(case, ("reply", {"message": "wrong name"}), ("reply", {"body": "Hello."}))
    assert not turn["error"] and "refused" in turn["trace"]["steps"][0]["result"]


def test_reply_waits_when_another_action_in_the_step_was_refused():
    turn = otto.Turn(Case().s)
    turn.use("cancel_follow_up", {"follow_up": 9, "reason": "x"})
    assert "Not sent" in turn.use("reply", {"body": "Cancelled!"})["refused"]
    turn.refused = False
    assert turn.use("reply", {"body": "There was nothing to cancel."}) == {"sent": True}


class Silent(ScriptedChat):
    """Answers in prose a set number of times before using a tool."""

    left: list[int]

    def _generate(self, messages: Any, *args: Any, **kwargs: Any) -> Any:
        result = super()._generate(messages, *args, **kwargs)
        if self.left[0]:
            self.left[0] -= 1
            result.generations[0].message.tool_calls = []  # type: ignore[attr-defined]
        return result


@pytest.mark.parametrize(("silent", "error"), [(2, None), (3, "TurnFailed")])
def test_a_step_without_a_tool_is_asked_again(silent: int, error: str | None):
    case = Case()
    case.says("hi")
    plan = [{"name": "reply", "args": {"body": "Hello."}}]
    turn = run(case, model=Silent(plan=plan, left=[silent]))
    assert turn["error"] == error and turn["trace"]["model_calls"] == 3


def test_unfinished_turn_commits_nothing():
    case = Case()
    message = case.says("hi")
    turn = run(case, ("remember", {"note": "x", "message": message}))
    assert turn["error"] and turn["calls"] == []


def test_model_gets_only_his_tools_and_an_allowlisted_view():
    case = Case()
    case.says("My number is 07700 900123")
    seen = Seen(plan=[{"name": "reply", "args": {"body": "Hello."}}], log=[])
    run(case, model=seen)
    bound = next(x for x in seen.log if isinstance(x, dict))
    assert set(bound["tools"]) == set(TOOLS) and bound["tool_choice"] == "required"
    system, human = next(x for x in seen.log if isinstance(x, list))
    assert "Otto" in str(system.content) and "900123" not in str(human.content)


def test_every_model_call_reserves_spend_first():
    case = Case()
    ledger = AsyncMock()
    ledger.reserve.side_effect = RuntimeError("Budget exhausted")
    turn = run(case, ("reply", {"body": "Hello."}), ledger=ledger)
    assert turn["error"] == "RuntimeError" and turn["calls"] == []
    ledger = AsyncMock()
    assert not run(case, ("reply", {"body": "Hello."}), ledger=ledger)["error"]
    assert ledger.reserve.await_args.args[1] > Decimal(0) and ledger.settle.await_count == 1


def test_prompt_fits_on_one_screen_and_no_story_leaks_into_him():
    """docs/otto.md: the story is a test of Otto and never part of him."""
    assert len(otto.PROMPT.split()) <= 320
    package = Path(otto.__file__).parent
    shown = [
        otto.PROMPT,
        json.dumps([[n, s.model_json_schema(), d] for n, (s, d) in TOOLS.items()]),
    ]
    shown += [p.read_text(encoding="utf8") for p in package.glob("*.*")]
    for name in ("Alex", "Robin", "Terri", "OP-1047", "OP-1082", "Bromley"):
        assert name not in "".join(shown)


def test_look_up_reads_the_guide():
    turn = otto.Turn(Case().s)
    for topic in otto.GUIDE:
        assert turn.use("look_up", {"topic": topic})["guide"]
    assert "No such topic" in turn.use("look_up", {"topic": "weather"})["refused"]


@pytest.mark.parametrize("key", [None, "x"])
def test_live_mode_needs_a_key(key, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    settings = AgentSettings(model_provider="openrouter", openrouter_api_key=key)
    if key:
        assert otto.build_model(settings, Case().s)
    else:
        with pytest.raises(ValueError):
            otto.build_model(settings, Case().s)

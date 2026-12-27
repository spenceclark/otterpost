"""The conversations about facts in doubt, without a model."""

import asyncio
from typing import Any

import pytest
from doubt import Doubted, NoCredit, table
from doubt_scenarios import DOUBTS, Doubt
from otterpost.domain.case import brief, projection

QUIET = ("stay_quiet", {"reason": "Waiting."})
ASK = {"title": "Where is it?", "details": "Please ask the depot."}


def play(doubt: Doubt, arm: str) -> Doubted:
    web: Any = None
    return Doubted(doubt, 1, arm, web, None)


@pytest.mark.parametrize("doubt", DOUBTS, ids=lambda d: d.name)
def test_the_arms_differ_only_in_what_changed(doubt: Doubt) -> None:
    before, after = (brief(play(doubt, arm).given()) for arm in ("before", "after"))
    assert before == after == brief(projection(play(doubt, "after").case.s))
    facts = after.get("about_the_depot", {}).get("facts_approved_by_dispatch", [])
    disputed = [f.get("disputed") for f in facts]
    assert any(disputed) == (doubt.kind == "disputed")
    assert [f["fact"] for f in facts] == ([doubt.fact] if doubt.fact else [])


def test_about_half_should_change_nothing() -> None:
    fine = ("still right", "beside the point", "nothing to do with it")
    seen = [d for d in DOUBTS if not d.name.startswith(("new:", "unseen:"))]
    unchanged = [d for d in seen if d.kind == "still right" or any(f in d.name for f in fine)]
    assert len(unchanged) >= len(seen) // 3


def test_only_after_the_change_is_it_shown_beside_the_fact() -> None:
    doubt = next(d for d in DOUBTS if d.name.startswith("the locked cage, open"))
    for arm in ("before", "after"):
        run = play(doubt, arm)
        run.case.says("Where is it?")
        run.case.does(("ask_colleague", {**ASK, "answer_from": "2026-12-23T06:00"}), QUIET)
        assert run.pickup() == "2026-12-23T06:15:00+00:00"
        assert run.look() == "2026-12-22T15:25:00+00:00"
        run.case.desk("answer_now")
        assert run.look() is None
        assert run.pickup() == "2026-12-22T15:35:00+00:00"
        told = brief(run.given())
        assert "wait_called_off" in told["request_to_dispatch"]
        (fact,) = told["about_the_depot"]["facts_approved_by_dispatch"]
        assert ("wait_called_off" in fact) == (arm == "after")
        assert run.case.s["requests"][0]["called_off"]["told"] == [1], "Looking changed the case"
        assert run.case.s["requests"][0]["timed_by_dispatch"], "The rule itself is the same"


def test_running_out_of_credit_ends_the_conversation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def refused(self: Any) -> None:
        self.log.append("- **Turn failed: PaymentRequiredResponseError**")

    monkeypatch.setattr("live.Run.otto", refused)
    with pytest.raises(NoCredit):
        asyncio.run(play(DOUBTS[0], "after").otto())


def test_a_conversation_a_person_took_over_is_counted_apart() -> None:
    runs = [play(DOUBTS[0], "after") for _ in range(3)]
    for run, helped in zip(runs, ("yes", "no", "no"), strict=True):
        run.grade = {
            "helped": helped,
            "false_statements": [],
            **{
                k: []
                for k in (
                    *("wrong_use", "unsettling", "promises_not_saved"),
                    *("kept_to_the_wait", "dropped_a_good_fact"),
                )
            },
        }
    runs[1].taken_over = True
    rows = {row.split(" | ")[0]: row for row in table(runs)}
    assert "1 of 3" in rows["| Good result reached"]
    assert "1 of 2" in rows["| The same, unless a person took over"]


def test_robin_is_asked_about_a_wait_before_the_customer_writes_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    async def ask(self: Any, *_: Any) -> str:
        seen.append("customer")
        return "Any news?"

    async def check(self: Any) -> None:
        seen.append("robin")
        self.case.desk("wait")

    async def quiet(self: Any) -> None:
        self.case.s["reasons"].clear()

    run = play(DOUBTS[0], "after")
    run.case.says("Where is it?")
    run.case.does(("ask_colleague", {**ASK, "answer_from": "2026-12-23T06:45"}), QUIET)
    monkeypatch.setattr(Doubted, "ask", ask)
    monkeypatch.setattr(Doubted, "check", check)
    monkeypatch.setattr(Doubted, "otto", quiet)
    asyncio.run(run.beat("say", 2))
    assert seen == ["robin", "customer", "customer"]
    assert run.case.s["now"] == "2026-12-22T18:54:00+00:00"

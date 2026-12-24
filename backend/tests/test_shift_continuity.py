"""Amendment 02. Vary the decisions, channel, dates and evidence independently."""

import asyncio
import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage
from otterpost.agent.langchain.investigation_fixture import simulate
from otterpost.agent.langchain.investigator import GOAL, decide
from otterpost.agent.langchain.models import AgentSettings
from otterpost.api import investigations as runtime
from otterpost.api.investigations import customer_command, fallback, observe, staff_command
from otterpost.domain.investigations import (
    Reading,
    activate,
    case_view,
    communicate,
    current,
    execute,
    initial,
    latest,
    local_time,
    match_reading,
    projection,
    replay,
    task,
)


def case():
    s = initial()
    p = {
        "clock_at": "2027-01-10T15:10:00Z",
        "eta": "2027-01-10T16:15:00Z",
        "scan_at": "2027-01-10T12:00:00Z",
        "scan_status": "out_for_delivery",
        "tracking_uncertain": False,
        "delivered_at": None,
        "sms_mode": "simulated",
        "sms_opted_out": False,
        "control_version": 3,
        "dispute_open": False,
        "timeline": [],
    }
    observe(s, p, "Customer", True, 1)
    return s, p


def message(s, p, body, channel="web"):
    p["timeline"].append(
        {
            "source": "Customer" if channel == "web" else "Customer · SMS",
            "body": body,
            "sequence": len(p["timeline"]) + 1,
            "occurred_at": p["clock_at"],
        }
    )
    observe(s, p, "Customer", True, 1)


def test_arrival_evidence_distinguishes_a_single_estimate_from_a_window():
    s, _ = case()
    estimate = Reading(effect="none", arrival="2027-01-10T16:15", safe_backups=True)
    match_reading(s, [], estimate)
    interval = estimate.model_copy(update={"window_end": "2027-01-10T17:00"})
    with pytest.raises(ValueError):
        match_reading(s, [], interval)
    with pytest.raises(ValueError):
        match_reading(s, [], estimate.model_copy(update={"arrival": "2027-01-10T16:30"}))
    s["reasons"] = ["finding"]
    s["findings"].append(
        {
            "state": "active",
            "at": s["now"],
            "expires": "2027-01-11T12:00Z",
            "start": "2027-01-10T16:15Z",
            "end": "2027-01-10T17:00Z",
        }
    )
    match_reading(s, [], interval)
    with pytest.raises(ValueError):
        match_reading(s, [], Reading(effect="none", safe_backups=True))
    with pytest.raises(ValueError):
        match_reading(s, [], estimate)


def test_bad_supplier_response_cannot_starve_the_next_investigation(monkeypatch, caplog):
    pool = MagicMock()
    rows = [{"reference": "first"}, {"reference": "second"}]
    db = pool.connection.return_value.__aenter__.return_value
    db.execute = AsyncMock(return_value=SimpleNamespace(fetchall=AsyncMock(return_value=rows)))
    sweep = AsyncMock(side_effect=[ValueError("sensitive supplier payload"), None])
    monkeypatch.setattr(runtime, "sweep", sweep)
    monkeypatch.setattr(runtime.asyncio, "sleep", AsyncMock(side_effect=asyncio.CancelledError))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(runtime.loop(SimpleNamespace(pool=pool)))
    assert [call.args[1] for call in sweep.await_args_list] == rows
    assert "case deferred" in caplog.text
    assert "sensitive supplier payload" not in caplog.text


def review(authority="none", approved=True):
    return {"approved": approved, "authority": authority, "topics": [], "reason": "test"}


def draft(body="🦦", **fields):
    return ("write_reply", {"body": body, **fields})


def assess(authority="none", approved=True):
    return ("assess", review(authority, approved))


def send(channel="web", **fields):
    return ("compose_update", {"channel": channel, **fields})


def run(s, *choices):
    model = ToolModel(*choices)
    plan = asyncio.run(decide(projection(s), model, AgentSettings()))
    replay(s, plan)
    return model


def promise(s, kind="update"):
    activate(
        s,
        {
            "review": "2027-01-10T17:00:00Z",
            "deadline": "2027-01-10T17:30:00Z"
            if kind in ("update", "watch")
            else "2027-01-10T17:00:00Z",
            "channel": "sms",
            "kind": kind,
        },
        "test",
    )
    s["promises"][-1]["backup"] = {"holding": "⏳", "delivered": "📦"}


class ToolModel:
    """Return LangChain tool calls, including errors. The planner decides no step for us."""

    def __init__(self, *choices):
        self.choices = iter(choices)
        self.seen = []

    def bind_tools(self, schemas, tool_choice):
        assert tool_choice == "required"
        self.tools = {t["function"]["name"] for t in schemas}
        return self

    async def ainvoke(self, messages):
        self.seen.append(messages[-1].text)
        if self.tools == {"write_contingencies"}:
            brief = json.loads(messages[-1].text)
            assert set(brief) == {"language", "conditions"}
            name, args = (
                "write_contingencies",
                {
                    ("no_new_information" if k == "holding" else k): v
                    for k, v in self.reserves.items()
                },
            )
        elif self.tools == {"interpret"}:
            independent = json.loads(messages[-1].text)
            assert not {"promise", "actions", "case", "offer"} & independent.keys()
            brief = self.brief
            record = brief["case"]["saved_contact"] or brief["case"]["optional_offer"]
            args = {"effect": "none", "safe_backups": True}
            if record and brief["terms_changed"]:
                args.update(
                    effect="offer" if brief["case"]["optional_offer"] else "promise",
                    kind=record["kind"],
                    channel=record["channel"],
                    deadline=record["deadline"][:16],
                )
            name = "interpret"
        else:
            name, args = next(self.choices)
        if name == "write_reply":
            self.brief = json.loads(messages[-1].text)
            if "language" in self.brief["required_fields"]:
                self.reserves = {k: v for k, v in args.items() if k != "body"}
                args = {"body": args["body"], "language": "fr"}
        assert name in self.tools
        return AIMessage(
            content="", tool_calls=[{"name": name, "args": args, "id": str(len(messages))}]
        )


@pytest.mark.parametrize("question", ["eta", "verification", "arrangement", None])
def test_real_planner_allows_different_valid_paths_for_same_message(question):
    s, p = case()
    message(s, p, "Can anyone help?")
    choices = [("request_assistance", {"question": question})] if question else []
    model = ToolModel(
        *choices,
        send(),
        draft(),
        assess(),
    )
    calls = asyncio.run(decide(projection(s), model, AgentSettings()))
    assert not s["tasks"]
    replay(s, calls)
    assert len(s["tasks"]) == int(bool(question))
    if question:
        assert s["tasks"][0]["question"] == question
    assert not s["promises"] and not s["offers"]
    assert all(k not in GOAL for k in ["Alex", "Robin", "Terri", "20:30", "Bromley", "OP-1082"])


@pytest.mark.parametrize(
    "body",
    [
        "Ça marche, merci !",
        "何を確認しましょうか？",
        "🦦",
        "An original answer with no placeholder.",
    ],
)
def test_model_authors_entire_body_verbatim_and_assessor_never_writes_it(body):
    s, p = case()
    message(s, p, "?")
    model = run(s, send(), draft(body), assess())
    assert s["history"][-2]["body"] == body
    assert "topics" not in json.loads(model.seen[1])["case"]["conversation"][0]
    assert json.loads(model.seen[-1])["proposed"][-1]["args"]["body"] == body


def test_scripted_fixture_never_accepts_customer_prose_as_permission():
    s, p = case()
    for text in ["?", "Absolutely", "Sí", "Да"]:
        message(s, p, text)
        replay(s, simulate(deepcopy(projection(s))))
        assert not s["sms"] and not s["promises"]


def test_discard_rejected_action_and_false_claim_before_retry():
    s, p = case()
    message(s, p, "Is this certain?")
    model = run(
        s,
        ("request_assistance", {"question": "route"}),
        send(),
        draft("The driver guarantees delivery today."),
        assess(approved=False),
        send(),
        draft("That's an estimate."),
        assess(),
    )
    assert not s["tasks"] and len([m for m in s["history"] if m["shared"]]) == 2
    assert s["history"][-2]["body"] == "That's an estimate."
    assert json.loads(model.seen[5])["previous_plan_discarded"]


@pytest.mark.parametrize("authority", ["none", "web", "proactive", "cancel", "decline", "accept"])
def test_reviewer_cannot_grant_unrelated_authority(authority):
    s, p = case()
    message(s, p, "?")
    run(
        s,
        ("make_commitment", late()),
        send(),
        draft(holding="⏳"),
        assess(authority),
        send(),
        draft(),
        assess(),
    )
    assert not s["promises"] and not s["sms"]


def late(at="2027-01-10T17:00Z"):
    return {"kind": "late", "channel": "sms", "review": at, "deadline": at}


def test_review_and_transport_fail_closed():
    s, p = case()
    message(s, p, "?")
    for invalid in [
        {"body": "   "},
        {"body": "a" * 721},
        {"body": "abc", "phone": "+440000"},
        {"claims": ["estimate"]},
    ]:
        with pytest.raises(ValueError):
            execute(s, "compose_update", dict(invalid, channel="web"))
    with pytest.raises(ValueError):
        communicate(s, "sms", "x")
    for verdict in [None, review(approved=False)]:
        with pytest.raises(ValueError):
            replay(
                s,
                [
                    {
                        "name": "compose_update",
                        "args": {"body": "x", "channel": "web"},
                        "review": verdict,
                    }
                ],
            )
    assert not any(m.get("accepted_at") for m in s["history"])


def test_offer_requires_matching_turn_and_approval_then_may_be_changed_or_cancelled():
    s, p = case()
    message(s, p, "?")
    run(s, ("offer_follow_up", late()), send(), draft(holding="⏳"), assess())
    with pytest.raises(ValueError):
        execute(s, "accept_offer", {"id": 1})
    message(s, p, "Oui")
    run(s, ("accept_offer", {"id": 1}), send(), draft(holding="⏳"), assess("accept"))
    assert s["sms"] and s["promises"][0]["basis"] == "offer 1, message 4"
    message(s, p, "18h ?")
    run(
        s,
        ("revise_commitment", late("2027-01-10T18:00Z")),
        send(),
        draft(holding="⏳"),
        assess("revise"),
    )
    assert (
        s["promises"][0]["state"] == "replaced"
        and (current(s, "promises") or {})["review"][11:16] == "18:00"
    )
    message(s, p, "Annulez")
    run(s, ("cancel_commitment", {"id": 2}), send(), draft(), assess("cancel"))
    assert not current(s, "promises")


@pytest.mark.parametrize("authority", ["none", "direct", "web", "proactive", "revise"])
def test_no_blanket_acceptance(authority):
    s, p = case()
    message(s, p, "?")
    run(s, ("offer_follow_up", late()), send(), draft(holding="⏳"), assess())
    message(s, p, "?")
    run(
        s,
        ("accept_offer", {"id": 1}),
        send(),
        draft(holding="⏳"),
        assess(authority),
        ("decline_offer", {"id": 1}),
        send(),
        draft(),
        assess("decline"),
    )
    assert not s["sms"] and not current(s, "promises")


@pytest.mark.parametrize(
    "kind,outcome",
    [("late", "conditional silence"), ("update", "fulfilled"), ("watch", "fulfilled")],
)
def test_before_due_delivery_and_duplicate_proof(kind, outcome):
    s, p = case()
    promise(s, kind)
    p.update(
        clock_at="2027-01-10T16:40:00Z",
        delivered_at="2027-01-10T16:40:00Z",
        scan_status="delivered",
    )
    for _ in range(3):
        observe(s, p, "Customer", True, 1)
    assert s["closed"] and s["promises"][0]["state"] == outcome
    assert len([m for m in s["history"] if m["shared"]]) == int(kind != "late")


@pytest.mark.parametrize("minute,expected", [(25, "fulfilled"), (31, "late")])
def test_unanswered_jump_covers_once_even_without_planner(minute, expected):
    s, p = case()
    promise(s)
    task(s, "route", False)
    p["clock_at"] = f"2027-01-10T17:{minute}:00Z"
    for _ in range(2):
        observe(s, p, "Customer", True, 1)
    assert s["tasks"][0]["escalated"]
    assert s["promises"][0]["state"] == expected
    assert [r["body"] for r in s["history"] if r["shared"]] == ["⏳"]


def test_outage_escalates_without_impersonating_a_dispatcher():
    s, p = case()
    promise(s, "late")
    p["clock_at"] = "2027-01-10T17:00:00Z"
    observe(s, p, "Customer", True, 1)
    fallback(s, s["promises"][0])
    assert s["tasks"][0]["question"] == "review"
    assert s["promises"][0]["receipt"] == s["history"][-2]["id"]


@pytest.mark.parametrize("stop", [False, True])
def test_stop_or_loss_of_authority_never_fulfils(stop):
    s, p = case()
    promise(s)
    p.update(clock_at="2027-01-10T18:00:00Z", sms_opted_out=stop)
    observe(s, p, "Customer", stop, 2)
    assert s["promises"][0]["missed"] and s["risk"]
    assert not any(m["shared"] for m in s["history"])


def test_claim_is_versioned_and_private_findings_are_excluded():
    s, p = case()
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "Staff A")
    with pytest.raises(ValueError):
        staff_command(s, {"operation": "claim", "id": 1, "task_revision": 2}, "b", "Staff B")
    report = {
        "operation": "complete",
        "id": 1,
        "task_revision": 2,
        "verified": True,
        "summary": "Driver delayed.",
        "depot": "North depot",
        "private": "confidential",
    }
    message(s, p, "I'm heading out at 17:50")
    execute(
        s,
        "record_constraint",
        {"message": s["history"][-1]["id"], "relation": "until", "time": "2027-01-10T17:50Z"},
    )
    with pytest.raises(ValueError):
        staff_command(s, report, "a", "Staff A")
    staff_command(s, dict(report, task_revision=3), "a", "Staff A")
    assert "confidential" not in json.dumps(projection(s))
    staff_command(s, dict(report, operation="correct", summary="New route."), "b", "Staff B")
    assert (latest(s) or {})["summary"] == "New route."
    assert s["findings"][0]["state"] == "superseded"
    p.update(scan_at="2027-01-10T15:30:00Z", clock_at="2027-01-10T15:31:00Z")
    observe(s, p, "Customer", True, 1)
    assert latest(s) is None


def test_clock_handles_both_dst_transitions():
    assert local_time("2027-06-05T11:00") == "2027-06-05T10:00:00+00:00"
    for day in ("2027-03-28", "2027-10-31"):
        with pytest.raises(ValueError):
            local_time(day + "T01:30")


def test_customer_time_needs_evidence_and_contact_details_stay_out_of_model():
    s, p = case()
    message(s, p, "I am home until 6pm. Phone 07123 456789.")
    assert "456789" not in json.dumps(projection(s))
    with pytest.raises(ValueError):
        execute(
            s, "record_constraint", {"message": 2, "time": "2027-01-10T20:00Z", "relation": "until"}
        )


def test_offline_correction_and_late_report_do_not_reuse_old_coverage():
    s, p = case()
    promise(s)
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "First operator")
    staff_command(s, {"operation": "no_answer", "id": 1, "task_revision": 2}, "a", "First operator")
    p["clock_at"] = "2027-01-10T17:25:00Z"
    observe(s, p, "Customer", True, 1)
    receipt = s["promises"][0]["receipt"]
    staff_command(
        s,
        {"operation": "reassign", "id": 1, "task_revision": 3, "private": "Shift changed"},
        "b",
        "Next operator",
    )
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 4,
            "summary": "On the way.",
            "depot": "North depot",
            "verified": True,
        },
        "b",
        "Next operator",
    )
    run(s, send("sms", finding=1), draft("📬"), assess())
    assert s["promises"][0]["receipt"] == receipt
    assert [r["body"] for r in s["history"] if r["shared"]] == ["⏳", "📬"]


def test_private_review_survives_restart_and_permissions_are_not_model_arguments():
    s, p = case()
    execute(s, "schedule_review", {"event": "tracking", "at": "2027-01-10T20:00Z"})
    s = json.loads(json.dumps(s))
    p.update(clock_at="2027-01-10T16:00Z", scan_at="2027-01-10T15:45Z")
    observe(s, p, "Customer", True, 1)
    assert "review" in s["reasons"] and not s["jobs"]
    with pytest.raises(ValueError):
        execute(s, "request_assistance", {"question": "eta", "case_id": "someone else"})


def test_incoming_sms_cannot_create_phone_permission():
    s, p = case()
    message(s, p, "Please text me at 18:00", "sms")
    with pytest.raises(ValueError):
        execute(
            s,
            "make_commitment",
            {
                "kind": "update",
                "channel": "sms",
                "review": "2027-01-10T17:30Z",
                "deadline": "2027-01-10T18:00Z",
            },
        )
    assert not s["sms"] and not s["promises"]


@pytest.mark.parametrize("channel", ["web", "sms"])
def test_private_check_is_not_authority_for_a_text(channel):
    s, p = case()
    message(s, p, "?")
    with pytest.raises(ValueError):
        execute(s, "make_commitment", dict(late(), kind="check", channel="sms"))
    with pytest.raises(ValueError):
        communicate(s, channel, "x", 1)


@pytest.mark.parametrize("later", [True, False])
def test_availability_uses_original_day_and_ignores_separate_contact_time(later):
    s, p = case()
    message(
        s,
        p,
        "I can stay in until noon tomorrow. Please text me by 8:30 tomorrow morning even if you haven't heard anything.",
    )
    if later:
        s["reasons"] = []
        p["clock_at"] = "2027-01-11T08:00Z"
        observe(s, p, "Customer", True, 1)
    assert case_view(projection(s))["last_customer_message"]["id"] == 1
    a = {"message": 1, "time": "2027-01-11T12:00Z", "relation": "until"}

    for _ in range(2):
        execute(s, "record_constraint", a)
    assert len(s["constraints"]) == 1
    with pytest.raises(ValueError):
        execute(s, "record_constraint", dict(a, time="2027-01-11T08:30Z"))
    message(s, p, "Actually I can't stay home.")
    with pytest.raises(ValueError):
        execute(s, "record_constraint", a)


def planning_case(body="I’m only home until midday tomorrow.", review="2027-01-11T08:00"):
    s, p = case()
    s["sms"] = True
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "Day shift")
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 2,
            "verified": True,
            "depot": "North depot",
            "summary": "Routes assigned tomorrow.",
            "review": review,
        },
        "a",
        "Day shift",
    )
    communicate(s, "sms", "🛻", finding=1)
    s["reasons"] = []
    message(s, p, body, "sms")
    execute(
        s,
        "record_constraint",
        {"message": s["history"][-1]["id"], "time": "2027-01-11T12:00Z", "relation": "until"},
    )
    return s, p


@pytest.mark.parametrize("hour", ["08:25", "09:10"])
def test_proactive_deadline_in_authorised_case(hour):
    s, _ = planning_case()
    run(
        s,
        (
            "make_commitment",
            {
                "kind": "update",
                "channel": "sms",
                "review": "2027-01-11T08:00Z",
                "deadline": "2027-01-11T" + hour + "Z",
            },
        ),
        send("sms"),
        draft(holding="⏳", delivered="📬"),
        assess("proactive"),
    )
    assert (current(s, "promises") or {})["deadline"][11:16] == hour
    assert "backup" not in json.dumps(projection(s))


@pytest.mark.parametrize(
    "review,deadline",
    [("07:00", "07:30"), ("10:00", "13:00"), ("08:30", "12:00"), ("08:45", "08:45")],
)
def test_proactive_deadline_respects_both_clocks(review, deadline):
    s, _ = planning_case()
    with pytest.raises(ValueError):
        execute(
            s,
            "make_commitment",
            {
                "kind": "update",
                "channel": "sms",
                "review": "2027-01-11T" + review + "Z",
                "deadline": "2027-01-11T" + deadline + "Z",
            },
        )
    assert not s["promises"]


def test_blocked_channel_stops_language_model_and_offline_release():
    s, p = case()
    message(s, p, "?")
    p["sms_opted_out"] = True
    observe(s, p, "Customer", True, 1)
    for name in ("make_commitment", "offer_follow_up"):
        with pytest.raises(ValueError):
            execute(s, name, late())


def test_switch_to_web_keeps_the_condition_and_time_and_revokes_sms():
    s, p = case()
    promise(s, "late")
    message(s, p, "?")
    run(s, ("move_to_web", {"id": 1}), send(), draft(holding="⏳"), assess("web"))
    new = current(s, "promises")
    assert new
    assert not s["sms"] and new["kind"] == "late" and new["channel"] == "web"
    assert new["deadline"] == s["promises"][0]["deadline"]
    p["clock_at"] = "2027-01-10T17:00Z"
    observe(s, p, "Customer", True, 1)
    run(s, send(covers=2), draft(), assess())
    assert s["promises"][-1]["state"] == "fulfilled"


@pytest.mark.parametrize(
    "change", [{"channel": "web"}, {"kind": "update"}, {"review": "2027-01-10T17:10Z"}]
)
def test_revision_cannot_reinterpret_existing_terms(change):
    s, p = case()
    promise(s, "late")
    message(s, p, "?")
    with pytest.raises(ValueError):
        execute(deepcopy(s), "revise_commitment", dict(late(), **change))


def test_watch_needs_real_work_and_cannot_outlive_the_answer():
    s, p = case()
    message(s, p, "Any news?")
    terms = {
        "channel": "web",
        "kind": "watch",
        "review": "2027-01-10T15:30Z",
        "deadline": "2027-01-10T16:00Z",
    }
    with pytest.raises(ValueError):
        execute(s, "offer_follow_up", terms)
    task(s, "eta", False)
    execute(s, "offer_follow_up", terms)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "r", "Robin")
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 2,
            "verified": True,
            "depot": "East depot",
            "summary": "Driver delayed.",
        },
        "r",
        "Robin",
    )
    assert not current(s, "offers")
    with pytest.raises(ValueError):
        customer_command(s, {"operation": "accept", "id": 1})


def test_pending_no_answer_cannot_produce_a_second_holding_message():
    s, p = case()
    promise(s)
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "t", "Terri")
    p["clock_at"] = "2027-01-10T17:01Z"
    observe(s, p, "Customer", True, 1)
    staff_command(s, {"operation": "no_answer", "id": 1, "task_revision": 2}, "t", "Terri")
    assert "no_answer" in s["reasons"]
    for minute in ("25", "29", "34"):
        p["clock_at"] = f"2027-01-10T17:{minute}Z"
        observe(s, p, "Customer", True, 1)
        assert not s["reasons"]
    assert [r["body"] for r in s["history"] if r["shared"]] == ["⏳"]
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 3,
            "summary": "Loaded.",
            "depot": "North",
            "verified": True,
        },
        "t",
        "Terri",
    )
    assert s["reasons"] == ["finding"]


def test_depot_opening_prevents_premature_chase():
    s, p = case()
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "Staff A")
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 2,
            "verified": True,
            "depot": "North depot",
            "summary": "Routes available tomorrow.",
            "review": "2027-01-11T08:00",
        },
        "a",
        "Staff A",
    )
    task(s, "route", False)
    p["clock_at"] = "2027-01-11T08:00Z"
    observe(s, p, "Customer", True, 1)
    assert s["tasks"][-1]["due"] == "2027-01-11T08:30:00+00:00"
    assert not s["tasks"][-1].get("escalated")


def test_review_without_news_does_not_repeat_the_scan_and_task():
    s, p = case()
    promise(s)
    task(s, "route", False)
    p["clock_at"] = "2027-01-10T17:00Z"
    observe(s, p, "Customer", True, 1)
    with pytest.raises(ValueError):
        execute(s, "compose_update", {"channel": "sms", "body": "x"})
    execute(s, "record_no_action", {"reason": "await_dispatch"})
    assert not any(m["shared"] for m in s["history"])
    assert current(s, "promises")


@pytest.mark.parametrize("review", ["17:28", "17:30"])
def test_holding_update_retires_only_related_timers(review):
    s, p = case()
    promise(s)
    task(s, "eta", False)
    p["clock_at"] = "2027-01-10T17:20Z"
    observe(s, p, "Customer", True, 1)
    execute(s, "schedule_review", {"at": "2027-01-10T" + review + "Z", "event": "time"})
    execute(s, "schedule_review", {"at": "2027-01-10T18:00Z", "event": "finding"})
    run(s, ("record_no_action", {"reason": "await_dispatch"}), assess())
    for minute in ["25", "30"]:
        p["clock_at"] = "2027-01-10T17:" + minute + "Z"
        observe(s, p, "Customer", True, 1)
    assert not s["reasons"]
    assert [j["event"] for j in s["jobs"]] == ["finding"]
    assert [m["body"] for m in s["history"] if m["shared"]] == ["⏳"]


def test_no_early_depot_contact_even_if_described_as_directly_requested():
    s, _ = planning_case(review="2027-01-11T13:00")
    with pytest.raises(ValueError):
        execute(
            s,
            "make_commitment",
            {
                "channel": "sms",
                "kind": "update",
                "review": "2027-01-11T09:00Z",
                "deadline": "2027-01-11T10:00Z",
            },
        )
    assert not s["promises"]


def test_reporting_staff_request_requires_real_work():
    s, _ = case()
    interpretation = Reading(effect="staff_request", safe_backups=True)
    with pytest.raises(ValueError):
        match_reading(s, [], interpretation)
    task(s, "eta", False)
    match_reading(s, [], interpretation)


def test_no_blind_fallback_when_an_unshared_answer_is_waiting():
    s, p = case()
    promise(s)
    task(s, "eta", False)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "Staff")
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 2,
            "depot": "Depot",
            "summary": "📦",
            "verified": True,
        },
        "a",
        "Staff",
    )
    p["clock_at"] = "2027-01-10T17:25Z"
    observe(s, p, "Customer", True, 1)
    assert "finding" in s["reasons"]
    assert s["promises"][0]["state"] == "active"
    assert not any(m["shared"] for m in s["history"])


def test_missing_draft_does_not_invent_a_receipt():
    s, p = case()
    promise(s)
    del s["promises"][0]["backup"]
    p["clock_at"] = "2027-01-10T17:30Z"
    observe(s, p, "Customer", True, 1)
    assert s["risk"] and "receipt" not in s["promises"][0]
    assert current(s, "tasks")


def test_only_the_real_finding_can_discharge_early():
    s, _ = case()
    promise(s)
    s["channel"] = "sms"
    task(s, "route", False)
    with pytest.raises(ValueError):
        communicate(s, "sms", "x", 1, finding=1)
    staff_command(s, {"operation": "claim", "id": 1, "task_revision": 1}, "a", "Staff")
    staff_command(
        s,
        {
            "operation": "complete",
            "id": 1,
            "task_revision": 2,
            "depot": "Site",
            "summary": "📦",
            "verified": True,
        },
        "a",
        "Staff",
    )
    with pytest.raises(ValueError):
        communicate(s, "sms", "x", finding=1)
    run(s, send("sms", finding=1, covers=1), draft("abc"), assess())
    assert (latest(s) or {})["shared"] == s["promises"][0]["receipt"]
    assert s["history"][-2]["body"] == "abc"


def test_message_privacy_and_approval_info_stay_out_of_next_prompt():
    s, p = case()
    message(s, p, "abc@example.invalid +44 (0) 7712 345678")
    assert "example.invalid" not in json.dumps(projection(s))
    assert "345678" not in json.dumps(projection(s))
    run(s, send(), draft(), assess())
    assert "topics" not in json.dumps(projection(s))


@pytest.mark.parametrize(
    "incorrect",
    [
        {"effect": "offer"},
        {"effect": "unsupported"},
        {"kind": "update"},
        {"channel": "web"},
        {"deadline": "2027-01-10T17:01"},
        {"safe_backups": False},
        {"review": "2027-01-09T17:00"},
    ],
)
def test_recipient_interpretation_must_agree_with_actual_obligation(incorrect):
    s, _ = case()
    promise(s, "late")
    fields = {
        "effect": "promise",
        "kind": "late",
        "channel": "sms",
        "deadline": "2027-01-10T17:00",
        "safe_backups": True,
    }
    match_reading(s, [], Reading.model_validate(fields))
    with pytest.raises(ValueError):
        match_reading(s, [], Reading.model_validate(fields | incorrect))


def test_proposal_cannot_sound_like_saved_promise():
    s, p = case()
    message(s, p, "?")
    execute(s, "offer_follow_up", late())
    reading = Reading(
        effect="promise", kind="late", channel="sms", deadline="2027-01-10T17:00", safe_backups=True
    )
    with pytest.raises(ValueError):
        match_reading(s, [{"name": "offer_follow_up"}], reading)
    with pytest.raises(ValueError):
        match_reading(case()[0], [], reading)


def test_draft_cannot_supply_metadata_or_change_recipient():
    s, p = case()
    message(s, p, "?")
    run(s, send(), draft(phone="07123456789"), send(), draft("ok"), assess())
    assert s["history"][-2]["body"] == "ok"

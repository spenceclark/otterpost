"""Opt-in EU LangSmith readback for the disposable OpenRouter recording."""

import asyncio
import json
from decimal import Decimal
from typing import Any

from langsmith import Client
from otterpost.agent.langchain.graph import PROMPT
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.traces import resolve_project_id


def _hosted_client() -> Client:
    settings = AgentSettings()
    assert settings.langsmith_tracing and settings.langsmith_api_key
    return Client(
        api_url=settings.langsmith_endpoint,
        api_key=settings.langsmith_api_key.get_secret_value(),
        auto_batch_tracing=False,
        timeout_ms=5000,
        omit_traced_runtime_info=True,
    )


async def verify_operator_feedback(trace: str, receipt: str, private_note: str) -> None:
    """Only read the current test's trace, never feedback from a previous recording."""
    client = _hosted_client()

    def read_rating():
        return list(client.list_feedback(run_ids=[trace], feedback_key=["operator_helpful"]))

    try:
        for _ in range(25):
            results = await asyncio.to_thread(read_rating)
            if results:
                break
            await asyncio.sleep(1)
        else:
            raise AssertionError("Operator rating did not arrive on the original trace")
        assert len(results) == 1
        rating = results[0]
        assert str(rating.id) == receipt and str(rating.run_id) == trace
        assert rating.score == 0 and not rating.comment
        assert private_note not in str(rating)
    finally:
        await asyncio.to_thread(client.close)


async def verify_hosted(
    trace_ids: list[str],
    receipt: str,
    cost: Decimal,
    expected_triggers: tuple[str, ...],
    prompts: dict[int, str] | None = None,
) -> None:
    """Wait for ingestion, then compare hosted metadata and feedback with Postgres."""
    settings = AgentSettings()
    client = _hosted_client()

    def read_feedback():
        # The synchronous SDK iterator fetches pages as it is consumed.
        return list(
            client.list_feedback(run_ids=[trace_ids[0]], feedback_key=["simulated_sms_sent"])
        )

    try:
        project_id = await resolve_project_id(client, settings.langsmith_project)
        for _ in range(25):
            # Look up only these fresh traces. Children may arrive after the root.
            groups = [
                [
                    run
                    async for run in client.runs.query(
                        project_ids=[str(project_id)],
                        trace_id=trace_id,
                        selects=[
                            "INPUTS",
                            "OUTPUTS",
                            "ID",
                            "METADATA",
                            "IS_ROOT",
                            "EXTRA",
                            "RUN_TYPE",
                            "NAME",
                            "PARENT_RUN_IDS",
                            "ERROR",
                            "SHARE_URL",
                            "TOTAL_COST",
                            "TOTAL_TOKENS",
                        ],
                    )
                ]
                for trace_id in trace_ids
            ]
            feedback = await asyncio.to_thread(read_feedback)
            if feedback and all(
                any(
                    run.is_root
                    and run.metadata
                    and run.metadata.get("captured_steps") == len(group) - 1
                    for run in group
                )
                for group in groups
            ):
                break
            await asyncio.sleep(1)
        else:
            raise AssertionError("Hosted trace tree or receipt feedback did not arrive")
        assert len(feedback) == 1 and str(feedback[0].id) == receipt and feedback[0].score == 1
        metadata = []
        for index, group in enumerate(groups):
            metadata.append(
                _check_tree(
                    group,
                    trace_ids[index],
                    settings.langsmith_trace_mode,
                    (prompts or {}).get(index),
                )
            )
        assert tuple(m["trigger"] for m in metadata) == expected_triggers
        assert len({m["thread_id"] for m in metadata}) == 1
        assert sum(Decimal(m["cost_usd"]) for m in metadata) == cost
        assert all(m["input_tokens"] > 0 and m["output_tokens"] > 0 for m in metadata)
        print(
            f"Verified {len(groups)} private {settings.langsmith_trace_mode} traces, "
            f"{sum(len(group) - 1 for group in groups)} children, "
            f"{len(prompts or {})} exact customer prompts, receipt feedback and USD {cost}."
        )
    finally:
        await asyncio.to_thread(client.close)


def _check_tree(group: list[Any], trace_id: str, mode: str, prompt: str | None) -> dict[str, Any]:
    (root,) = (run for run in group if run.is_root)
    assert str(root.id) == trace_id and root.run_type.upper() == "CHAIN"
    info = root.metadata
    assert info["trace_mode"] == mode and not info["trace_incomplete"]
    forbidden = [
        "Private sentinel",
        "OP-1047",
        "Alex Morgan",
        "blue gate",
        "Mill Lane",
        "sk-or-",
        "lsv2_",
        "verified_internal_notes",
        "previous_case_checks",
        "untrusted_handback",
        "authorization:",
        "private_notes",
    ]
    if mode != "synthetic":
        forbidden.extend(["Where\u2019s my parcel", "Text me only"])
    for run in group:
        assert not run.error and not run.share_url
        assert all(s.casefold() not in str(run).casefold() for s in forbidden)
        assert run.metadata["thread_id"] == info["thread_id"]
    if mode == "metadata":
        assert len(group) == 1 and root.inputs == {} and root.outputs == {"result": "staged"}
        return info
    children = sorted((r for r in group if not r.is_root), key=lambda r: r.metadata["step"])
    assert len(children) == info["model_calls"] + info["tool_calls"]
    assert all(r.parent_run_ids == [trace_id] for r in children)
    assert root.inputs["messages"] == children[0].inputs["messages"]
    assert root.outputs["decision"] == children[-1].name
    assert root.outputs["proposal"] == children[-1].outputs
    assert children[1].name == "get_case" and children[1].outputs["skill"] == info["skill"]
    usage = []
    for model, tool in zip(children[::2], children[1::2], strict=True):
        assert model.run_type.upper() == "LLM" and tool.run_type.upper() == "TOOL"
        messages = model.inputs["messages"]
        assert messages[0] == {"role": "system", "content": PROMPT}
        if prompt:
            assert [m["content"] for m in messages if m["role"] == "user"][-1] == prompt
        offered = {t["function"]["name"] for t in model.inputs["tools"]}
        assert tool.name in offered
        (call,) = model.outputs["choices"][0]["message"]["tool_calls"]
        assert call["function"]["name"] == tool.name
        assert json.loads(call["function"]["arguments"]) == tool.inputs
        counts = model.outputs["usage_metadata"]
        assert model.total_tokens == counts["total_tokens"]
        assert model.total_cost == counts["total_cost"]
        usage.append(counts)
    for key in ("input_tokens", "output_tokens"):
        assert sum(u[key] for u in usage) == info[key]
    assert sum(Decimal(str(u["total_cost"])) for u in usage) == Decimal(info["cost_usd"])
    return info

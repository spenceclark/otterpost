"""Opt-in EU LangSmith readback for the disposable OpenRouter recording."""

import asyncio
from decimal import Decimal

from langsmith import Client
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
    trace_ids: list[str], receipt: str, cost: Decimal, expected_triggers: tuple[str, ...]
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
        runs = []
        for _ in range(20):
            # Only this recording's newly created traces are relevant. Keep the
            # v2 default 24-hour window and check every page for unexpected children.
            runs = [
                run
                for trace_id in trace_ids
                async for run in client.runs.query(
                    project_ids=[str(project_id)],
                    trace_id=trace_id,
                    selects=["INPUTS", "OUTPUTS", "ID", "METADATA", "IS_ROOT", "EXTRA"],
                )
            ]
            feedback = await asyncio.to_thread(read_feedback)
            if feedback and len(runs) >= len(trace_ids):
                break
            await asyncio.sleep(1)
        else:
            raise AssertionError("Hosted traces or receipt feedback did not arrive")
        assert len(feedback) == 1 and str(feedback[0].id) == receipt and feedback[0].score == 1
        # Query by trace so any accidental nested model or tool export fails this check.
        assert [str(run.id) for run in runs] == trace_ids
        metadata = []
        for run in runs:
            assert run.inputs == {} and run.outputs == {"result": "staged"}
            assert run.is_root
            assert all(
                s.casefold() not in str(run).casefold()
                for s in (
                    "Private sentinel",
                    "Where’s my parcel",
                    "Text me only",
                    "OP-1047",
                    "Alex Morgan",
                    "blue gate",
                    "Mill Lane",
                    "sk-or-",
                    "lsv2_",
                )
            )
            assert run.metadata
            metadata.append(run.metadata)
        assert tuple(m["trigger"] for m in metadata) == expected_triggers
        assert len({m["thread_id"] for m in metadata}) == 1
        assert sum(Decimal(m["cost_usd"]) for m in metadata) == cost
        assert all(m["input_tokens"] > 0 and m["output_tokens"] > 0 for m in metadata)
        print(
            f"Verified {len(runs)} metadata-only traces, receipt feedback and USD {cost} of inference."
        )
    finally:
        await asyncio.to_thread(client.close)

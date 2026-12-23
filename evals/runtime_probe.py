"""Run as the restricted Otto identity inside disposable Compose only."""

import asyncio
import os
import sys
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from otterpost.adapters.platform import Command, Eligible, Event, Platform
from otterpost.adapters.postgres import Connection
from otterpost.adapters.spend import SpendLedger
from otterpost.agent.harness import BudgetExhausted
from otterpost.agent.langchain.models import AgentSettings, ScriptedChat
from otterpost.agent.langchain.planner import open_planner
from otterpost.hosting import secret
from otterpost.runtime.batches import claim, renew
from otterpost.runtime.commit import finish, stage
from otterpost.runtime.reviews import accept, schedule_review
from otterpost.runtime.worker import Pool, Workers
from psycopg.errors import InsufficientPrivilege
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


async def check_spend(pool: Pool) -> None:
    """Exercise real Postgres contention, settlement and rollover on synthetic rows."""
    async with pool.connection() as db:
        row = await (
            await db.execute(
                """SELECT coalesce(sum(coalesce(cost_usd,reserved_usd)),0) AS used
               FROM otto.inference_calls
               WHERE billing_day=(clock_timestamp() AT TIME ZONE 'UTC')::date"""
            )
        ).fetchone()
        assert row
    limit = row["used"] + Decimal("0.01")
    batch = uuid4()
    ledger = SpendLedger(pool, limit)
    results = await asyncio.gather(
        ledger.reserve(batch, Decimal("0.008")),
        SpendLedger(pool, limit).reserve(batch, Decimal("0.008")),
        return_exceptions=True,
    )
    assert sum(isinstance(r, BudgetExhausted) for r in results) == 1
    call = next(r for r in results if isinstance(r, UUID))
    await ledger.settle(call, Decimal("0.002"), 100, 10)
    # Settlement is idempotent. A missing cost retains the full remainder.
    await ledger.settle(call, Decimal(0), 0, 0)
    unknown = await ledger.reserve(batch, Decimal("0.008"))
    await ledger.settle(unknown, None, 10, 5)
    try:
        await SpendLedger(pool, limit).reserve(batch, Decimal("0.000001"))
    except BudgetExhausted:
        pass
    else:
        raise AssertionError("A new worker bypassed the daily limit")
    async with pool.connection() as db:
        # Age only our synthetic charges. The simulator's clock has no effect.
        await db.execute(
            "UPDATE otto.inference_calls SET billing_day=billing_day-1 WHERE batch_id=%s",
            (batch,),
        )
    after_midnight = await ledger.reserve(batch, Decimal("0.01"))
    await ledger.settle(after_midnight, Decimal(0), 0, 0)

    try:
        await SpendLedger(pool, Decimal(0)).reserve(batch, Decimal("0.001"))
    except BudgetExhausted:
        pass
    else:
        raise AssertionError("Zero limit permitted inference")


async def probe(which: str, pool: Pool, client: Platform) -> None:
    # A leaked role or an accidental grant fails the drill even if the
    # production worker never issues either query.
    for statement in (
        "SELECT * FROM otterpost.cases LIMIT 0",
        "UPDATE otterpost.cases SET owner='otto' WHERE false",
    ):
        try:
            async with pool.connection() as db:
                await db.execute(statement)
        except InsufficientPrivilege:
            pass
        else:
            raise AssertionError("Agent can access operations")

    ref = "OP-1047"
    current = await client.read(ref)
    p = current.parcel
    assert current.case_id and p.reference == ref and p.customer_name == "Customer"
    assert "Private sentinel" not in (await client.http.get("/internal/cases/" + ref)).text
    if which == "booking":
        assert current.finding and p.evidence_id and "book" in current.actions
        assert "standard-am" in current.delivery_options
        cmd = Command(
            action="book",
            request_id=uuid4(),
            expected_version=p.control_version,
            slot="standard-am",
            evidence_id=p.evidence_id,
        )
        async with pool.connection() as db:
            event = Event(
                source="platform",
                schema_version=1,
                event_id=uuid4(),
                workspace_id=current.workspace_id,
                case_id=current.case_id,
                reference=ref,
                case_version=p.control_version,
                assignment=current.assignment,
                event_type="operator.completed",
                sequence=10,
                occurred_at=p.clock_at,
                actor_kind="operator",
                actor_id=uuid4(),
                causation_id=uuid4(),
                correlation_id=current.case_id,
                payload={"evidence_id": str(p.evidence_id)},
            )
            assert await accept(db, event)
            work = await claim(db)
            assert work
            cmd = cmd.model_copy(update={"request_id": work.batch_id})
            assert await stage(db, work, cmd, None)
        # Close the stream without reading the accepted operation. Retry from
        # persisted bytes with the old version after .NET has already committed.
        async with client.http.stream(
            "POST", f"/internal/cases/{ref}/actions", json=cmd.model_dump(mode="json")
        ) as response:
            assert response.status_code == 202
        async with pool.connection() as db:
            saved = await (
                await db.execute("SELECT command FROM otto.batches WHERE id=%s", (work.batch_id,))
            ).fetchone()
            assert saved
        original = await client.submit(ref, Command.model_validate(saved["command"]))
        assert await client.submit(ref, cmd) == original
        async with pool.connection() as db:
            await finish(db, work, "committed", original)
        conflict = await client.http.post(
            "/internal/cases/" + ref + "/actions",
            json={**cmd.model_dump(mode="json"), "slot": "premium-am"},
        )
        assert conflict.status_code == 409
        return

    for action in (
        "approve",
        "late_finding",
        "reconcile",
        "handback",
        "feedback",
        "reopen_dispute",
        "resolve_dispute",
        "release_sms",
        "sms_select",
        "sms_stop",
    ):
        denied = await client.http.post(
            "/internal/cases/" + ref + "/actions",
            json={
                "action": action,
                "request_id": str(uuid4()),
                "expected_version": p.control_version,
            },
        )
        assert denied.status_code == 403

    async with open_planner(
        os.environ["OTTO_DSN"], AgentSettings(model_provider="scripted"), pool
    ) as planner:
        if which == "outage":
            # The vendor has accepted this request while the ordinary worker
            # is stopped. Admit its actual event ID before normal relay replay.
            assert current.request_event
            async with pool.connection() as db:
                assert await accept(
                    db,
                    Event(
                        source="platform",
                        schema_version=1,
                        event_id=current.request_event,
                        workspace_id=current.workspace_id,
                        case_id=current.case_id,
                        reference=ref,
                        case_version=p.control_version,
                        assignment=current.assignment,
                        event_type="customer.followup_requested",
                        sequence=1,
                        occurred_at=p.clock_at,
                        actor_kind="customer",
                        actor_id=uuid4(),
                        causation_id=uuid4(),
                        correlation_id=current.case_id,
                        payload={"body": "Text me only if late."},
                    ),
                )
            worker = Workers(pool, planner, client)
            with patch.object(
                ScriptedChat, "_agenerate", side_effect=TimeoutError("private sentinel")
            ) as model:
                async with asyncio.timeout(25):
                    while True:
                        await worker.process("test")
                        async with pool.connection() as db:
                            failed = await (
                                await db.execute(
                                    "SELECT 1 FROM otto.inbox WHERE id=%s AND status='failed'",
                                    (current.request_event,),
                                )
                            ).fetchone()
                        if failed:
                            break
                        await asyncio.sleep(0.25)
                assert model.call_count == 3
            return
        if which == "abandon":
            await check_spend(pool)
            async with pool.connection() as db:
                for item in await client.eligible():
                    event = Event(
                        source="platform",
                        schema_version=1,
                        event_id=uuid4(),
                        workspace_id=item.workspace_id,
                        case_id=item.case_id,
                        reference=item.reference,
                        case_version=item.case_version,
                        assignment=item.assignment,
                        event_type="customer.message",
                        sequence=1,
                        occurred_at=p.clock_at,
                        actor_kind="customer",
                        actor_id=uuid4(),
                        causation_id=uuid4(),
                        correlation_id=item.case_id,
                        payload={"body": "Any update?"},
                    )
                    assert await accept(db, event)
                    assert not await accept(db, event)
                await db.execute("UPDATE otto.inbox SET received_at=now()-interval '3 seconds'")
            async with pool.connection() as db, pool.connection() as contender:
                first = await claim(db)
                second = await claim(contender)
                assert first and second and first.key != second.key
            # Leave the first graph checkpoint intact but no command journal.
            plan = await planner(first.batch((await client.read(first.reference)).parcel))
            assert plan.execution and not plan.execution.restored
            # The second process dies just after the platform commit.
            cmd = Command(
                action="reply",
                request_id=second.batch_id,
                expected_version=p.control_version,
                body="We received your message.",
            )
            async with pool.connection() as db:
                assert await stage(db, second, cmd, None)
            await client.submit(second.reference, cmd)
        else:
            async with pool.connection() as db:
                await db.execute(
                    "UPDATE otto.lanes SET lease_until=now() WHERE lease_until IS NOT NULL"
                )
            worker = Workers(pool, planner, client)
            for _ in range(3):
                await worker.process("test")
            async with pool.connection() as db:
                assert not await claim(db)
                rows = await db.execute("SELECT execution FROM otto.runs WHERE outcome='committed'")
                runs = await rows.fetchall()
                assert len(runs) == 3 and any(
                    r["execution"]
                    and r["execution"]["restored"]
                    and r["execution"]["model_calls"] == 0
                    for r in runs
                )
                assert (
                    len(
                        await (
                            await db.execute(
                                "SELECT receipt FROM otto.batches WHERE receipt IS NOT NULL"
                            )
                        ).fetchall()
                    )
                    == 3
                )
            async with pool.connection() as db:
                items = await client.eligible()
                for item in items:
                    jumped = Eligible.model_validate(
                        {**item.model_dump(), "clock_at": p.clock_at + timedelta(days=6)}
                    )
                    await schedule_review(db, jumped)
                    await schedule_review(db, jumped)
                work = await claim(db)
                assert work and not await renew(db, replace(work, fence=work.fence - 1))
                result = await (
                    await db.execute(
                        "SELECT count(*) AS n FROM otto.inbox WHERE event_type='review.due'"
                    )
                ).fetchone()
                assert result and result["n"] == 3
                await db.rollback()


async def main() -> None:
    assert os.environ["OTTERPOST_E2E"] == "1"
    async with (
        AsyncConnectionPool[Connection](
            os.environ["OTTO_DSN"],
            min_size=2,
            max_size=4,
            open=False,
            kwargs={"row_factory": dict_row},
        ) as pool,
        httpx.AsyncClient(
            base_url="http://bff:8000",
            headers={"Authorization": "Bearer " + secret("WORKER_TOKEN", "/keys/service")},
            trust_env=False,
        ) as http,
    ):
        await probe(sys.argv[1], pool, Platform(http))


if __name__ == "__main__":
    asyncio.run(main())

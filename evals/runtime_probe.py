"""Run inside a disposable backend container with the normal API stopped."""

import asyncio
import os
import sys
from dataclasses import replace
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
from otterpost.adapters.courier import Scan, ingest
from otterpost.adapters.intake import add_text, register, request_delay
from otterpost.adapters.postgres import Connection, load, resolve
from otterpost.adapters.spend import SpendLedger
from otterpost.agent.harness import BudgetExhausted
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.planner import open_planner
from otterpost.domain.contracts import Principal, TextInput
from otterpost.domain.promise import DemoCommand
from otterpost.runtime.batches import Batch, claim, renew
from otterpost.runtime.commit import commit
from otterpost.runtime.reviews import schedule_review
from otterpost.runtime.timers import dispatch, schedule
from otterpost.runtime.tracking import claim_poll, fetch, settle
from otterpost.runtime.worker import Planner, Pool, Workers
from otterpost.simulation.actions import apply
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import SecretStr


async def messages(db: Connection, username: str, reference: str, *texts: str) -> None:
    cursor = await db.execute(
        """SELECT workspace_id,id AS account_id,display_name,role
           FROM otterpost.accounts WHERE username=%s""",
        (username,),
    )
    row = await cursor.fetchone()
    assert row
    actor = Principal(**row)
    key = await resolve(db, actor, reference)
    case = await load(db, key, lock=True)
    for body in texts:
        await add_text(db, key, case, actor, TextInput(request_id=uuid4(), body=body))
    # Make the burst immediately eligible without altering the virtual clock.
    await db.execute(
        """UPDATE otterpost.inbox SET received_at=now()-interval '3 seconds'
           WHERE workspace_id=%s AND case_id=%s AND status='pending'""",
        (key.workspace_id, key.case_id),
    )


async def take(pool: Pool) -> Batch:
    async with pool.connection() as db:
        batch = await claim(db)
        assert batch
        return batch


async def abandon(pool: Pool, planner: Planner) -> None:
    async with pool.connection() as db:
        await messages(db, "alex", "OP-1047", "First", "Second")
    async with pool.connection() as db, pool.connection() as contender:
        first = await claim(db)
        assert first and [m.body for m in first.messages] == ["First", "Second"]
        assert await claim(contender) is None
    async with pool.connection() as db:
        assert await renew(db, first)
        await messages(db, "alex", "OP-1047", "After claim")
        await messages(db, "sam", "OP-1052", "Independent")
    # Leave a durable tool receipt but no business effects for the replacement process.
    draft = await planner(first)
    assert draft.execution and not draft.execution.restored
    other = await take(pool)
    assert other.key != first.key
    plan = await planner(other)
    async with pool.connection() as db:
        assert await commit(db, other, plan)
        assert not await commit(db, other, plan)
    # Exit this container with Alex's batch still leased. Sam's commit must survive.


async def recover(pool: Pool, planner: Planner) -> None:
    async with pool.connection() as db:
        assert await claim(db) is None
        await db.execute(
            """UPDATE otterpost.cases SET lease_until=clock_timestamp()-interval '1 second'
               WHERE lease_until IS NOT NULL"""
        )
    recovered = await take(pool)
    assert [m.body for m in recovered.messages] == ["First", "Second"]
    async with pool.connection() as db:
        prior = await (
            await db.execute("SELECT * FROM otterpost.runs WHERE outcome='expired'")
        ).fetchone()
        assert prior and prior["batch_id"] == recovered.batch_id
        assert recovered.thread_id != prior["thread_id"]
        stale = replace(recovered, fence=prior["lease_generation"], thread_id=prior["thread_id"])
        assert not await renew(db, stale)
        assert not await commit(db, stale, None, failed=True)
        assert await renew(db, recovered)
    plan = await planner(recovered)
    assert plan.execution and plan.execution.restored
    assert plan.execution.model_calls == 0 and plan.execution.thread_id == prior["thread_id"]
    async with pool.connection() as db, db.transaction(force_rollback=True):
        assert await commit(db, recovered, plan)
    async with pool.connection() as db:
        assert await commit(db, recovered, plan)
        assert not await commit(db, recovered, plan)
    next_turn = await take(pool)
    assert next_turn.thread_id == recovered.thread_id
    assert [m.body for m in next_turn.messages] == ["After claim"]
    draft = await planner(next_turn)
    async with pool.connection() as db:
        case = await load(db, next_turn.key, lock=True)
        row = await (
            await db.execute("""SELECT workspace_id,id AS account_id,display_name,role
            FROM otterpost.accounts WHERE username='alex'""")
        ).fetchone()
        assert row
        actor = Principal(**row)
        receipt, _ = await register(db, next_turn.key, actor, uuid4(), "subscribe")
        await request_delay(db, next_turn.key, case, actor, receipt, case.control_version)
        assert not await commit(db, next_turn, draft)
    replay = await take(pool)
    assert (
        replay.batch_id == next_turn.batch_id
        and replay.case.control_version > draft.control_version
    )
    replanned = await planner(replay)
    assert replanned.execution and not replanned.execution.restored
    async with pool.connection() as db:
        assert await commit(db, replay, replanned)
        rows = await db.execute("SELECT * FROM otterpost.timeline WHERE batch_id IS NOT NULL")
        assert len(await rows.fetchall()) == 3
    check = await take(pool)
    plan = await planner(check)
    assert plan.follow_ups
    # A customer can revoke consent while the first proposal is still in flight.
    async with pool.connection() as db:
        case = await load(db, check.key, lock=True)
        await apply(
            db,
            check.key,
            case,
            DemoCommand(action="cancel", request_id=uuid4(), expected_version=case.control_version),
        )
        assert not await commit(db, check, plan)
        case = await load(db, check.key, lock=True)
        assert not case.sms_consent and case.due_at is None
        receipt, _ = await register(db, check.key, actor, uuid4(), "subscribe")
        await request_delay(db, check.key, case, actor, receipt, case.control_version)
    replacement = await take(pool)
    assert replacement.thread_id != check.thread_id
    plan = await planner(replacement)
    async with pool.connection() as db:
        assert await commit(db, replacement, plan)
        assert await claim(db) is None


async def check_timers(pool: Pool) -> None:
    async with pool.connection() as db:
        # Two generations of the same promise. Delay processing of the old occurrence.
        await db.execute(
            """UPDATE otterpost.commitments SET generation=2 WHERE status='scheduled'"""
        )
        await db.execute("""UPDATE otterpost.workspaces SET clock_at=clock_at+interval '5 hours'""")
    async with pool.connection() as db, pool.connection() as contender:
        assert await schedule(db)
        assert not await schedule(contender)
    async with pool.connection() as db:
        assert not await schedule(db)
        await db.execute(
            """UPDATE otterpost.commitments SET generation=3,fired_at=NULL
               WHERE status='scheduled'"""
        )
    old = await take(pool)
    assert old.timer and old.timer.generation == 2
    async with pool.connection() as db:
        assert not await commit(db, old, None)
        assert await schedule(db)
    current = await take(pool)
    assert current.timer and current.timer.generation == 3
    async with pool.connection() as db:
        assert await commit(db, current, None)
        assert not await commit(db, current, None)
    # Exercise delivery between queue and send, then rewind only this transaction
    # so the same queued occurrence can also exercise explicit opt-out below.
    async with pool.connection() as db, db.transaction(force_rollback=True):
        scan = Scan(
            event_id=uuid4(),
            reference=current.case.reference,
            occurred_at=current.case.clock_at,
            status="delivered",
        )
        assert await ingest(db, current.key.workspace_id, scan) == "applied"
        assert not await dispatch(db)
        assert await (
            await db.execute("SELECT status, simulated_receipt FROM otterpost.sms_outbox")
        ).fetchall() == [{"status": "suppressed", "simulated_receipt": None}]
    async with pool.connection() as db:
        case = await load(db, current.key, lock=True)
        await apply(
            db,
            current.key,
            case,
            DemoCommand(action="cancel", request_id=uuid4(), expected_version=case.control_version),
        )
    async with pool.connection() as db:
        assert not await dispatch(db)
        outbox = await db.execute(
            "SELECT status, generation, simulated_receipt FROM otterpost.sms_outbox"
        )
        assert await outbox.fetchall() == [
            {"generation": 3, "status": "suppressed", "simulated_receipt": None}
        ]


async def failures(pool: Pool, planner: Planner) -> None:
    async with pool.connection() as db:
        await messages(db, "sam", "OP-1052", "Unprocessable")
    for attempt in range(3):
        batch = await take(pool)
        wrong = (await planner(batch)).model_copy(update={"batch_id": uuid4()})
        async with pool.connection() as db:
            assert not await commit(db, batch, wrong)
            assert await claim(db) is None
            if attempt < 2:
                await db.execute("UPDATE otterpost.batches SET retry_at=now() WHERE status='retry'")
    async with pool.connection() as db:
        failed = await db.execute("SELECT failures FROM otterpost.batches WHERE status='failed'")
        assert await failed.fetchall() == [{"failures": 3}]
        notes = await db.execute("SELECT audience FROM otterpost.timeline WHERE source='Worker'")
        assert await notes.fetchall() == [{"audience": "dispatch"}]


async def check_spend(pool: Pool) -> None:
    """Exercise real Postgres contention, settlement and rollover on synthetic rows."""
    async with pool.connection() as db:
        row = await (
            await db.execute(
                """SELECT coalesce(sum(coalesce(cost_usd,reserved_usd)),0) AS used
               FROM otterpost.inference_calls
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
            "UPDATE otterpost.inference_calls SET billing_day=billing_day-1 WHERE batch_id=%s",
            (batch,),
        )
    after_midnight = await ledger.reserve(batch, Decimal("0.01"))
    await ledger.settle(after_midnight, Decimal(0), 0, 0)

    # A zero limit reaches the real worker but must never reach the provider.
    async with pool.connection() as db:
        await messages(db, "sam", "OP-1052", "Can you check my delivery?")
    settings = AgentSettings(
        model_provider="openrouter",
        openrouter_api_key=SecretStr("unused-fixture"),
        inference_daily_limit_usd=Decimal(0),
        langsmith_tracing=False,
    )
    async with open_planner(os.environ["DATABASE_URL"], settings, pool) as planner:
        await Workers(pool, planner, planner.traces.receipt).process("test")
    async with pool.connection() as db:
        outcome = await (
            await db.execute(
                """SELECT t.audience,b.failures,b.status FROM otterpost.timeline t
               JOIN otterpost.batches b ON b.id=t.batch_id
               WHERE t.body LIKE 'Daily inference limit%'"""
            )
        ).fetchall()
        assert outcome == [{"audience": "dispatch", "failures": 1, "status": "failed"}]
        assert await claim(db) is None


async def check_schedules(pool: Pool) -> None:
    async with pool.connection() as db:
        # Test the production SQL at the boundary and one second before it.
        for day, utc in (("2027-03-28", "07"), ("2027-10-31", "08")):
            checks = await db.execute(
                """WITH tick AS (SELECT %s::date AS day, %s::timestamptz AS instant)
                   SELECT otterpost.review_day(instant - interval '1 second')=day-1 AS before,
                          otterpost.review_day(instant)=day AS due,
                          otterpost.review_at(day)=instant AS exact,
                          otterpost.review_at(day)-otterpost.review_at(day-1)=%s::interval AS elapsed
                   FROM tick""",
                (day, f"{day} {utc}:00+00", "23 hours" if utc == "07" else "25 hours"),
            )
            row = await checks.fetchone()
            assert row and all(row.values()), row
        await db.execute("UPDATE otterpost.workspaces SET clock_at='2026-12-27 08:05+00'")
        assert not await schedule_review(db)

    async with pool.connection() as db, pool.connection() as other:
        first = await claim_poll(db)
        second = await claim_poll(other)
        assert first and second and first.shipment_id != second.shipment_id
    # A slow earlier poll must not pick up a change staged after its claim.
    async with pool.connection() as db:
        case = await load(db, second, lock=True)
        await apply(
            db,
            second,
            case,
            DemoCommand(
                action="partner_delivered",
                request_id=uuid4(),
                expected_version=case.control_version,
            ),
        )
    async with httpx.AsyncClient(base_url=os.environ["PARTNER_URL"], trust_env=False) as partner:
        assert await fetch(partner, second) is None
    async with pool.connection() as db:
        third = await claim_poll(db)
        assert third and not await claim_poll(db)
        await db.execute(
            "UPDATE otterpost.tracking SET lease_until=now() WHERE claim_token=%s",
            (first.claim_token,),
        )
        replacement = await claim_poll(db)
        assert replacement and replacement.shipment_id == first.shipment_id
        assert not await settle(db, first, None)
        for poll in (replacement, second, third):
            assert await settle(db, poll, None)
        assert not await claim_poll(db)
        assert await schedule_review(db)
        assert await schedule_review(db)
    async with pool.connection() as db, pool.connection() as other:
        assert await schedule_review(db)
        assert not await schedule_review(other)
    async with pool.connection() as db:
        assert not await schedule_review(db)
        rows = await db.execute(
            """SELECT review_date::text, count(*) AS total FROM otterpost.inbox
               WHERE event_type='review.due' GROUP BY review_date"""
        )
        assert await rows.fetchall() == [{"review_date": "2026-12-27", "total": 3}]
        # Even an already claimed review must not report yesterday's decision.
        batch = await claim(db)
        assert batch and batch.review_date
        await db.execute("UPDATE otterpost.workspaces SET clock_at=clock_at+interval '1 day'")
        assert not await commit(db, batch, None)


async def main() -> None:
    if os.getenv("OTTERPOST_E2E") != "1":
        raise RuntimeError("Use the disposable Compose test runner.")
    async with (
        AsyncConnectionPool[Connection](
            os.environ["DATABASE_URL"],
            min_size=2,
            max_size=3,
            kwargs={"row_factory": dict_row},
            open=False,
        ) as pool,
        open_planner(
            os.environ["DATABASE_URL"],
            AgentSettings(model_provider="scripted", langsmith_tracing=False),
            pool,
        ) as planner,
    ):
        if sys.argv[1] == "abandon":
            await abandon(pool, planner)
        else:
            await recover(pool, planner)
            await check_timers(pool)
            await failures(pool, planner)
            await check_spend(pool)
            await check_schedules(pool)


if __name__ == "__main__":
    asyncio.run(main())

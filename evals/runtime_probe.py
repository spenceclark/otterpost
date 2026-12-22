"""Run inside a disposable backend container with the normal API stopped."""

import asyncio
import os
import sys
from dataclasses import replace
from uuid import uuid4

from otterpost.adapters.intake import add_text, register, request_delay
from otterpost.adapters.postgres import Connection, load, resolve
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.planner import open_planner
from otterpost.domain.contracts import Principal, TextInput
from otterpost.domain.promise import DemoCommand
from otterpost.runtime.batches import Batch, claim, renew
from otterpost.runtime.commit import commit
from otterpost.runtime.timers import dispatch, schedule
from otterpost.runtime.worker import Planner, Pool
from otterpost.simulation.actions import apply
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool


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
        ) as planner,
    ):
        if sys.argv[1] == "abandon":
            await abandon(pool, planner)
        else:
            await recover(pool, planner)
            await check_timers(pool)
            await failures(pool, planner)


if __name__ == "__main__":
    asyncio.run(main())

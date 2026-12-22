"""Supervise independent case workers and the scheduler without sleeping in transactions."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from time import monotonic

from psycopg import Error
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from otterpost.adapters.postgres import Connection
from otterpost.agent.harness import RunFailure, run_messages
from otterpost.domain.contracts import RunPlan
from otterpost.runtime.batches import LEASE, Batch, claim, renew
from otterpost.runtime.commit import commit
from otterpost.runtime.timers import dispatch, schedule

type Planner = Callable[[Batch], Awaitable[RunPlan]]
type Pool = AsyncConnectionPool[Connection]
logger = logging.getLogger(__name__)


async def plan_messages(batch: Batch) -> RunPlan:
    return await run_messages(
        case=batch.case, messages=batch.messages, batch_id=batch.batch_id, thread_id=batch.thread_id
    )


class Workers:
    def __init__(self, pool: Pool, planner: Planner) -> None:
        self.pool = pool
        self.planner = planner
        self.stop = asyncio.Event()
        self.beats: dict[str, float] = {}
        self.loops = {"timers": self.timers, "worker-1": self.process, "worker-2": self.process}

    def ready(self) -> bool:
        return all(
            name in self.beats and monotonic() - self.beats[name] < 10 for name in self.loops
        )

    async def run(self) -> None:
        async with asyncio.TaskGroup() as group:
            for name, step in self.loops.items():
                group.create_task(self.loop(name, step), name=name)

    async def loop(self, name: str, step: Callable[[str], Awaitable[None]]) -> None:
        while not self.stop.is_set():
            try:
                await step(name)
                self.beats[name] = monotonic()
            except Error, PoolTimeout:
                logger.warning("%s database transaction failed. Retrying.", name)
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=0.5)
            except TimeoutError:
                pass

    async def timers(self, name: str) -> None:
        async with self.pool.connection() as db:
            await schedule(db)
        async with self.pool.connection() as db:
            await dispatch(db)

    async def process(self, name: str) -> None:
        async with self.pool.connection() as db:
            batch = await claim(db)
        if batch is None:
            return
        if batch.timer:
            async with self.pool.connection() as db:
                await commit(db, batch, None)
            return

        # The planner owns no database connection. Only short renewals need one.
        plan = None
        failed = False
        task = asyncio.ensure_future(self.planner(batch))
        try:
            async with asyncio.timeout(90):
                while not task.done():
                    done, _ = await asyncio.wait({task}, timeout=LEASE.total_seconds() / 3)
                    if not done:
                        async with self.pool.connection() as db:
                            held = await renew(db, batch)
                        self.beats[name] = monotonic()
                        if not held:
                            async with self.pool.connection() as db:
                                await commit(db, batch, None, failed=True)
                            return
                plan = task.result()
        except RunFailure, TimeoutError, ValueError:
            # Provider errors can contain sensitive request data.
            logger.warning("Planner failed for batch %s", batch.batch_id)
            failed = True
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        async with self.pool.connection() as db:
            await commit(db, batch, plan, failed=failed)

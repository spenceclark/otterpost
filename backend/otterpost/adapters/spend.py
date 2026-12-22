"""Admit paid requests one at a time, without holding a transaction during inference."""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.postgres import Connection
from otterpost.agent.harness import BudgetExhausted


@dataclass(frozen=True)
class SpendLedger:
    pool: AsyncConnectionPool[Connection]
    daily_usd: Decimal

    async def reserve(self, batch_id: UUID, amount: Decimal) -> UUID:
        """Count unsettled requests at their full reservation, even after a crash."""
        async with self.pool.connection() as db:
            # The lock is database-wide across all workers, models and cases.
            # Take a fresh READ COMMITTED snapshot *after* waiting for it.
            await db.execute("SELECT pg_advisory_xact_lock(1049)")
            cursor = await db.execute(
                """WITH today AS (
                       SELECT (clock_timestamp() AT TIME ZONE 'UTC')::date AS day
                   )
                   INSERT INTO otterpost.inference_calls(batch_id,billing_day,reserved_usd)
                   SELECT %s, day, %s FROM today
                   WHERE %s + (
                       SELECT coalesce(sum(coalesce(cost_usd,reserved_usd)),0)
                       FROM otterpost.inference_calls WHERE billing_day=today.day
                   ) <= %s RETURNING id""",
                (batch_id, amount, amount, self.daily_usd),
            )
            row = await cursor.fetchone()
            if not row:
                raise BudgetExhausted("Daily inference limit reached")
            return row["id"]

    async def settle(self, call_id: UUID, cost: Decimal | None, inputs: int, outputs: int) -> None:
        """Charge reported cost to the original day. Missing cost keeps the hold."""
        async with self.pool.connection() as db:
            await db.execute("SELECT pg_advisory_xact_lock(1049)")
            await db.execute(
                """UPDATE otterpost.inference_calls
                   SET cost_usd=%s,input_tokens=%s,output_tokens=%s,finished_at=clock_timestamp()
                   WHERE id=%s AND finished_at IS NULL""",
                (cost, inputs, outputs, call_id),
            )

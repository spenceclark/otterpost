"""One fenced commit path for staged web replies and timer decisions."""

from random import uniform
from typing import Literal

from otterpost.adapters.postgres import Connection, record
from otterpost.domain.contracts import RunPlan
from otterpost.runtime.batches import Batch
from otterpost.runtime.timers import queue_sms


class InvalidPlan(ValueError):
    pass


def validate(batch: Batch, plan: RunPlan | None) -> None:
    if batch.timer is not None:
        if plan is not None or batch.messages:
            raise InvalidPlan("Timers cannot carry chat changes.")
        return
    if (
        not plan
        or plan.scope != batch.key
        or plan.batch_id != batch.batch_id
        or plan.control_version != batch.case.control_version
        or plan.event_ids != tuple(message.event_id for message in batch.messages)
    ):
        raise InvalidPlan("Plan does not match its batch.")
    # In this slice only an explicit customer opt-in can create a commitment.
    if plan.follow_ups or not plan.reply or not plan.reply.strip():
        raise InvalidPlan("Expected a web acknowledgement only.")


async def _finish(
    db: Connection,
    batch: Batch,
    outcome: Literal["committed", "superseded", "stale", "retry", "failed"],
) -> None:
    retry = outcome in ("stale", "retry")
    await db.execute(
        """UPDATE otterpost.runs SET outcome=%s,finished_at=clock_timestamp()
           WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND lease_generation=%s""",
        (outcome, *batch.ids, batch.fence),
    )
    await db.execute(
        """UPDATE otterpost.batches SET status=%s, failures=failures+%s,
             retry_at=CASE WHEN %s THEN clock_timestamp()+(power(2,failures)+%s)*interval '1 second'
                           ELSE NULL END
           WHERE workspace_id=%s AND case_id=%s AND id=%s""",
        (
            "retry" if retry else outcome,
            int(outcome in ("retry", "failed")),
            outcome == "retry",
            uniform(0, 0.5),
            *batch.ids,
        ),
    )
    if not retry:
        await db.execute(
            """UPDATE otterpost.inbox SET status=%s WHERE workspace_id=%s AND case_id=%s
               AND batch_id=%s AND status='claimed'""",
            ("processed" if outcome == "committed" else outcome, *batch.ids),
        )
    await db.execute(
        """UPDATE otterpost.cases SET lease_until=NULL
           WHERE workspace_id=%s AND id=%s AND lease_generation=%s""",
        (batch.key.workspace_id, batch.key.case_id, batch.fence),
    )


async def commit(
    db: Connection, batch: Batch, plan: RunPlan | None, *, failed: bool = False
) -> bool:
    """A lost fence cannot write anything, including a failure or a lease release."""
    await db.execute(
        "SELECT id FROM otterpost.cases WHERE workspace_id=%s AND id=%s FOR UPDATE",
        (batch.key.workspace_id, batch.key.case_id),
    )
    # Evaluate expiry after any wait for the case lock, using real database time.
    locked = await db.execute(
        """SELECT c.control_version,c.owner,c.resolved_at,b.failures
           FROM otterpost.cases c
           JOIN otterpost.batches b ON (b.workspace_id,b.case_id)=(c.workspace_id,c.id)
           WHERE c.workspace_id=%s AND c.id=%s AND b.id=%s AND b.status='running'
             AND c.lease_generation=%s AND c.lease_until > clock_timestamp()""",
        (*batch.ids, batch.fence),
    )
    current = await locked.fetchone()
    if not current:
        return False
    if current["resolved_at"]:
        await _finish(db, batch, "superseded")
        return False
    if current["owner"] != "otto" or current["control_version"] != batch.case.control_version:
        await _finish(db, batch, "stale")
        return False
    if not failed:
        try:
            validate(batch, plan)
        except InvalidPlan:
            failed = True
    if failed:
        terminal = current["failures"] >= 2
        if terminal:
            await record(
                db,
                batch.key,
                "Worker",
                "Otto couldn’t process this batch after three attempts. Review required.",
                "dispatch",
                batch_id=batch.batch_id,
            )
        await _finish(db, batch, "failed" if terminal else "retry")
        return False
    if batch.timer:
        if not await queue_sms(db, batch):
            await record(
                db,
                batch.key,
                "Scheduler",
                "Obsolete check suppressed.",
                "dispatch",
                batch_id=batch.batch_id,
            )
            await _finish(db, batch, "superseded")
            return False
    elif plan and plan.reply:
        await record(db, batch.key, "Otto", plan.reply, batch_id=batch.batch_id)
    await _finish(db, batch, "committed")
    return True

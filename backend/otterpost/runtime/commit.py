"""One fenced commit path for staged web replies and timer decisions."""

from datetime import timedelta
from random import uniform
from typing import Literal

from psycopg.types.json import Jsonb

from otterpost.adapters.postgres import Connection, load, record
from otterpost.domain.contracts import FollowUp, RunPlan
from otterpost.domain.followups import allowed_minutes
from otterpost.runtime.batches import Batch
from otterpost.runtime.reviews import review
from otterpost.runtime.timers import queue_sms
from otterpost.simulation.fixture import local_time


class InvalidPlan(ValueError):
    pass


def validate(batch: Batch, plan: RunPlan | None) -> None:
    if batch.timer is not None or batch.review_date is not None:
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
    if len(batch.messages) == 1 and batch.messages[0].event_type == "customer.followup_requested":
        if (
            plan.reply
            or len(plan.follow_ups) != 1
            or not batch.case.sms_consent
            or plan.follow_ups[0].evidence_ids != plan.event_ids
        ):
            raise InvalidPlan("Expected a proposal backed by explicit consent.")
        return
    if plan.follow_ups or not plan.reply or not plan.reply.strip():
        raise InvalidPlan("Expected a web acknowledgement only.")


async def _promise(db: Connection, batch: Batch, proposal: FollowUp) -> None:
    """Recheck the current shared clock, then render only the persisted deadline."""
    case = await load(db, batch.key)
    if not case.sms_consent or proposal.due_at not in {
        case.eta + timedelta(minutes=delay) for delay in allowed_minutes(case)
    }:
        raise InvalidPlan("Consent, deadline or delivery state changed.")
    cursor = await db.execute(
        """INSERT INTO otterpost.commitments
           (workspace_id,case_id,due_at,purpose,status,evidence_id,reason)
           VALUES (%s,%s,%s,'delay_sms','scheduled',%s,%s)
           ON CONFLICT (workspace_id,case_id,purpose) DO UPDATE SET
             generation=commitments.generation+1, status='scheduled',fired_at=NULL,
             due_at=EXCLUDED.due_at,evidence_id=EXCLUDED.evidence_id,reason=EXCLUDED.reason
           WHERE commitments.status='cancelled' RETURNING due_at""",
        (
            batch.key.workspace_id,
            batch.key.case_id,
            proposal.due_at,
            proposal.evidence_ids[0],
            proposal.reason,
        ),
    )
    stored = await cursor.fetchone()
    if not stored:
        raise InvalidPlan("A live check already exists.")
    await record(
        db,
        batch.key,
        "Otto",
        f"I’ll check again at {local_time(stored['due_at'])} and text you if it still "
        "hasn’t arrived. You can close this window.",
        batch_id=batch.batch_id,
    )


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
    db: Connection,
    batch: Batch,
    plan: RunPlan | None,
    *,
    failed: bool = False,
    exhausted: bool = False,
) -> bool:
    """A lost fence cannot write anything, including a failure or a lease release."""
    if batch.messages and batch.messages[0].event_type == "customer.followup_requested":
        # Use the same workspace -> case lock order as the simulator. A second
        # case can advance the shared clock while the provider is running.
        await db.execute(
            "SELECT id FROM otterpost.workspaces WHERE id=%s FOR UPDATE", (batch.key.workspace_id,)
        )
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
    if not failed and not exhausted:
        try:
            validate(batch, plan)
            if plan and plan.follow_ups:
                await _promise(db, batch, plan.follow_ups[0])
        except InvalidPlan:
            failed = True
    if failed or exhausted:
        terminal = exhausted or current["failures"] >= 2
        if terminal:
            if batch.messages and batch.messages[0].event_type == "customer.followup_requested":
                await db.execute(
                    """UPDATE otterpost.cases SET sms_consent=false,control_version=control_version+1
                       WHERE workspace_id=%s AND id=%s""",
                    (batch.key.workspace_id, batch.key.case_id),
                )
                await record(
                    db,
                    batch.key,
                    "Otto",
                    "I couldn’t schedule your check. No text is planned.",
                    batch_id=batch.batch_id,
                )
            elif batch.messages:
                # The private failure details stay in Dispatch. A shared entry
                # lets an open customer page retire its pending message indicator.
                await record(
                    db,
                    batch.key,
                    "Otto",
                    "I couldn’t process your message. Dispatch needs to review it.",
                    batch_id=batch.batch_id,
                )
            await record(
                db,
                batch.key,
                "Worker",
                "Daily inference limit reached. Review required."
                if exhausted
                else "Otto couldn’t process this batch after three attempts. Review required.",
                "dispatch",
                batch_id=batch.batch_id,
            )
        await _finish(db, batch, "failed" if terminal else "retry")
        return False
    if batch.review_date:
        if not await review(db, batch):
            await _finish(db, batch, "superseded")
            return False
    elif batch.timer:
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
    if plan and plan.execution:
        await db.execute(
            """UPDATE otterpost.runs SET execution=%s WHERE workspace_id=%s AND case_id=%s
               AND batch_id=%s AND lease_generation=%s""",
            (Jsonb(plan.execution.model_dump(mode="json")), *batch.ids, batch.fence),
        )
    await _finish(db, batch, "committed")
    return True

from datetime import timedelta

from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, cancel, record
from otterpost.agent.scripted import check_time
from otterpost.domain.contracts import CaseKey
from otterpost.domain.promise import DemoCommand, Investigation, Status
from otterpost.runtime.batches import retire
from otterpost.simulation.fixture import local_time


async def apply(db: Connection, key: CaseKey, case: Investigation, command: DemoCommand) -> None:
    action = command.action
    if command.expected_version != case.control_version:
        raise Conflict("This case has changed. Refresh and try again.")
    await db.execute(
        """UPDATE otterpost.cases SET control_version = control_version + 1
           WHERE workspace_id = %s AND id = %s""",
        (key.workspace_id, key.case_id),
    )
    if action == "subscribe":
        due = check_time(case.eta)
        if case.delivered_at or case.status not in (None, Status.CANCELLED) or case.clock_at >= due:
            raise Conflict("This parcel is no longer eligible for a delay text.")
        await db.execute(
            "UPDATE otterpost.cases SET sms_consent = true WHERE workspace_id = %s AND id = %s",
            (key.workspace_id, key.case_id),
        )
        await db.execute(
            """
            INSERT INTO otterpost.commitments (workspace_id, case_id, due_at, purpose, status)
            VALUES (%s, %s, %s, 'delay_sms', 'scheduled')
            ON CONFLICT (workspace_id, case_id, purpose) DO UPDATE SET
                generation = commitments.generation + 1, status = 'scheduled',
                fired_at = NULL, due_at = EXCLUDED.due_at
            WHERE commitments.status = 'cancelled'
            """,
            (key.workspace_id, key.case_id, due),
        )
        await record(db, key, case.customer_name, "Text me only if my parcel is still late.")
        await record(
            db,
            key,
            "Otto",
            f"I’ll check again at {local_time(due)} and text you if it still "
            "hasn’t arrived. You can close this window.",
        )
        return

    if action == "cancel":
        if case.status not in (Status.SCHEDULED, Status.QUEUED):
            raise Conflict("There is no pending text to cancel.")
        await db.execute(
            "UPDATE otterpost.cases SET sms_consent = false WHERE workspace_id = %s AND id = %s",
            (key.workspace_id, key.case_id),
        )
        await cancel(db, key, "You cancelled the check. I won’t send a delay text.")
        return

    if case.due_at is None:
        raise Conflict("Set up the delay check first.")
    minutes = {"before_restart": 10, "deliver": 1, "advance": 0}[action]
    target = case.due_at - timedelta(minutes=minutes)
    if target <= case.clock_at:
        raise Conflict("The demo has already reached that time.")
    await db.execute(
        "UPDATE otterpost.workspaces SET clock_at = %s WHERE id = %s", (target, key.workspace_id)
    )
    await record(db, key, "Simulator", f"Clock advanced to {local_time(target)}.", "dispatch")
    if action == "deliver":
        await db.execute(
            """
            UPDATE otterpost.shipments SET delivered_at = %s
            WHERE workspace_id = %s AND reference = %s
            """,
            (target, key.workspace_id, case.reference),
        )
        await db.execute(
            """
            UPDATE otterpost.cases SET resolved_at = %s WHERE workspace_id = %s AND id = %s
            """,
            (target, key.workspace_id, key.case_id),
        )
        await record(db, key, "Courier", "Delivery confirmed by the driver.")
        await cancel(db, key, "Your parcel arrived. I’ve cancelled the delay text.")
        await retire(db, key)

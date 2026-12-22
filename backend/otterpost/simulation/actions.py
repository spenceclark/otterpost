from datetime import timedelta

from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, cancel, record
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
    if action == "cancel":
        if not case.sms_consent or case.status == Status.SENT:
            raise Conflict("There is no pending text to cancel.")
        await db.execute(
            "UPDATE otterpost.cases SET sms_consent = false WHERE workspace_id = %s AND id = %s",
            (key.workspace_id, key.case_id),
        )
        if case.status in (None, Status.CANCELLED):
            # Revoke the request itself, even if the planner is already running.
            await retire(db, key, requests_only=True)
            await record(db, key, "Otto", "You cancelled the request. I won’t send a delay text.")
        else:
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

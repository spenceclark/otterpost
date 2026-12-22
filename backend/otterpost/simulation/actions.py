from datetime import timedelta

from otterpost.adapters.postgres import Connection, cancel, load, record
from otterpost.agent.scripted import check_time
from otterpost.domain.promise import DemoCommand, Status
from otterpost.simulation.fixture import CASE, WORKSPACE, local_time


class Conflict(Exception):
    pass


async def apply(db: Connection, command: DemoCommand) -> None:
    case = await load(db, lock=True)
    action = command.action
    prior = await (
        await db.execute(
            "SELECT action FROM otterpost.demo_commands WHERE workspace_id = %s AND request_id = %s",
            (WORKSPACE, command.request_id),
        )
    ).fetchone()
    if prior:
        if prior["action"] != action:
            raise Conflict("That request ID was used for a different action.")
        return
    await db.execute(
        """
        INSERT INTO otterpost.demo_commands (workspace_id, case_id, request_id, action)
        VALUES (%s, %s, %s, %s)
        """,
        (WORKSPACE, CASE, command.request_id, action),
    )
    if action == "subscribe":
        due = check_time(case.eta)
        if case.delivered_at or case.status or case.clock_at >= due:
            raise Conflict("This parcel is no longer eligible for a delay text.")
        await db.execute(
            "UPDATE otterpost.cases SET sms_consent = true WHERE workspace_id = %s AND id = %s",
            (WORKSPACE, CASE),
        )
        await db.execute(
            """
            INSERT INTO otterpost.commitments (workspace_id, case_id, due_at, purpose, status)
            VALUES (%s, %s, %s, 'delay_sms', 'scheduled')
            """,
            (WORKSPACE, CASE, due),
        )
        await record(db, "Alex", "Text me only if my parcel is still late.")
        await record(
            db,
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
            (WORKSPACE, CASE),
        )
        await cancel(db, "You cancelled the check. I won’t send a delay text.")
        return

    if case.due_at is None:
        raise Conflict("Set up the delay check first.")
    minutes = {"before_restart": 10, "deliver": 1, "advance": 0}[action]
    target = case.due_at - timedelta(minutes=minutes)
    if target <= case.clock_at:
        raise Conflict("The demo has already reached that time.")
    await db.execute(
        "UPDATE otterpost.workspaces SET clock_at = %s WHERE id = %s", (target, WORKSPACE)
    )
    await record(db, "Simulator", f"Clock advanced to {local_time(target)}.", "dispatch")
    if action == "deliver":
        await db.execute(
            """
            UPDATE otterpost.shipments SET delivered_at = %s
            WHERE workspace_id = %s AND reference = %s
            """,
            (target, WORKSPACE, case.reference),
        )
        await db.execute(
            """
            UPDATE otterpost.cases SET resolved_at = %s WHERE workspace_id = %s AND id = %s
            """,
            (target, WORKSPACE, CASE),
        )
        await record(db, "Courier", "Delivery confirmed by the driver.")
        await cancel(db, "Your parcel arrived. I’ve cancelled the delay text.")

from datetime import timedelta

from otterpost.adapters.courier import Scan, ingest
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
    if action in ("depot_failed", "depot_delivered"):
        if case.delivered_at:
            raise Conflict("This parcel is already delivered.")
        # Two consecutive demo clicks represent successive observations.
        # Keep genuine equal-time disagreements on the webhook review path.
        observed = case.clock_at
        if case.scan_at == observed:
            observed += timedelta(seconds=1)
            await db.execute(
                "UPDATE otterpost.workspaces SET clock_at=%s WHERE id=%s",
                (observed, key.workspace_id),
            )
        await ingest(
            db,
            key.workspace_id,
            Scan(
                event_id=command.request_id,
                reference=case.reference,
                occurred_at=observed,
                status="attempt_failed" if action == "depot_failed" else "delivered",
            ),
        )
        return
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
        await ingest(
            db,
            key.workspace_id,
            Scan(
                event_id=command.request_id,
                reference=case.reference,
                occurred_at=target,
                status="delivered",
            ),
        )

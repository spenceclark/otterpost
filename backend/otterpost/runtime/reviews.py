"""Agent-owned inbox, private review schedule and deliberate silence."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from otterpost.adapters.platform import Eligible, Event, Projection
from otterpost.adapters.postgres import Connection

LONDON = ZoneInfo("Europe/London")


async def accept(db: Connection, event: Event) -> bool:
    # Feedback is a processed marker, never model work. Its stable receipt key
    # lives in a separate source namespace so it cannot shadow a platform event.
    feedback = event.event_type == "operator.feedback"
    await db.execute(
        """INSERT INTO otto.lanes(workspace_id,id,reference) VALUES(%s,%s,%s)
        ON CONFLICT DO NOTHING""",
        (event.workspace_id, event.case_id, event.reference),
    )
    pending = event.event_type in (
        "customer.message",
        "customer.followup_requested",
        "followup.due",
        "operator.completed",
        "ownership.returned",
        "courier.scan",
        "tracking.changed",
        "approval.decided",
    )
    due = event.event_type == "followup.due"
    saved = await db.execute(
        """INSERT INTO otto.inbox(workspace_id,id,case_id,source,external_id,actor_id,
        event_type,sequence,occurred_at,payload_version,payload,assignment,case_version,status,commitment_id,generation)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (
            event.workspace_id,
            event.event_id,
            event.case_id,
            "platform.feedback" if feedback else event.source,
            event.causation_id if feedback else event.event_id,
            None if feedback else event.actor_id,
            event.event_type,
            event.sequence,
            event.occurred_at,
            Jsonb({} if feedback else event.payload),
            event.assignment,
            event.case_version,
            "pending" if pending else "processed",
            event.payload.get("commitment_id") if due else None,
            event.payload.get("generation") if due else None,
        ),
    )
    return bool(saved.rowcount)


def latest(clock: datetime) -> date:
    return (clock.astimezone(LONDON) - timedelta(hours=8)).date()


async def schedule_review(db: Connection, item: Eligible) -> None:
    day = latest(item.clock_at)
    due = datetime.combine(day, time(8), LONDON).astimezone(UTC)
    if due < item.opened_at:
        return
    await db.execute(
        """INSERT INTO otto.lanes(workspace_id,id,reference) VALUES(%s,%s,%s)
        ON CONFLICT DO NOTHING""",
        (item.workspace_id, item.case_id, item.reference),
    )
    await db.execute(
        """INSERT INTO otto.inbox(workspace_id,id,case_id,source,external_id,event_type,sequence,
        occurred_at,payload_version,payload,review_date,assignment,case_version)
        VALUES(%s,%s,%s,'scheduler',gen_random_uuid(),'review.due',0,%s,1,'{}',%s,%s,%s)
        ON CONFLICT DO NOTHING""",
        (item.workspace_id, uuid4(), item.case_id, due, day, item.assignment, item.case_version),
    )


def decision(p: Projection) -> str:
    if p.review_reason == "access":
        return "Dispatch needs to check access with the depot."
    if p.tracking_uncertain:
        return "Dispatch needs to check conflicting scans."
    if not p.fresh:
        return "Awaiting fresh partner tracking."
    if p.eta <= p.clock_at:
        return "Delivery overdue. Check with the depot."
    return "No update needed."

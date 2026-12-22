"""The Dispatch queue reads committed case state without loading conversations."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from otterpost.adapters.postgres import Connection
from otterpost.domain.contracts import Contract


class QueueItem(Contract):
    reference: str
    customer_name: str
    owner: Literal["otto", "operator"]
    state: Literal["open", "due_soon", "overdue", "review", "paused", "failed", "resolved"]
    next_action: str
    deadline: datetime | None


async def queue(db: Connection, workspace: UUID) -> list[QueueItem]:
    rows = await db.execute(
        """SELECT s.reference,a.display_name,c.owner,c.resolved_at,c.review_reason,c.sms_consent,
                  w.clock_at,s.eta,f.due_at,f.status,t.failures,
                  EXISTS(SELECT 1 FROM otterpost.batches b WHERE
                     (b.workspace_id,b.case_id)=(c.workspace_id,c.id) AND b.status='failed') AS failed,
                  EXISTS(SELECT 1 FROM otterpost.inbox i WHERE
                     (i.workspace_id,i.case_id)=(c.workspace_id,c.id)
                     AND i.status IN ('pending','claimed') AND i.event_type='customer.message') AS pending
           FROM otterpost.cases c
           JOIN otterpost.workspaces w ON w.id=c.workspace_id
           JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
           JOIN otterpost.tracking t ON (t.workspace_id,t.shipment_id)=(s.workspace_id,s.id)
           JOIN otterpost.accounts a ON (a.workspace_id,a.id)=(s.workspace_id,s.customer_id)
           LEFT JOIN otterpost.commitments f ON (f.workspace_id,f.case_id)=(c.workspace_id,c.id)
                AND f.purpose='delay_sms'
           WHERE c.workspace_id=%s AND c.issue='missed_delivery'
             AND (c.resolved_at IS NULL OR NOT EXISTS (
                SELECT 1 FROM otterpost.cases other WHERE other.workspace_id=c.workspace_id
                 AND other.shipment_id=c.shipment_id AND other.issue=c.issue
                 AND (coalesce(other.resolved_at,'infinity'),other.id)>(c.resolved_at,c.id)))""",
        (workspace,),
    )
    items: list[QueueItem] = []
    async for row in rows:
        deadline = None
        if row["review_reason"]:
            state = "review"
            action = (
                "Check conflicting scans"
                if row["review_reason"] == "conflict"
                else "Check entrance with depot"
            )
        elif row["resolved_at"]:
            state, action = "resolved", "Delivered"
        elif row["failures"] >= 3:
            state, action = "failed", "Check partner tracking"
        elif row["failed"]:
            state, action = "failed", "Review failed work"
        elif row["owner"] == "operator":
            state, action = "paused", "Dispatch owns this case"
        else:
            scheduled = row["status"] in ("scheduled", "queued")
            deadline = row["due_at"] if scheduled else row["eta"]
            action = "Check for delivery" if scheduled else "Expected delivery"
            if row["pending"] and not scheduled:
                action, deadline = "Reply queued", None
            elif row["sms_consent"] and not scheduled and row["status"] != "sent":
                action, deadline = "Choosing check time", None
            elif row["status"] == "sent":
                action, deadline = "Awaiting delivery", None
            state = "open"
            if deadline and deadline <= row["clock_at"]:
                state = "overdue"
            elif deadline and deadline <= row["clock_at"] + timedelta(minutes=30):
                state = "due_soon"
        items.append(
            QueueItem(
                reference=row["reference"],
                customer_name=row["display_name"],
                owner=row["owner"],
                state=state,
                next_action=action,
                deadline=deadline,
            )
        )
    order = ["review", "failed", "overdue", "due_soon", "paused", "open", "resolved"]
    return sorted(
        items,
        key=lambda r: (
            order.index(r.state),
            r.deadline.timestamp() if r.deadline else 0,
            r.reference,
        ),
    )

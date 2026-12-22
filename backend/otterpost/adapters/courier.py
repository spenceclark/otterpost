"""Process depot and partner evidence under the same case lock as workers and SMS dispatch."""

import hashlib
import hmac
import re
import time
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, MissingCase, cancel, load, record
from otterpost.domain.contracts import CaseKey, Contract
from otterpost.runtime.batches import retire


class Scan(Contract):
    event_id: UUID
    reference: str = Field(pattern=r"^OP-[0-9]{4,12}$")
    occurred_at: AwareDatetime
    status: Literal["out_for_delivery", "attempt_failed", "delivered"]


def signature(key: bytes, timestamp: str, body: bytes) -> str:
    return hmac.new(key, timestamp.encode("ascii") + b"." + body, hashlib.sha256).hexdigest()


def authenticated(key: bytes, timestamp: str, supplied: str, body: bytes) -> bool:
    # Transport freshness uses real time. The scan itself may have been delayed.
    if not re.fullmatch(r"[0-9]{10}", timestamp) or not re.fullmatch(r"[0-9a-f]{64}", supplied):
        return False
    return abs(int(time.time()) - int(timestamp)) <= 300 and hmac.compare_digest(
        signature(key, timestamp, body), supplied
    )


async def ingest(
    db: Connection, workspace: UUID, scan: Scan, *, source: Literal["depot", "partner"] = "depot"
) -> str:
    label = "Depot" if source == "depot" else "Last-mile partner"
    # A trusted integration chooses the workspace. No account/case ID from the
    # payload can redirect the event to a different customer.
    key_row = await (
        await db.execute(
            """SELECT c.id,t.occurred_at AS opened_at FROM otterpost.cases c
           JOIN otterpost.shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
           LEFT JOIN otterpost.timeline t ON (t.workspace_id,t.case_id,t.sequence)=(c.workspace_id,c.id,1)
           WHERE c.workspace_id=%s AND s.reference=%s AND c.issue='missed_delivery'
           ORDER BY c.resolved_at DESC NULLS FIRST,c.id DESC LIMIT 1 FOR UPDATE OF c""",
            (workspace, scan.reference),
        )
    ).fetchone()
    if not key_row:
        raise MissingCase
    key = CaseKey(workspace_id=workspace, case_id=key_row["id"])
    case = await load(db, key)
    if scan.occurred_at > case.clock_at:
        raise Conflict("Scan time is ahead of the demo clock.")

    # An older failure cannot undo fresh proof. Equal-time disagreement and
    # attempts to reverse delivery need review without reopening the parcel.
    latest = case.scan_at or key_row["opened_at"]
    if latest and scan.occurred_at < latest:
        outcome = "stale"
    elif scan.status == case.scan_status:
        outcome = "unchanged"
    elif case.delivered_at or case.scan_at == scan.occurred_at:
        outcome = "conflict"
    else:
        outcome = "applied"
    result = await db.execute(
        """INSERT INTO otterpost.courier_scans AS prior
           (workspace_id,source,event_id,case_id,status,occurred_at,outcome)
           VALUES (%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (workspace_id,source,event_id) DO UPDATE
           SET duplicates=prior.duplicates+1
           WHERE (prior.case_id,prior.status,prior.occurred_at)=
                 (excluded.case_id,excluded.status,excluded.occurred_at)
           RETURNING duplicates""",
        (workspace, source, scan.event_id, key.case_id, scan.status, scan.occurred_at, outcome),
    )
    saved = await result.fetchone()
    if not saved:
        raise Conflict("Courier event ID reused for a different scan.")
    if saved["duplicates"]:
        return "duplicate"
    ids = (workspace, key.case_id)
    if outcome == "stale":
        await record(
            db,
            key,
            label,
            "Older scan ignored. Newer tracking evidence is available.",
            "dispatch",
        )
        return outcome
    if outcome == "conflict":
        await db.execute(
            """UPDATE otterpost.cases SET review_reason='conflict',
                      sms_consent=false,control_version=control_version+1
               WHERE workspace_id=%s AND id=%s""",
            ids,
        )
        if not case.delivered_at:
            await cancel(db, key, "We’re checking the latest scans. I’ve cancelled the delay text.")
            await retire(db, key, requests_only=True)
            await record(db, key, "Courier", "Dispatch needs to confirm the delivery status.")
        await record(
            db, key, label, "Conflicting delivery evidence. Dispatch review required.", "dispatch"
        )
        return outcome

    # An unchanged partner snapshot is a heartbeat, not fresh proof. Keep its
    # disposition in courier_scans without moving the evidence timestamp.
    if outcome == "unchanged" and source == "partner":
        return outcome
    delivered = scan.status == "delivered"
    await db.execute(
        """UPDATE otterpost.shipments SET scan_at=%s,scan_status=%s,
           delivered_at=CASE WHEN %s THEN coalesce(delivered_at,%s) ELSE delivered_at END
           WHERE workspace_id=%s AND reference=%s""",
        (scan.occurred_at, scan.status, delivered, scan.occurred_at, workspace, scan.reference),
    )
    if outcome == "unchanged":
        await record(db, key, label, "Tracking status unchanged. No action needed.", "dispatch")
        return outcome

    failed = scan.status == "attempt_failed"
    await db.execute(
        """UPDATE otterpost.cases SET control_version=control_version+1,
           resolved_at=CASE WHEN %s THEN %s ELSE resolved_at END,
           review_reason=CASE WHEN %s THEN 'access' ELSE NULL END,
           sms_consent=false WHERE workspace_id=%s AND id=%s""",
        (delivered, scan.occurred_at, failed, *ids),
    )
    if delivered:
        if source == "partner":
            await record(db, key, label, "Delivery confirmed by the last-mile partner.")
        else:
            await record(db, key, "Courier", "Delivery confirmed by the driver.")
        await cancel(db, key, "Your parcel arrived. I’ve cancelled the delay text.")
        await retire(db, key)
    elif failed:
        await record(
            db,
            key,
            label,
            "The driver couldn’t complete delivery. Dispatch needs to check access.",
        )
        await cancel(db, key, "The delivery attempt has ended. I’ve cancelled the delay text.")
        await retire(db, key, requests_only=True)
    else:
        await record(db, key, label, "Your parcel is back out for delivery.")
    return outcome

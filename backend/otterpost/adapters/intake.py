from hashlib import sha256
from uuid import UUID

from psycopg.types.json import Jsonb

from otterpost.adapters.postgres import Connection, record
from otterpost.domain.contracts import Accepted, CaseKey, CustomerMessage, Principal, TextInput
from otterpost.domain.followups import allowed_minutes
from otterpost.domain.promise import Investigation


class Conflict(Exception):
    pass


async def register(
    db: Connection, key: CaseKey, actor: Principal, request_id: UUID, action: str, body: str = ""
) -> tuple[Accepted, bool]:
    """Return the original receipt on replay, before applying any version checks."""
    digest = sha256(body.encode()).digest()
    params = (key.workspace_id, key.case_id, actor.account_id, request_id, action, digest)
    result = await db.execute(
        """INSERT INTO otterpost.web_requests
            (workspace_id, case_id, actor_id, request_id, action, content_hash)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING RETURNING receipt_id""",
        params,
    )
    row = await result.fetchone()
    fresh = row is not None
    if not row:
        prior = await db.execute(
            """SELECT receipt_id FROM otterpost.web_requests
               WHERE workspace_id = %s AND case_id = %s AND actor_id = %s
               AND request_id = %s AND action = %s AND content_hash = %s""",
            params,
        )
        row = await prior.fetchone()
        if not row:
            raise Conflict("Request ID already used for different input.")
    return Accepted(request_id=request_id, receipt_id=row["receipt_id"]), fresh


async def add_text(
    db: Connection, key: CaseKey, case: Investigation, actor: Principal, text: TextInput
) -> Accepted:
    private = actor.role == "operator"
    receipt, fresh = await register(
        db,
        key,
        actor,
        text.request_id,
        "operator.note" if private else "customer.message",
        text.body,
    )
    if not fresh:
        return receipt
    if private:
        await record(
            db,
            key,
            f"Private note · {actor.display_name}",
            text.body,
            "dispatch",
            receipt.receipt_id,
        )
        return receipt

    if case.delivered_at:
        raise Conflict("The parcel has been delivered and this investigation is closed.")
    event = CustomerMessage(
        scope=key,
        event_id=receipt.receipt_id,
        external_id=text.request_id,
        actor_id=actor.account_id,
        occurred_at=case.clock_at,
        body=text.body,
    )
    await enqueue(db, actor, event)
    return receipt


async def request_delay(
    db: Connection,
    key: CaseKey,
    case: Investigation,
    actor: Principal,
    receipt: Accepted,
    expected_version: int,
) -> None:
    """Only the authenticated consent endpoint can create this event type."""
    if (
        case.control_version != expected_version
        or case.sms_consent
        or case.owner != "otto"
        or not allowed_minutes(case)
    ):
        raise Conflict("This parcel is no longer eligible for a delay text.")
    await db.execute(
        """UPDATE otterpost.cases SET sms_consent=true,control_version=control_version+1
           WHERE workspace_id=%s AND id=%s""",
        (key.workspace_id, key.case_id),
    )
    await enqueue(
        db,
        actor,
        CustomerMessage(
            scope=key,
            event_id=receipt.receipt_id,
            external_id=receipt.request_id,
            actor_id=actor.account_id,
            occurred_at=case.clock_at,
            event_type="customer.followup_requested",
            body="Text me only if my parcel is still late.",
        ),
    )


async def enqueue(db: Connection, actor: Principal, event: CustomerMessage) -> None:
    key = event.scope
    sequence = await record(db, key, actor.display_name, event.body, receipt_id=event.event_id)
    await db.execute(
        """INSERT INTO otterpost.inbox
           (workspace_id, id, case_id, source, external_id, event_type, actor_id,
            sequence, occurred_at, payload_version, payload)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            key.workspace_id,
            event.event_id,
            key.case_id,
            event.source,
            event.external_id,
            event.event_type,
            event.actor_id,
            sequence,
            event.occurred_at,
            event.payload_version,
            Jsonb({"body": event.body}),
        ),
    )

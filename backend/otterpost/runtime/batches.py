"""Short transactions for case-scoped work. The caller owns each transaction."""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID, uuid4

from otterpost.adapters.postgres import Connection, load
from otterpost.domain.contracts import CaseKey, CustomerMessage
from otterpost.domain.promise import Investigation

LEASE = timedelta(seconds=15)
BURST = timedelta(seconds=2)
MAX_MESSAGES = 16


@dataclass(frozen=True)
class Timer:
    event_id: UUID
    commitment_id: UUID
    generation: int


@dataclass(frozen=True)
class Batch:
    key: CaseKey
    batch_id: UUID
    thread_id: UUID
    fence: int
    case: Investigation
    messages: tuple[CustomerMessage, ...]
    timer: Timer | None
    previous_thread: UUID | None = None
    review_date: date | None = None

    @property
    def ids(self) -> tuple[UUID, UUID, UUID]:
        return self.key.workspace_id, self.key.case_id, self.batch_id


async def _session(db: Connection, key: CaseKey, *, rollover: bool) -> UUID:
    ids = key.workspace_id, key.case_id
    cursor = await db.execute(
        """SELECT thread_id, generation, retired_at FROM otterpost.case_sessions
           WHERE workspace_id=%s AND case_id=%s ORDER BY generation DESC LIMIT 1""",
        ids,
    )
    # A withdrawal may retire the thread before the next claim. Still allocate
    # the next generation from that row while holding the case lock.
    latest = await cursor.fetchone()
    if latest and latest["retired_at"] is None:
        if not rollover:
            return latest["thread_id"]
        await db.execute(
            """UPDATE otterpost.case_sessions SET retired_at=clock_timestamp()
               WHERE workspace_id=%s AND case_id=%s AND retired_at IS NULL""",
            ids,
        )
    thread = uuid4()
    await db.execute(
        """INSERT INTO otterpost.case_sessions (workspace_id,case_id,thread_id,generation)
           VALUES (%s,%s,%s,%s)""",
        (*ids, thread, latest["generation"] + 1 if latest else 1),
    )
    return thread


async def claim(db: Connection) -> Batch | None:
    # Only the head may wake a case. Never overtake a retry or extend a recovered batch.
    ready = await db.execute(
        """SELECT c.workspace_id, c.id AS case_id, c.lease_generation, i.batch_id, i.id AS head
           FROM otterpost.cases c
           CROSS JOIN LATERAL (
               SELECT id,batch_id,received_at,event_type FROM otterpost.inbox
               WHERE workspace_id=c.workspace_id AND case_id=c.id
                 AND status IN ('pending','claimed') ORDER BY sequence LIMIT 1
           ) i
           LEFT JOIN otterpost.batches b
             ON (b.workspace_id,b.case_id,b.id)=(c.workspace_id,c.id,i.batch_id)
           WHERE c.owner='otto' AND c.resolved_at IS NULL
             AND (c.lease_until IS NULL OR c.lease_until <= clock_timestamp())
             AND (b.retry_at IS NULL OR b.retry_at <= clock_timestamp())
             AND (i.batch_id IS NOT NULL OR i.event_type <> 'customer.message'
                  OR i.received_at + %s <= clock_timestamp())
           ORDER BY i.received_at, c.id LIMIT 1 FOR UPDATE OF c SKIP LOCKED""",
        (BURST,),
    )
    row = await ready.fetchone()
    if not row:
        return None
    key = CaseKey(workspace_id=row["workspace_id"], case_id=row["case_id"])
    ids = key.workspace_id, key.case_id
    previous = row["batch_id"]
    # A competing commit can finish between the lateral read and locking the case.
    # Check the head again in a fresh READ COMMITTED statement under the lock.
    confirmed = await db.execute(
        """SELECT 1 FROM otterpost.inbox WHERE workspace_id=%s AND case_id=%s
           AND id=%s AND status IN ('pending','claimed')
           AND batch_id IS NOT DISTINCT FROM %s::uuid""",
        (*ids, row["head"], previous),
    )
    if not await confirmed.fetchone():
        return None
    batch_id = previous or uuid4()
    fence = row["lease_generation"] + 1
    previous_thread = None
    if previous:
        expired = await db.execute(
            """UPDATE otterpost.runs SET outcome='expired',finished_at=clock_timestamp()
               WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND outcome='running'
               RETURNING thread_id""",
            (*ids, batch_id),
        )
        if abandoned := await expired.fetchone():
            previous_thread = abandoned["thread_id"]
        await db.execute(
            """UPDATE otterpost.batches SET status='running',retry_at=NULL
               WHERE workspace_id=%s AND case_id=%s AND id=%s""",
            (*ids, batch_id),
        )
    else:
        await db.execute(
            "INSERT INTO otterpost.batches (workspace_id,case_id,id,status) VALUES (%s,%s,%s,'running')",
            (*ids, batch_id),
        )
        cursor = await db.execute(
            """SELECT id,actor_id,event_type,received_at FROM otterpost.inbox
               WHERE workspace_id=%s AND case_id=%s AND status='pending'
               ORDER BY sequence LIMIT %s""",
            (*ids, MAX_MESSAGES),
        )
        candidates = await cursor.fetchall()
        head = candidates[0]
        selected = [head["id"]]
        for event in candidates[1:]:
            if (
                head["event_type"] != "customer.message"
                or event["event_type"] != head["event_type"]
                or event["actor_id"] != head["actor_id"]
                or event["received_at"] > head["received_at"] + BURST
            ):
                break
            selected.append(event["id"])
        await db.execute(
            """UPDATE otterpost.inbox SET batch_id=%s,status='claimed'
               WHERE workspace_id=%s AND case_id=%s AND id=ANY(%s)""",
            (batch_id, *ids, selected),
        )

    case = await load(db, key)
    thread = await _session(db, key, rollover=previous is not None)
    await db.execute(
        """UPDATE otterpost.cases SET lease_generation=%s,lease_until=clock_timestamp()+%s
           WHERE workspace_id=%s AND id=%s""",
        (fence, LEASE, *ids),
    )
    await db.execute(
        """INSERT INTO otterpost.runs
           (workspace_id,case_id,batch_id,lease_generation,thread_id,input_version,outcome)
           VALUES (%s,%s,%s,%s,%s,%s,'running')""",
        (*ids, batch_id, fence, thread, case.control_version),
    )
    events = await db.execute(
        """SELECT * FROM otterpost.inbox WHERE workspace_id=%s AND case_id=%s AND batch_id=%s
           ORDER BY sequence""",
        (*ids, batch_id),
    )
    messages: list[CustomerMessage] = []
    timer = None
    review_date = None
    async for event in events:
        if event["event_type"] == "review.due":
            review_date = event["review_date"]
        elif event["event_type"] == "followup.due":
            timer = Timer(event["id"], event["commitment_id"], event["generation"])
        else:
            messages.append(
                CustomerMessage(
                    scope=key,
                    event_id=event["id"],
                    external_id=event["external_id"],
                    actor_id=event["actor_id"],
                    event_type=event["event_type"],
                    occurred_at=event["occurred_at"],
                    source=event["source"],
                    payload_version=event["payload_version"],
                    body=event["payload"]["body"],
                )
            )
    return Batch(
        key, batch_id, thread, fence, case, tuple(messages), timer, previous_thread, review_date
    )


async def renew(db: Connection, batch: Batch) -> bool:
    result = await db.execute(
        """UPDATE otterpost.cases SET lease_until=clock_timestamp()+%s
           WHERE workspace_id=%s AND id=%s AND lease_generation=%s
             AND lease_until > clock_timestamp() AND owner='otto' AND resolved_at IS NULL
             AND control_version=%s""",
        (LEASE, batch.key.workspace_id, batch.key.case_id, batch.fence, batch.case.control_version),
    )
    return result.rowcount == 1


async def retire(db: Connection, key: CaseKey, *, requests_only: bool = False) -> None:
    """Retire the matching inbox entries while holding the case lock.

    Cancelling an opt-in must not invalidate an unrelated pending chat batch.
    Delivery retires all outstanding events for the closed investigation.
    """
    ids = key.workspace_id, key.case_id
    retired = await db.execute(
        """UPDATE otterpost.inbox SET status='superseded'
           WHERE workspace_id=%s AND case_id=%s AND status IN ('pending','claimed')
             AND (NOT %s OR event_type='customer.followup_requested') RETURNING batch_id""",
        (*ids, requests_only),
    )
    active = [row["batch_id"] async for row in retired if row["batch_id"]]
    if not active:
        return
    # A cancelled worker can finish a checkpoint after losing its lease.
    # Retire that writer's thread before another batch can claim this case.
    await db.execute(
        """UPDATE otterpost.case_sessions SET retired_at=clock_timestamp()
           WHERE workspace_id=%s AND case_id=%s AND retired_at IS NULL""",
        ids,
    )
    await db.execute(
        """UPDATE otterpost.cases SET lease_until=NULL
           WHERE workspace_id=%s AND id=%s""",
        ids,
    )
    await db.execute(
        """UPDATE otterpost.runs SET outcome='superseded',finished_at=clock_timestamp()
           WHERE workspace_id=%s AND case_id=%s AND outcome='running' AND batch_id=ANY(%s)""",
        (*ids, active),
    )
    await db.execute(
        """UPDATE otterpost.batches SET status='superseded'
           WHERE workspace_id=%s AND case_id=%s AND status IN ('running','retry') AND id=ANY(%s)""",
        (*ids, active),
    )

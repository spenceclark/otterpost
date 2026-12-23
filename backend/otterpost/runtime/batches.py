"""Short transactions for case-scoped work. The caller owns each transaction."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

from otterpost.adapters.postgres import Connection
from otterpost.domain.contracts import CaseKey, CustomerMessage, OperationalEvent
from otterpost.domain.operations import Options
from otterpost.domain.promise import Investigation

LEASE = timedelta(seconds=15)
BURST = timedelta(seconds=2)
MAX_MESSAGES = 16
THREAD_TURNS = 12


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
    messages: tuple[CustomerMessage | OperationalEvent, ...]
    timer: Timer | None
    previous_thread: UUID | None = None
    review_date: date | None = None
    options: Options | None = None
    assignment: int = 1

    @property
    def ids(self) -> tuple[UUID, UUID, UUID]:
        return self.key.workspace_id, self.key.case_id, self.batch_id


async def _session(db: Connection, key: CaseKey, *, rollover: bool) -> UUID:
    ids = key.workspace_id, key.case_id
    cursor = await db.execute(
        """SELECT thread_id, generation, retired_at FROM otto.case_sessions
           WHERE workspace_id=%s AND case_id=%s ORDER BY generation DESC LIMIT 1""",
        ids,
    )
    # A withdrawal may retire the thread before the next claim. Still allocate
    # the next generation from that row while holding the case lock.
    latest = await cursor.fetchone()
    if latest and latest["retired_at"] is None:
        if not rollover:
            # Count only journalled graph decisions for this generation. A
            # parked approval has a separate thread, unaffected by rotation.
            row = await (
                await db.execute(
                    """SELECT 1 FROM otto.runs WHERE workspace_id=%s AND case_id=%s
                   AND thread_id=%s AND outcome='committed' AND execution IS NOT NULL
                   OFFSET %s LIMIT 1""",
                    (*ids, latest["thread_id"], THREAD_TURNS - 1),
                )
            ).fetchone()
            if not row:
                return latest["thread_id"]
        await db.execute(
            """UPDATE otto.case_sessions SET retired_at=clock_timestamp()
               WHERE workspace_id=%s AND case_id=%s AND retired_at IS NULL""",
            ids,
        )
    thread = uuid4()
    await db.execute(
        """INSERT INTO otto.case_sessions (workspace_id,case_id,thread_id,generation)
           VALUES (%s,%s,%s,%s)""",
        (*ids, thread, latest["generation"] + 1 if latest else 1),
    )
    return thread


@dataclass(frozen=True)
class Work:
    key: CaseKey
    batch_id: UUID
    thread_id: UUID
    fence: int
    reference: str
    previous_thread: UUID | None
    events: list[dict[str, Any]]
    command: dict[str, Any] | None
    failures: int

    @property
    def ids(self) -> tuple[UUID, UUID, UUID]:
        return self.key.workspace_id, self.key.case_id, self.batch_id

    def batch(self, case: Investigation, options: Options | None = None) -> Batch:
        messages: list[CustomerMessage | OperationalEvent] = []
        for e in self.events:
            identity = {
                "scope": self.key,
                "event_id": e["id"],
                "external_id": e["external_id"],
                "actor_id": e["actor_id"],
                "event_type": e["event_type"],
                "occurred_at": e["occurred_at"],
            }
            messages.append(
                OperationalEvent.model_validate(identity)
                if options
                else CustomerMessage.model_validate(
                    {
                        **identity,
                        "body": e["payload"]["body"],
                        "source": e["payload"].get("channel", "web"),
                    }
                )
            )
        return Batch(
            self.key,
            self.batch_id,
            self.thread_id,
            self.fence,
            case,
            tuple(messages),
            None,
            self.previous_thread,
            options=options,
            assignment=self.events[0]["assignment"],
        )


async def claim(db: Connection) -> Work | None:
    # Recover a started batch first. Otherwise an approval resume or assignment
    # change must not wait behind a burst of chat on the ordinary thread.
    ready = await db.execute(
        """SELECT c.workspace_id, c.id AS case_id, c.lease_generation,c.reference,i.case_version,b.command,b.failures,i.batch_id, i.id AS head
           FROM otto.lanes c
           CROSS JOIN LATERAL (
               SELECT id,batch_id,received_at,event_type,case_version FROM otto.inbox
               WHERE workspace_id=c.workspace_id AND case_id=c.id
                 AND status IN ('pending','claimed')
               ORDER BY (batch_id IS NOT NULL) DESC,
                        (event_type IN ('approval.decided','ownership.returned')) DESC,
                        arrival LIMIT 1
           ) i
           LEFT JOIN otto.batches b
             ON (b.workspace_id,b.case_id,b.id)=(c.workspace_id,c.id,i.batch_id)
           WHERE (c.lease_until IS NULL OR c.lease_until <= clock_timestamp())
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
        """SELECT 1 FROM otto.inbox WHERE workspace_id=%s AND case_id=%s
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
            """UPDATE otto.runs SET outcome='expired',finished_at=clock_timestamp()
               WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND outcome='running'
               RETURNING thread_id""",
            (*ids, batch_id),
        )
        if abandoned := await expired.fetchone():
            previous_thread = abandoned["thread_id"]
        await db.execute(
            """UPDATE otto.batches SET status='running',retry_at=NULL
               WHERE workspace_id=%s AND case_id=%s AND id=%s""",
            (*ids, batch_id),
        )
    else:
        await db.execute(
            "INSERT INTO otto.batches (workspace_id,case_id,id,status) VALUES (%s,%s,%s,'running')",
            (*ids, batch_id),
        )
        # Keep the selected head even when a control event jumped the queue.
        # Only consecutive chat messages after that head may join this batch.
        cursor = await db.execute(
            """SELECT id,actor_id,event_type,received_at,assignment FROM otto.inbox
               WHERE workspace_id=%s AND case_id=%s AND status='pending'
               ORDER BY (id=%s) DESC,arrival LIMIT %s""",
            (*ids, row["head"], MAX_MESSAGES),
        )
        candidates = await cursor.fetchall()
        head = candidates[0]
        selected = [head["id"]]
        for event in candidates[1:]:
            if (
                head["event_type"] != "customer.message"
                or event["event_type"] != head["event_type"]
                or event["actor_id"] != head["actor_id"]
                or event["assignment"] != head["assignment"]
                or event["received_at"] > head["received_at"] + BURST
            ):
                break
            selected.append(event["id"])
        await db.execute(
            """UPDATE otto.inbox SET batch_id=%s,status='claimed'
               WHERE workspace_id=%s AND case_id=%s AND id=ANY(%s)""",
            (batch_id, *ids, selected),
        )

    thread = await _session(db, key, rollover=previous is not None)
    await db.execute(
        """UPDATE otto.lanes SET lease_generation=%s,lease_until=clock_timestamp()+%s
           WHERE workspace_id=%s AND id=%s""",
        (fence, LEASE, *ids),
    )
    await db.execute(
        """INSERT INTO otto.runs
           (workspace_id,case_id,batch_id,lease_generation,thread_id,input_version,outcome)
           VALUES (%s,%s,%s,%s,%s,%s,'running')""",
        (*ids, batch_id, fence, thread, row["case_version"]),
    )
    events = await db.execute(
        """SELECT * FROM otto.inbox WHERE workspace_id=%s AND case_id=%s AND batch_id=%s
           ORDER BY arrival""",
        (*ids, batch_id),
    )
    return Work(
        key,
        batch_id,
        thread,
        fence,
        row["reference"],
        previous_thread,
        await events.fetchall(),
        row["command"],
        row["failures"] or 0,
    )


async def renew(db: Connection, work: Work) -> bool:
    # Lock the lane before any journal write. The network never holds this lock.
    row = await db.execute(
        """UPDATE otto.lanes SET lease_until=clock_timestamp()+%s
       WHERE workspace_id=%s AND id=%s AND lease_generation=%s AND lease_until>clock_timestamp()""",
        (LEASE, work.key.workspace_id, work.key.case_id, work.fence),
    )
    return row.rowcount == 1

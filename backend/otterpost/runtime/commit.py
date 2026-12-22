"""Local write-ahead journal and fenced completion. No operational SQL."""

from random import uniform
from typing import Literal

from psycopg.types.json import Jsonb

from otterpost.adapters.platform import Command, Receipt
from otterpost.adapters.postgres import Connection
from otterpost.domain.contracts import Execution
from otterpost.runtime.batches import Work, renew


async def stage(db: Connection, batch: Work, command: Command, execution: Execution | None) -> bool:
    if not await renew(db, batch):
        return False
    await db.execute(
        """UPDATE otto.batches SET command=%s WHERE workspace_id=%s AND case_id=%s AND id=%s""",
        (Jsonb(command.model_dump(mode="json", exclude_none=True)), *batch.ids),
    )
    await db.execute(
        """UPDATE otto.runs SET input_version=%s,execution=%s WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND lease_generation=%s""",
        (
            command.expected_version,
            Jsonb(execution.model_dump(mode="json")) if execution else None,
            *batch.ids,
            batch.fence,
        ),
    )
    return True


async def finish(
    db: Connection,
    batch: Work,
    outcome: Literal["committed", "superseded", "stale", "retry", "failed"],
    receipt: Receipt | None = None,
    peer_status: str | None = None,
) -> None:
    if not await renew(db, batch):
        return
    if peer_status is not None:
        await db.execute(
            """UPDATE otto.inbox SET payload=%s WHERE workspace_id=%s AND case_id=%s
               AND batch_id=%s AND source='refund-desk' AND event_type='peer.status_requested'""",
            (Jsonb({"scan": peer_status}), *batch.ids),
        )
    if outcome == "stale":
        await db.execute(
            "UPDATE otto.batches SET command=NULL WHERE workspace_id=%s AND case_id=%s AND id=%s",
            batch.ids,
        )
    if receipt:
        await db.execute(
            "UPDATE otto.batches SET receipt=%s WHERE workspace_id=%s AND case_id=%s AND id=%s",
            (Jsonb(receipt.model_dump(mode="json")), *batch.ids),
        )
    retry = outcome in ("stale", "retry")
    await db.execute(
        """UPDATE otto.runs SET outcome=%s,finished_at=clock_timestamp()
           WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND lease_generation=%s""",
        (outcome, *batch.ids, batch.fence),
    )
    await db.execute(
        """UPDATE otto.batches SET status=%s, failures=failures+%s,
             retry_at=CASE WHEN %s THEN clock_timestamp()+(power(2,least(5,failures))+%s)*interval '1 second'
                           ELSE NULL END
           WHERE workspace_id=%s AND case_id=%s AND id=%s""",
        (
            "retry" if retry else outcome,
            int(outcome in ("retry", "failed", "stale")),
            outcome == "retry",
            uniform(0, 0.5),
            *batch.ids,
        ),
    )
    if not retry:
        await db.execute(
            """UPDATE otto.inbox SET status=%s WHERE workspace_id=%s AND case_id=%s
               AND batch_id=%s AND status='claimed'""",
            ("processed" if outcome == "committed" else outcome, *batch.ids),
        )
    await db.execute(
        """UPDATE otto.lanes SET lease_until=NULL
           WHERE workspace_id=%s AND id=%s AND lease_generation=%s""",
        (batch.key.workspace_id, batch.key.case_id, batch.fence),
    )

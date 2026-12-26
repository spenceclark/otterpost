"""Run the overnight review: when it is due, what it is given, and saving what it found.

A run is a row. It is claimed with a lease, thinks outside every lock, and saves its drafts, its
evidence and the answers it has read in one transaction. A crash before that leaves the answers
unread, and a crash after it leaves nothing to repeat.
"""

import asyncio
import logging
from copy import deepcopy
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg import errors
from psycopg.types.json import Jsonb

from otterpost.api import knowledge
from otterpost.domain import review
from otterpost.domain.case import Data

logger = logging.getLogger(__name__)
TRIES = 3
PAUSE = 20  # Seconds before the second try, and twice that before the third.
OPEN = "state IN ('waiting','running')"


async def gather(db: Any, workspace: Any) -> tuple[list[Data], int, list[Data], list[Data]]:
    """The answers to read, how many have no depot, every fact, and every case."""
    facts = await knowledge.everything(db, workspace)
    cases = await knowledge.cases(db, workspace)
    places = await (
        await db.execute(
            "SELECT reference,depot FROM parcel_depots WHERE workspace_id=%s", (workspace,)
        )
    ).fetchall()
    read = await (
        await db.execute(
            "SELECT reference,answer FROM answers_read WHERE workspace_id=%s", (workspace,)
        )
    ).fetchall()
    done = {(r["reference"], r["answer"]) for r in [*read, *facts] if r["answer"] is not None}
    answers, homeless = review.unread(cases, {p["reference"]: p["depot"] for p in places}, done)
    return answers, homeless, facts, cases


async def ask(state: Any, user: Data, request: str, name: str) -> Data:
    """Queue a run for the loop to pick up. One at a time, and a second press joins the first."""
    workspace = user["workspace_id"]
    if not state.clock:
        raise HTTPException(503, "The case clock hasn't been read yet. Try again.")
    async with state.pool.connection() as db:
        try:
            async with db.transaction():
                await db.execute(
                    "INSERT INTO review_runs(id,workspace_id,asked_by,clock_at) VALUES(%s,%s,%s,%s)",
                    (request, workspace, name, state.clock),
                )
        except errors.UniqueViolation:
            pass  # This press again, or one already under way.
        row = await (
            await db.execute(
                f"""SELECT id,state FROM review_runs WHERE workspace_id=%s AND (id=%s OR {OPEN})
                ORDER BY id=%s DESC LIMIT 1""",
                (workspace, request, request),
            )
        ).fetchone()
    return {"id": str(row["id"]), "state": row["state"]} if row else {"state": "done"}


async def tick(state: Any, workspaces: set[Any]) -> None:
    """Start whatever is due. Nothing starts while Otto is paused, and it catches up afterwards."""
    if not knowledge.enabled() or state.paused or not state.clock:
        return
    for workspace in workspaces:
        lease = uuid4()
        async with state.pool.connection() as db:
            night = review.latest_night(state.clock)
            await db.execute(
                f"""INSERT INTO review_runs(id,workspace_id,night,clock_at)
                SELECT %s,%s,%s,%s WHERE NOT EXISTS(SELECT FROM review_runs
                  WHERE workspace_id=%s AND (night>=%s OR {OPEN})) ON CONFLICT DO NOTHING""",
                (uuid4(), workspace, night, state.clock, workspace, night),
            )
            # A process that dies with a run in hand has used up a try as well.
            await db.execute(
                """UPDATE review_runs SET state='failed',error=coalesce(error,'Interrupted'),
                lease=NULL,revision=revision+1
                WHERE workspace_id=%s AND state='running' AND lease_until<now() AND attempts>=%s""",
                (workspace, TRIES),
            )
            if not state.available:
                continue
            row = await (
                await db.execute(
                    """UPDATE review_runs SET state='running',attempts=attempts+1,clock_at=%s,
                    lease=%s,lease_until=now()+interval '120 seconds',revision=revision+1
                    WHERE workspace_id=%s AND (state='running' AND lease_until<now()
                      OR state='waiting' AND (retry_at IS NULL OR retry_at<=now()))
                    RETURNING id,workspace_id,attempts""",
                    (state.clock, lease, workspace),
                )
            ).fetchone()
        if row:
            work = asyncio.create_task(run(state, row, lease))
            state.thinking.add(work)
            work.add_done_callback(state.thinking.discard)


async def run(state: Any, row: Data, lease: UUID) -> None:
    """Read one batch. A run with more to read goes back to waiting, and the loop picks it up."""
    result: Data = {"cost_usd": "0", "seconds": 0, "model": None}
    try:
        async with state.pool.connection() as db:
            answers, _, facts, _ = await gather(db, row["workspace_id"])
        batch = answers[: review.BATCH]
        findings: list[Data] = []
        if batch:
            response = await state.worker.post(
                "/review",
                headers=state.event_headers,
                json={"run": str(row["id"]), "depots": review.material(batch, facts)},
                timeout=105,
            )
            response.raise_for_status()
            result = response.json()
            if result["error"]:
                raise ValueError(result["error"])
            findings = result["findings"]
        async with state.gate, state.pool.connection() as db:
            await save(db, row, lease, batch, facts, findings, result, state.clock)
        return
    except Exception as exc:  # noqa: BLE001 - background work must always release its lease
        reason = result.get("error") or type(exc).__name__
    logger.warning("Review not saved (%s)", reason)
    last = row["attempts"] >= TRIES
    async with state.pool.connection() as db:
        await db.execute(
            """UPDATE review_runs SET state=%s,error=%s,lease=NULL,lease_until=NULL,
            retry_at=now()+%s*interval '1 second',cost_usd=cost_usd+%s,seconds=seconds+%s,
            model=coalesce(%s,model),revision=revision+1 WHERE id=%s AND lease=%s""",
            (
                "failed" if last else "waiting",
                reason,
                row["attempts"] * PAUSE,
                result["cost_usd"],
                result["seconds"],
                result["model"],
                row["id"],
                lease,
            ),
        )


def standing(facts: list[Data], batch: list[Data]) -> list[list[Data]]:
    """What the model was told is on record for these depots."""
    return [review.on_record(facts, d) for d in sorted({a["depot"] for a in batch})]


async def save(
    db: Any,
    row: Data,
    lease: UUID,
    batch: list[Data],
    before: list[Data],
    findings: list[Data],
    result: Data,
    now: str,
) -> None:
    workspace = row["workspace_id"]
    await knowledge.lock(db, workspace)
    held = await (
        await db.execute("SELECT lease FROM review_runs WHERE id=%s FOR UPDATE", (row["id"],))
    ).fetchone()
    if held["lease"] != lease:
        return
    answers, _, facts, cases = await gather(db, workspace)
    spent = (result["cost_usd"], result["seconds"], result["model"])
    if any(a not in answers for a in batch) or standing(facts, batch) != standing(before, batch):
        # Somebody corrected an answer or decided on a fact meanwhile. Read again with that in view.
        await db.execute(
            """UPDATE review_runs SET state='waiting',attempts=attempts-1,lease=NULL,lease_until=NULL,
            retry_at=NULL,cost_usd=cost_usd+%s,seconds=seconds+%s,model=coalesce(%s,model),
            revision=revision+1 WHERE id=%s""",
            (*spent, row["id"]),
        )
        return
    old = {f["number"]: deepcopy(f) for f in facts}
    kept, left_out = review.file(facts, findings, batch, cases, now)
    await knowledge.write(db, workspace, old, facts)
    for k in kept:
        for a in k["from"]:
            links = [(k["number"], k["kind"], k["draft"])] if k["number"] else []
            links += [(k["draft"], "source", None)] if k["draft"] else []
            for number, kind, draft in links:
                await db.execute(
                    """INSERT INTO fact_evidence(workspace_id,number,kind,reference,answer,draft,run,clock_at)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (workspace, number, kind, a["reference"], a["answer"], draft, row["id"], now),
                )
    for a in batch:
        await db.execute(
            "INSERT INTO answers_read(workspace_id,reference,answer,run) VALUES(%s,%s,%s,%s)",
            (workspace, a["reference"], a["answer"], row["id"]),
        )
    await db.execute(
        """UPDATE review_runs SET state=%s,attempts=0,lease=NULL,lease_until=NULL,retry_at=NULL,
        error=NULL,answers=answers+%s,found=found||%s,left_out=left_out||%s,cost_usd=cost_usd+%s,
        seconds=seconds+%s,model=coalesce(%s,model),revision=revision+1 WHERE id=%s""",
        (
            "waiting" if len(answers) > len(batch) else "done",
            len(batch),
            Jsonb([{k: v for k, v in f.items() if k != "from"} for f in kept]),
            Jsonb(left_out),
            *spent,
            row["id"],
        ),
    )


async def history(state: Any, user: Data) -> Data:
    """For the Knowledge screen: the latest runs, and what the next one has to read."""
    async with state.pool.connection() as db:
        rows = await (
            await db.execute(
                """SELECT id,night,asked_by,clock_at,state,attempts,answers,found,left_out,model,
                cost_usd::float AS cost_usd,seconds::float AS seconds,error FROM review_runs
                WHERE workspace_id=%s ORDER BY position DESC LIMIT 10""",
                (user["workspace_id"],),
            )
        ).fetchall()
        answers, homeless, _, _ = await gather(db, user["workspace_id"])
    return {
        "runs": [knowledge.plain(r) for r in rows],
        "unread": len(answers),
        "no_depot": homeless,
        "next": review.next_night(state.clock) if state.clock else None,
    }

"""What is waiting to wake Otto, and which texts are waiting to be sent.

The inbox and the outbox are written in the same transaction as the case they belong to. A
wake-up can't be lost between arriving and being thought about, and a text can't be sent unless
the turn that wrote it was saved. Every write happens while the case row is locked.
"""

from typing import Any

from psycopg.types.json import Jsonb

from otterpost.domain.case import Data

CLAIM = 30  # Seconds a sender has to finish one text before it counts as interrupted.


# Inbox


async def waiting(db: Any, workspace: Any, ref: str) -> tuple[list[int], list[Data]]:
    """Every reason to wake him that no turn has dealt with, oldest first."""
    rows = await (
        await db.execute(
            """SELECT id,kind,detail,about FROM otto_inbox
            WHERE workspace_id=%s AND reference=%s AND status='waiting' ORDER BY id""",
            (workspace, ref),
        )
    ).fetchall()
    reasons = [{"kind": r["kind"], "detail": r["detail"], **r["about"]} for r in rows]
    return [r["id"] for r in rows], reasons


async def receive(db: Any, row: Data, s: Data, closed: str, turn: str | None) -> None:
    """Add what is new, and close what is no longer waiting with how it ended."""
    before = dict(zip(row["inbox"], row["document"]["reasons"], strict=True))
    gone = [key for key, reason in before.items() if reason not in s["reasons"]]
    if gone:
        await db.execute(
            "UPDATE otto_inbox SET status=%s, turn_id=%s, closed_at=now() WHERE id=ANY(%s)",
            (closed, turn, gone),
        )
    for reason in s["reasons"]:
        if reason in before.values():
            continue
        about = {k: v for k, v in reason.items() if k not in ("kind", "detail")}
        await db.execute(
            """INSERT INTO otto_inbox(workspace_id,reference,kind,detail,about,clock_at)
            VALUES(%s,%s,%s,%s,%s,%s)""",
            (
                row["workspace_id"],
                row["reference"],
                reason["kind"],
                reason["detail"],
                Jsonb(about),
                s["now"],
            ),
        )
    row["inbox"], s["reasons"] = await waiting(db, row["workspace_id"], row["reference"])


# Outbox


async def post(db: Any, row: Data, s: Data, turn: str | None) -> None:
    """Queue each newly written text. Its words stay in the case, so they are kept only once."""
    known = {m["text"]["id"] for m in row["document"]["history"] if m.get("text")}
    for m in s["history"]:
        text = m.get("text")
        if text and text["status"] == "waiting" and text["id"] not in known:
            await db.execute(
                """INSERT INTO otto_outbox(id,workspace_id,reference,message,turn_id,clock_at)
                VALUES(%s,%s,%s,%s,%s,%s)""",
                (text["id"], row["workspace_id"], row["reference"], m["id"], turn, s["now"]),
            )


async def due(db: Any) -> list[Data]:
    """Texts to send, in the order they were written, and any whose sender never came back."""
    return await (
        await db.execute(
            """SELECT id,workspace_id,reference,status FROM otto_outbox
            WHERE status='waiting' OR (status='sending' AND claimed_until<now())
            ORDER BY written_at,message"""
        )
    ).fetchall()


async def claim(db: Any, key: Any) -> bool:
    taken = await db.execute(
        """UPDATE otto_outbox SET status='sending',
        claimed_until=now()+make_interval(secs => %s) WHERE id=%s AND status='waiting'""",
        (CLAIM, key),
    )
    return bool(taken.rowcount)


async def close(db: Any, key: Any, status: str) -> None:
    """`done` means the carrier answered. What it said is in `texts`."""
    await db.execute(
        """UPDATE otto_outbox SET status=%s, claimed_until=NULL, closed_at=coalesce(closed_at,now())
        WHERE id=%s""",
        (status, key),
    )

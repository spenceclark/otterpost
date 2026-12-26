"""What Otto knows about a customer, kept across their parcels.

It is read by the customer on the case row, which came from Logistics, and never by anything Otto
or a browser sends. It joins the case document while a case is open and is written back in the same
transaction, so an item saved in a turn exists only if that turn's reply does.
"""

import os
from datetime import UTC
from typing import Any

from fastapi import HTTPException

from otterpost.domain.case import Data


def enabled() -> bool:
    """Off means Otto has no tool for it and nobody is shown it. Nothing is deleted."""
    return os.getenv("OTTO_MEMORY", "true") == "true"


async def load(db: Any, row: Data) -> Data:
    """What is in use for this customer, the last number given out, which messages on this parcel
    had something removed, and when Dispatch last removed anything from any of their parcels."""
    rows = await (
        await db.execute(
            """SELECT number,reference,message,note,state,clock_at,ended_clock_at FROM customer_memory
            WHERE workspace_id=%s AND customer_id=%s ORDER BY number""",
            (row["workspace_id"], row["customer_id"]),
        )
    ).fetchall()
    withdrawn = [r["ended_clock_at"] for r in rows if r["state"] == "withdrawn"]
    return {
        "last": rows[-1]["number"] if rows else 0,
        "withdrawn": max(withdrawn).astimezone(UTC).isoformat() if withdrawn else None,
        "removed": [
            r["message"]
            for r in rows
            if r["state"] in ("deleted", "withdrawn") and r["reference"] == row["reference"]
        ],
        "items": [
            {
                "id": r["number"],
                "state": "active",
                "at": r["clock_at"].astimezone(UTC).isoformat(),
                "note": r["note"],
                "parcel": r["reference"],
                "message": r["message"],
            }
            for r in rows
            if r["state"] == "active"
        ],
    }


async def store(db: Any, row: Data, s: Data) -> None:
    """Write what changed. Two parcels of one customer can't both take a number or end an item."""
    before = row["document"].get("memory")
    if s.get("memory") == before or before is None:
        return
    key = (row["workspace_id"], row["customer_id"])
    known = {i["id"] for i in before["items"]}
    for i in s["memory"]["items"]:
        if i["id"] not in known:
            await db.execute(
                """INSERT INTO customer_memory(workspace_id,customer_id,number,reference,message,note,clock_at)
                VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                (*key, i["id"], i["parcel"], i["message"], i["note"], i["at"]),
            )
        if i["state"] != "active":
            ended = await db.execute(
                """UPDATE customer_memory SET state=%s, note=NULL, ended_clock_at=%s, ended_at=now(), ended_by=%s
                WHERE workspace_id=%s AND customer_id=%s AND number=%s AND state='active'""",
                (i["state"], i["ended"], i["ended_by"], *key, i["id"]),
            )
            if not ended.rowcount:
                raise HTTPException(409, "That was changed on another parcel. Try again.")
    s["memory"] = await load(db, row)

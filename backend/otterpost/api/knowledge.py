"""Facts about depots, and which depot handles each parcel. Kept here because Logistics is frozen.

A case's depot and that depot's approved facts join its document while it is open. The depot is
written back with the case. Facts change only from the Knowledge screen.
"""

import os
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

import psycopg
from fastapi import HTTPException
from psycopg import errors

from otterpost.domain import knowledge
from otterpost.domain.case import Data, Refused

TIMES = ("first_seen", "confirmed", "check_at", "written", "approved", "ended")
MOVES = ("state", "confirmed", "check_at", "approved_by", "approved", "ended_by", "ended")
COLUMNS = (
    "number,request_id,depot,fact,source,reference,answer,replaces,state,first_seen,confirmed,"
    "check_at,written_by,written,approved_by,approved,ended_by,ended,question"
)


def enabled() -> bool:
    """Off means Otto gets no facts and Dispatch has no Knowledge screen. Nothing is deleted."""
    return os.getenv("OTTO_KNOWLEDGE", "true") == "true"


def plain(row: Data) -> Data:
    """Times as the domain keeps them."""
    return {
        k: v.astimezone(UTC).isoformat() if isinstance(v, datetime) else v for k, v in row.items()
    }


async def load(db: Any, row: Data) -> Data:
    """This parcel's depot and its approved facts. He works without them if they can't be read."""
    try:
        # A savepoint, so a failed read here doesn't take the case down with it.
        async with db.transaction():
            place = await (
                await db.execute(
                    "SELECT depot,set_by,clock_at FROM parcel_depots WHERE workspace_id=%s AND reference=%s",
                    (row["workspace_id"], row["reference"]),
                )
            ).fetchone()
            depot = place["depot"] if place else None
            facts = await (
                await db.execute(
                    f"""SELECT {COLUMNS} FROM business_facts
                    WHERE workspace_id=%s AND depot=%s AND state='approved' ORDER BY number""",
                    (row["workspace_id"], depot),
                )
            ).fetchall()
            against = await disputes(db, row["workspace_id"]) if facts else {}
    except psycopg.Error as exc:
        return {"unavailable": type(exc).__name__}
    return {
        "depot": depot,
        "by": place["set_by"] if place else None,
        "at": plain(place)["clock_at"] if place else None,
        "facts": [{**plain(f), "disputed": against.get(f["number"])} for f in facts],
    }


async def disputes(db: Any, workspace: Any) -> dict[int, str]:
    """Facts that an answer disagrees with, and when the latest such answer was given. It lasts until
    somebody settles it, decides on the draft it led to, or corrects the answer."""
    rows = await (
        await db.execute(
            """SELECT e.number, max((a->>'at')::timestamptz) AS at FROM fact_evidence e
            JOIN otto_cases c USING(workspace_id,reference)
            CROSS JOIN jsonb_array_elements(c.document->'answers') a
            LEFT JOIN business_facts d ON (d.workspace_id,d.number)=(e.workspace_id,e.draft)
            WHERE e.workspace_id=%s AND e.kind='contradicts' AND e.settled_by IS NULL
              AND coalesce(d.state,'draft')='draft'
              AND (a->>'id')::int=e.answer AND a->>'state'='active' GROUP BY 1""",
            (workspace,),
        )
    ).fetchall()
    return {r["number"]: plain(r)["at"] for r in rows}


async def store(db: Any, row: Data, s: Data) -> None:
    """Keep the depot Dispatch chose."""
    before, after = row["document"].get("knowledge"), s.get("knowledge")
    if before == after or not after or "unavailable" in after:
        return
    try:
        await db.execute(
            """INSERT INTO parcel_depots(workspace_id,reference,depot,set_by,clock_at)
            VALUES(%s,%s,%s,%s,%s) ON CONFLICT(workspace_id,reference)
            DO UPDATE SET depot=excluded.depot,set_by=excluded.set_by,clock_at=excluded.clock_at""",
            (row["workspace_id"], row["reference"], after["depot"], after["by"], after["at"]),
        )
    except errors.ForeignKeyViolation:
        raise HTTPException(409, "Choose a depot from the list.") from None
    s["knowledge"] = await load(db, row)


async def lock(db: Any, workspace: Any) -> None:
    """One change to a workspace's facts at a time, whether a person or the review is making it."""
    await db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"facts {workspace}",))


async def write(db: Any, workspace: Any, before: dict[int, Data], facts: list[Data]) -> None:
    names = COLUMNS.split(",")
    for f in facts:
        if f["number"] not in before:
            try:
                await db.execute(
                    f"INSERT INTO business_facts(workspace_id,{COLUMNS}) "
                    f"VALUES(%s{',%s' * len(names)})",
                    (workspace, *[f[k] for k in names]),
                )
            except errors.ForeignKeyViolation:
                raise HTTPException(409, "Choose a depot from the list.") from None
        elif f != before[f["number"]]:
            await db.execute(
                f"""UPDATE business_facts SET {",".join(k + "=%s" for k in MOVES)},revision=revision+1
                WHERE workspace_id=%s AND number=%s""",
                (*[f[k] for k in MOVES], workspace, f["number"]),
            )


async def everything(db: Any, workspace: Any) -> list[Data]:
    sql = f"SELECT {COLUMNS} FROM business_facts WHERE workspace_id=%s ORDER BY number"
    return [plain(f) for f in await (await db.execute(sql, (workspace,))).fetchall()]


async def cases(db: Any, workspace: Any) -> list[Data]:
    sql = """SELECT reference,customer_name,document->'answers' AS answers FROM otto_cases
        WHERE workspace_id=%s"""
    return await (await db.execute(sql, (workspace,))).fetchall()


async def listing(state: Any, user: Data) -> Data:
    """The Knowledge screen: every fact, the answer behind it and the cases that were given it."""
    async with state.pool.connection() as db:
        facts = await everything(db, user["workspace_id"])
        answers = {
            (c["reference"], a["id"]): a
            for c in await cases(db, user["workspace_id"])
            for a in c["answers"] or []
        }
        used = await (
            await db.execute(
                """SELECT n::int AS number, array_agg(DISTINCT reference ORDER BY reference) AS cases
                FROM otto_turns, jsonb_array_elements_text(trace->'knowledge'->'given') n
                WHERE workspace_id=%s AND outcome='committed' GROUP BY 1""",
                (user["workspace_id"],),
            )
        ).fetchall()
        depots = await (await db.execute("SELECT name FROM depots ORDER BY name")).fetchall()
        disputed = await disputes(db, user["workspace_id"])
        evidence = await (
            await db.execute(
                "SELECT * FROM fact_evidence WHERE workspace_id=%s ORDER BY id",
                (user["workspace_id"],),
            )
        ).fetchall()
    given = {u["number"]: u["cases"] for u in used}
    states = {f["number"]: f["state"] for f in facts}

    def quote(e: Data) -> Data:
        said = answers.get((e["reference"], e["answer"]), {})
        return {
            "reference": e["reference"],
            "summary": said.get("summary"),
            "author": said.get("author"),
            "at": said.get("at"),
            "corrected": said.get("state") != "active",
        }

    def beside(number: int, *kinds: str) -> list[Data]:
        rows = [e for e in evidence if e["number"] == number and e["kind"] in kinds]
        return list({(e["reference"], e["answer"]): e for e in rows}.values())

    for f in facts:
        del f["request_id"]
        sources = beside(f["number"], "source")
        if f["reference"] and not sources:
            sources = [f]
        f["sources"] = [quote(e) for e in sources]
        f["also"] = [quote(e) for e in beside(f["number"], "supports")]
        # Until somebody decides, by settling it here or by deciding on the draft it led to.
        f["against"] = [
            {**quote(e), "draft": e["draft"]}
            for e in beside(f["number"], "contradicts")
            if not e["settled_by"] and states.get(e["draft"], "draft") == "draft"
        ]
        f["disputed"] = disputed.get(f["number"]) if f["state"] == "approved" else None
        f["disagrees_with"] = [
            e["number"]
            for e in evidence
            if e["draft"] == f["number"] and e["kind"] == "contradicts"
        ][:1]
        f["turned_down"] = [
            e["number"] for e in evidence if e["draft"] == f["number"] and e["kind"] == "again"
        ][:1]
        f["given_to"] = given.get(f["number"], [])
    return {
        "clock_at": state.clock,
        "depots": [d["name"] for d in depots],
        "facts": facts,
    }


async def words(state: Any, user: Data) -> dict[int, str]:
    """What each numbered fact says, for reading a turn back."""
    async with state.pool.connection() as db:
        return {f["number"]: f["fact"] for f in await everything(db, user["workspace_id"])}


async def command(state: Any, user: Data, b: Data, name: str) -> Data:
    """The caller holds the gate, so no turn commits between a decision and its taking effect."""
    workspace = user["workspace_id"]
    if not state.clock:
        raise HTTPException(503, "The case clock hasn't been read yet. Try again.")
    async with state.pool.connection() as db:
        await lock(db, workspace)
        facts = await everything(db, workspace)
        # A lost response and a second press must not write the same fact twice.
        again = next((f for f in facts if str(f["request_id"]) == b["request_id"]), None)
        if again:
            return {"number": again["number"], "state": again["state"]}
        before = {f["number"]: deepcopy(f) for f in facts}
        try:
            done = knowledge.command(facts, b, await cases(db, workspace), state.clock, name)
        except Refused as exc:
            raise HTTPException(409, str(exc)) from None
        except KeyError, TypeError, AttributeError:
            raise HTTPException(422, "Check the form fields.") from None
        await write(db, workspace, before, facts)
        old = before.get(b.get("number"))
        if b["operation"] == "edit" and old and old["state"] == "draft":
            # Better words for the same finding, so the answers behind it come along.
            await db.execute(
                """INSERT INTO fact_evidence(workspace_id,number,kind,reference,answer,draft,run,clock_at)
                SELECT workspace_id,CASE WHEN number=%(old)s THEN %(new)s ELSE number END,kind,reference,
                  answer,CASE WHEN draft=%(old)s THEN %(new)s ELSE draft END,run,clock_at
                FROM fact_evidence WHERE workspace_id=%(ws)s AND settled_by IS NULL
                  AND (number=%(old)s OR draft=%(old)s) ORDER BY id""",
                {"old": old["number"], "new": done["number"], "ws": workspace},
            )
        if b["operation"] == "confirm":
            await db.execute(
                """UPDATE fact_evidence SET settled_by=%s WHERE workspace_id=%s AND number=%s
                AND kind='contradicts' AND settled_by IS NULL""",
                (name, workspace, done["number"]),
            )
    return {"number": done["number"], "state": done["state"]}

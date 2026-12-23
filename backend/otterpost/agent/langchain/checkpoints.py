"""Provision LangGraph tables once, then open a small restricted runtime pool."""

import asyncio
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

# The saver issues unqualified SQL. Neither connection may resolve names in
# public or in the schema containing authoritative parcel records.


async def select_schema(db: AsyncConnection[DictRow]) -> None:
    # Some session poolers silently discard startup options. Set the path on
    # every physical connection, including the first migration connection.
    await db.execute("SET search_path TO checkpoints")
    row = await (await db.execute("SELECT current_schema() AS active")).fetchone()
    if not row or row["active"] != "checkpoints":
        raise RuntimeError("Checkpoint schema unavailable")


async def setup() -> None:
    """Compose runs this entry point with the migration role before starting the API."""
    async with await AsyncConnection[DictRow].connect(
        os.environ["OTTO_DSN"], autocommit=True, row_factory=dict_row
    ) as db:
        await select_schema(db)
        # Saver migrations include concurrent index builds, hence autocommit.
        # A session lock still serialises overlapping migration containers.
        await db.execute("SELECT pg_advisory_lock(1048)")
        await AsyncPostgresSaver(db).setup()
        await db.execute("GRANT USAGE ON SCHEMA checkpoints TO otto_app")
        await db.execute(
            "GRANT SELECT, INSERT, UPDATE ON checkpoints, checkpoint_blobs, checkpoint_writes TO otto_app"
        )
        # Closing the connection releases the advisory lock, including on failure.


@asynccontextmanager
async def open_saver(dsn: str) -> AsyncIterator[AsyncPostgresSaver]:
    """No DDL in the worker. Probe the installed schema before accepting work."""
    async with AsyncConnectionPool[AsyncConnection[DictRow]](
        dsn,
        min_size=1,
        max_size=2,
        open=False,
        kwargs={"autocommit": True, "row_factory": dict_row},
        configure=select_schema,
    ) as pool:
        async with pool.connection() as db:
            await db.execute("SELECT 1 FROM checkpoints LIMIT 0")
        yield AsyncPostgresSaver(pool)


if __name__ == "__main__":
    # psycopg's async driver requires the selector event loop on Windows.
    if sys.platform == "win32":
        asyncio.run(setup(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(setup())

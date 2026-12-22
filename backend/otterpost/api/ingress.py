"""Private HTTP subscriber. A successful response means the inbox commit finished."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import compare_digest
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.platform import Event, Platform
from otterpost.adapters.postgres import Connection
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.planner import open_planner
from otterpost.api.peer import router
from otterpost.runtime.reviews import accept
from otterpost.runtime.worker import Workers


def token(name: str, directory: str = "/keys") -> str:
    return "Bearer " + (Path(directory) / name).read_text().strip()


@asynccontextmanager
async def lifespan(app: FastAPI):
    dsn = os.environ["OTTO_DSN"]
    async with (
        AsyncConnectionPool[Connection](
            dsn, open=False, min_size=1, max_size=5, timeout=3, kwargs={"row_factory": dict_row}
        ) as pool,
        open_planner(dsn, AgentSettings(), pool) as planner,
        httpx.AsyncClient(
            base_url="http://backend:8080",
            headers={"Authorization": token("service")},
            trust_env=False,
            timeout=5,
        ) as http,
        asyncio.TaskGroup() as tasks,
    ):
        app.state.pool = pool
        app.state.planner = planner
        workers = Workers(pool, planner, Platform(http))
        app.state.workers = workers
        app.state.auth = token("events")
        app.state.refund_auth = await asyncio.to_thread(token, "refund", "/peer")
        tasks.create_task(workers.run())
        try:
            yield
        finally:
            workers.stop.set()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)


def authenticate(request: Request) -> None:
    if not compare_digest(
        request.headers.get("authorization", "").encode(), app.state.auth.encode()
    ):
        raise HTTPException(401)


@app.get("/health/ready")
async def ready() -> dict[str, bool]:
    if not app.state.workers.ready():
        raise HTTPException(503)
    async with app.state.pool.connection() as db:
        await db.execute("SELECT 1 FROM otto.inbox LIMIT 0")
    return {"ready": True}


@app.post("/events")
async def ingest(event: Event, request: Request) -> dict[str, bool]:
    authenticate(request)
    async with app.state.pool.connection() as db:
        # Retain only a valid W3C trace parent, never arbitrary incoming headers.
        parent = request.headers.get("traceparent", "")
        if re.fullmatch(r"00-[0-9a-f]{32}-[0-9a-f]{16}-0[01]", parent):
            event.payload["_traceparent"] = parent
        fresh = await accept(db, event)
    if fresh and event.event_type == "sms.receipt":
        app.state.planner.traces.receipt(UUID(event.payload["trace_id"]), event.causation_id)
    return {"accepted": True}


@app.get("/traces/{trace_id}", response_class=PlainTextResponse)
async def link(trace_id: UUID, request: Request) -> str:
    authenticate(request)
    url = await app.state.planner.traces.url(trace_id)
    if not url:
        raise HTTPException(503)
    return url

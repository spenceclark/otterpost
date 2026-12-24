"""Private HTTP subscriber. A successful response means the inbox commit finished."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from secrets import compare_digest
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.platform import Event, Platform
from otterpost.adapters.postgres import Connection
from otterpost.agent.langchain.investigator import plan
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.planner import open_planner
from otterpost.api import a2a_status, peer
from otterpost.hosting import database, secret, select_runtime_schema, validate_hosted
from otterpost.runtime.reviews import accept
from otterpost.runtime.worker import Workers


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_hosted()
    dsn = database("OTTO_DSN", "otto_app")
    worker = secret("WORKER_TOKEN", "/keys/service")
    events = secret("EVENT_TOKEN", "/keys/events")
    refund = secret("REFUND_TOKEN", "/peer/refund")
    if len({worker, events, refund}) != 3:
        raise ValueError("Overlapping worker credentials")
    async with (
        AsyncConnectionPool[Connection](
            dsn,
            open=False,
            min_size=1,
            max_size=5,
            timeout=3,
            kwargs={"row_factory": dict_row},
            configure=select_runtime_schema,
        ) as pool,
        open_planner(dsn, AgentSettings(), pool) as planner,
        httpx.AsyncClient(
            base_url="http://bff:8000",
            headers={"Authorization": "Bearer " + worker},
            trust_env=False,
            timeout=5,
        ) as http,
        asyncio.TaskGroup() as tasks,
    ):
        app.state.pool = pool
        app.state.planner = planner
        workers = Workers(pool, planner, Platform(http))
        app.state.workers = workers
        app.state.auth = "Bearer " + events
        app.state.refund_auth = "Bearer " + refund
        tasks.create_task(workers.run())
        try:
            yield
        finally:
            workers.stop.set()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(peer.router)
app.include_router(a2a_status.router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # FastAPI normally echoes invalid input. The platform may have included
    # sensitive text in an unexpected field before our event handler even runs.
    if request.url.path == "/events":
        return JSONResponse({"detail": "Invalid event envelope"}, status_code=422)
    return await request_validation_exception_handler(request, exc)


def authenticate(request: Request) -> None:
    if not compare_digest(
        request.headers.get("authorization", "").encode(), app.state.auth.encode()
    ):
        raise HTTPException(401)


@app.get("/health/live")
async def live() -> dict[str, bool]:
    return {"live": True}


@app.get("/health/ready")
async def ready(request: Request) -> dict[str, object]:
    if not app.state.workers.ready():
        raise HTTPException(503)
    async with app.state.pool.connection() as db:
        if not await (await db.execute("SELECT 1 FROM otto.migrations WHERE version=4")).fetchone():
            raise HTTPException(503)
        if request.headers.get("authorization"):
            authenticate(request)
            rows = await (
                await db.execute("""
                SELECT case_id FROM otto.private_checks WHERE status='waiting' AND unknown_reads>=4
                UNION SELECT case_id FROM otto.batches WHERE status='retry'
                """)
            ).fetchall()
            return {"ready": True, "retrying": [str(row["case_id"]) for row in rows]}
    return {"ready": True}


@app.post("/investigate")
async def investigate(request: Request):
    authenticate(request)
    if os.getenv("INVESTIGATIONS") != "simulated":
        raise HTTPException(404)
    body = await request.json()
    if body.get("schema") != 1:
        raise HTTPException(422)
    try:
        async with asyncio.timeout(90):
            return {"calls": await plan(body["case"], app.state.pool)}
    except Exception:  # noqa: BLE001 - isolate arbitrary model provider errors
        # Never include provider output or customer data in the transport error.
        raise HTTPException(503, "No valid investigation plan") from None


@app.post("/events")
async def ingest(event: Event, request: Request) -> dict[str, bool]:
    authenticate(request)
    try:
        feedback = event.operator_feedback()
    except ValueError:
        # Never echo a malformed private comment in a validation error.
        raise HTTPException(422, "Invalid operator feedback") from None
    async with app.state.pool.connection() as db:
        # Retain only a valid W3C trace parent, never arbitrary incoming headers.
        event.payload.pop("_traceparent", None)
        parent = request.headers.get("traceparent", "")
        if not feedback and re.fullmatch(
            r"00-(?!0{32})[0-9a-f]{32}-(?!0{16})[0-9a-f]{16}-0[01]", parent
        ):
            event.payload["_traceparent"] = parent
        fresh = await accept(db, event)
    # Optional exports follow the commit. A duplicate cannot enqueue another.
    if fresh and feedback:
        app.state.planner.traces.operator_feedback(feedback, event.causation_id)
    elif fresh and event.event_type == "sms.receipt":
        app.state.planner.traces.receipt(
            UUID(event.payload["trace_id"]),
            event.causation_id,
            twilio=event.payload.get("provider") == "twilio",
        )
    return {"accepted": True}


@app.get("/traces/{trace_id}", response_class=PlainTextResponse)
async def link(trace_id: UUID, request: Request) -> str:
    authenticate(request)
    url = await app.state.planner.traces.url(trace_id)
    if not url:
        raise HTTPException(503)
    return url

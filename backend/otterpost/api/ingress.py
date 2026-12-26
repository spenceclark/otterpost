"""Otto's worker. Takes a case, runs one turn and returns what he did. Holds no authority."""

from contextlib import asynccontextmanager
from secrets import compare_digest
from typing import Any
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, ConfigDict

from otterpost.adapters.postgres import Connection
from otterpost.adapters.spend import SpendLedger
from otterpost.agent.models import AgentSettings
from otterpost.agent.otto import run_turn
from otterpost.agent.review import run_review
from otterpost.hosting import database, secret, select_runtime_schema, validate_hosted


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_hosted()
    settings = AgentSettings()
    app.state.settings = settings
    app.state.auth = "Bearer " + secret("EVENT_TOKEN", "/keys/events")
    async with AsyncConnectionPool[Connection](
        database("OTTO_DSN", "otto_app"),
        open=False,
        min_size=1,
        max_size=5,
        timeout=3,
        kwargs={"row_factory": dict_row},
        configure=select_runtime_schema,
    ) as pool:
        app.state.pool = pool
        app.state.ledger = (
            SpendLedger(pool, settings.inference_daily_limit_usd)
            if settings.model_provider != "scripted"
            else None
        )
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Wake(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    case: dict[str, Any]
    notes: list[str] = []


class Night(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    run: UUID
    depots: list[dict[str, Any]]


def authenticate(request: Request) -> None:
    given = request.headers.get("authorization", "")
    if not compare_digest(given.encode(), app.state.auth.encode()):
        raise HTTPException(401)


@app.get("/health/live")
async def live() -> dict[str, bool]:
    return {"live": True}


@app.get("/health/ready")
async def ready() -> dict[str, bool]:
    async with app.state.pool.connection() as db:
        if not await (await db.execute("SELECT 1 FROM otto.migrations WHERE version=4")).fetchone():
            raise HTTPException(503)
    return {"ready": True}


@app.post("/turn")
async def turn(request: Request):
    authenticate(request)
    try:
        wake = Wake.model_validate(await request.json())
    except ValueError:
        # Validation errors echo their input, which is a customer's conversation.
        raise HTTPException(422, "Invalid case") from None
    return await run_turn(
        wake.case, wake.notes, settings=app.state.settings, ledger=app.state.ledger
    )


@app.post("/review")
async def review(request: Request):
    authenticate(request)
    try:
        night = Night.model_validate(await request.json())
    except ValueError:
        raise HTTPException(422, "Invalid review") from None
    return await run_review(
        night.run, night.depots, settings=app.state.settings, ledger=app.state.ledger
    )

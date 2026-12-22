import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from otterpost.adapters.postgres import Connection, snapshot
from otterpost.domain.promise import DemoCommand, Snapshot
from otterpost.runtime.worker import tick
from otterpost.simulation.actions import Conflict, apply


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)
    database_url: SecretStr = Field(default_factory=lambda: SecretStr(""), min_length=1)
    app_env: Literal["local"] = "local"
    app_role: Literal["all"] = "all"
    model_provider: Literal["scripted"] = "scripted"
    sms_provider: Literal["simulated"] = "simulated"
    live_sms_enabled: bool = False
    clock_mode: Literal["simulated"] = "simulated"
    demo_controls: bool = False


class Runtime:
    def __init__(self, settings: Settings):
        if settings.live_sms_enabled or not settings.demo_controls:
            raise ValueError("This build requires local demo controls and simulated SMS.")
        self.pool = AsyncConnectionPool[Connection](
            settings.database_url.get_secret_value(),
            open=False,
            min_size=1,
            max_size=4,
            timeout=2,
            kwargs={"row_factory": dict_row},
        )
        self.heartbeat = 0.0
        self.stop = asyncio.Event()

    async def run(self) -> None:
        while not self.stop.is_set():
            try:
                async with self.pool.connection() as db:
                    await tick(db)
                self.heartbeat = monotonic()
            except Error, PoolTimeout:
                logging.getLogger(__name__).warning("Postgres tick failed. Retrying.")
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=1)
            except TimeoutError:
                pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime = Runtime(Settings())
    app.state.runtime = runtime
    async with runtime.pool, asyncio.TaskGroup() as workers:
        workers.create_task(runtime.run())
        try:
            yield
        finally:
            runtime.stop.set()


app = FastAPI(title="OtterPost local simulator", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


def runtime() -> Runtime:
    return app.state.runtime


@app.get("/health/live")
async def live() -> dict[str, bool]:
    return {"live": True}


@app.get("/health/ready")
async def ready() -> dict[str, bool]:
    service = runtime()
    try:
        async with service.pool.connection() as db:
            row = await (
                await db.execute("SELECT max(version) AS version FROM otterpost.migrations")
            ).fetchone()
    except Error, PoolTimeout:
        row = None
    if not row or row["version"] != 1 or monotonic() - service.heartbeat > 10:
        raise HTTPException(503, "Simulator is not ready")
    return {"ready": True}


@app.get("/api/demo/parcel")
async def parcel() -> Snapshot:
    async with runtime().pool.connection() as db:
        return await snapshot(db, dispatch=False)


@app.get("/api/demo/dispatch")
async def dispatch() -> Snapshot:
    async with runtime().pool.connection() as db:
        return await snapshot(db, dispatch=True)


@app.post("/api/demo/commands")
async def command(
    payload: DemoCommand, x_otterpost_demo: Annotated[Literal["local"], Header()]
) -> dict[str, UUID]:
    # A non-simple header with no CORS permissions keeps cross-origin forms out.
    try:
        async with runtime().pool.connection() as db:
            await apply(db, payload)
    except Conflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"request_id": payload.request_id}


dist = Path("web/dist")
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    @app.get("/dispatch")
    async def index() -> FileResponse:
        return FileResponse(dist / "index.html")

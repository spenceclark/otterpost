import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, MissingCase
from otterpost.api import auth, cases
from otterpost.runtime.worker import tick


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
        self.limits = auth.Limits()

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
    if not row or row["version"] != 2 or monotonic() - service.heartbeat > 10:
        raise HTTPException(503, "Simulator is not ready")
    return {"ready": True}


app.include_router(auth.router)
app.include_router(cases.router)


@app.exception_handler(MissingCase)
async def missing_case(request: Request, exc: MissingCase) -> JSONResponse:
    return JSONResponse({"detail": "Parcel not found."}, status_code=404)


@app.exception_handler(Conflict)
async def conflict(request: Request, exc: Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Invalid input."}, status_code=422)


@app.middleware("http")
async def protect_api(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    login = request.url.path == "/api/session/login"
    bucket = "login" if login else request.method
    limit = 20 if login else 60 if request.method == "POST" else 300
    address = request.client.host if request.client else "local"
    if not runtime().limits.allow(address, bucket, limit):
        return JSONResponse({"detail": "Try again in a minute."}, status_code=429)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


dist = Path("web/dist")
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    @app.get("/dispatch")
    async def index() -> FileResponse:
        return FileResponse(dist / "index.html")

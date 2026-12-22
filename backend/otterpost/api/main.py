import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Error
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from pydantic import Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from otterpost.adapters.intake import Conflict
from otterpost.adapters.postgres import Connection, MissingCase
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.planner import OttoPlanner, open_planner
from otterpost.api import auth, cases, events, hooks
from otterpost.runtime.worker import Pool, Workers


class Settings(AgentSettings):
    partner_url: str = "http://partner:8001"
    courier_webhook_secret: SecretStr | None = Field(default=None, min_length=32)
    courier_workspace_id: UUID = UUID("10000000-0000-4000-8000-000000000001")
    database_url: SecretStr = Field(default_factory=lambda: SecretStr(""), min_length=1)
    app_env: Literal["local"] = "local"
    app_role: Literal["all"] = "all"
    sms_provider: Literal["simulated"] = "simulated"
    live_sms_enabled: bool = False
    clock_mode: Literal["simulated"] = "simulated"
    demo_controls: bool = False


class Runtime:
    def __init__(
        self, settings: Settings, pool: Pool, planner: OttoPlanner, partner: httpx.AsyncClient
    ):
        if settings.live_sms_enabled or not settings.demo_controls:
            raise ValueError("This build requires local demo controls and simulated SMS.")
        self.pool = pool
        self.courier_webhook_secret = settings.courier_webhook_secret
        self.courier_workspace_id = settings.courier_workspace_id
        self.trace_url = planner.traces.url
        self.workers = Workers(pool, planner, planner.traces.receipt, partner)
        self.model_provider = settings.model_provider
        self.limits = auth.Limits()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    dsn = settings.database_url.get_secret_value()
    async with (
        AsyncConnectionPool[Connection](
            dsn, open=False, min_size=1, max_size=4, timeout=2, kwargs={"row_factory": dict_row}
        ) as pool,
        open_planner(dsn, settings, pool) as planner,
        httpx.AsyncClient(base_url=settings.partner_url, timeout=2, trust_env=False) as partner,
    ):
        runtime = Runtime(settings, pool, planner, partner)
        app.state.runtime = runtime
        async with asyncio.TaskGroup() as workers:
            workers.create_task(runtime.workers.run())
            try:
                yield
            finally:
                runtime.workers.stop.set()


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
    if not row or row["version"] != 7 or not service.workers.ready():
        raise HTTPException(503, "Simulator is not ready")
    return {"ready": True}


app.include_router(auth.router)
app.include_router(cases.router)
app.include_router(events.router)
app.include_router(hooks.router)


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
    if not request.url.path.startswith(("/api/", "/hooks/")):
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

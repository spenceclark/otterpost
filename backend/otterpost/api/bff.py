"""OtterPost application server. No planner, graph, worker or inference configuration."""

import asyncio
import hashlib
import json
import os
import secrets
from collections import defaultdict, deque
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from otterpost.api import investigations
from otterpost.api.delegation import reconcile_loop, relay_loop, router
from otterpost.api.portal import queue_item, rate, snapshot
from otterpost.api.vendor import Vendor, reference_path
from otterpost.hosting import database, hosted, secret, select_runtime_schema, validate_hosted

COOKIE = "otterpost_session"
ROOT = Path("/app/wwwroot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_hosted()
    if hosted() and (
        os.environ["VENDOR_URL"] != "http://backend:8080"
        or os.environ["WORKER_URL"] != "http://otto:8000"
    ):
        raise ValueError("Invalid private endpoints")
    state = app.state
    state.principal = os.environ["SERVICE_ID"]
    state.enabled = os.getenv("OTTO_ENABLED") == "true"
    if investigations.ENABLED and (hosted() or not state.enabled):
        raise ValueError("Local investigations require Otto")
    state.investigation_gate = asyncio.Lock()
    state.available = False
    state.retrying = frozenset()
    state.relay_beat = 0.0
    state.last_delivery = None
    state.polls = {}
    async with (
        AsyncConnectionPool[AsyncConnection[DictRow]](
            database("APPLICATION_DSN", "portal_app"),
            open=False,
            kwargs={"row_factory": dict_row},
            configure=select_runtime_schema,
        ) as pool,
        httpx.AsyncClient(base_url=os.environ["VENDOR_URL"], trust_env=False, timeout=12) as vendor,
        httpx.AsyncClient(base_url=os.environ["WORKER_URL"], trust_env=False, timeout=4) as worker,
    ):
        state.pool = pool
        state.vendor = vendor
        state.worker = worker
        vendor_token = secret("VENDOR_TOKEN", "/keys/vendor")
        signing = secret("SUBSCRIPTION_SECRET", "/keys/signing")
        worker = secret("WORKER_TOKEN", "/worker/service")
        events = secret("EVENT_TOKEN", "/worker/events")
        if len({vendor_token, signing, worker, events}) != 4:
            raise ValueError("Overlapping service credentials")
        state.service = Vendor(vendor, vendor_token)
        state.signing = signing.encode()
        state.worker_auth = "Bearer " + worker
        state.event_headers = {"Authorization": "Bearer " + events}
        tasks = (
            [asyncio.create_task(loop(state)) for loop in (relay_loop, reconcile_loop)]
            if state.enabled
            else []
        )
        if investigations.ENABLED:
            tasks.append(asyncio.create_task(investigations.loop(state)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/openapi.json")
app.include_router(router)

# Per-client limits on the browser origin. Agent and carrier traffic are separate.
next_sweep = 0.0
limits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def request_limit(bucket: str) -> int:
    # Disposable suites share one client IP across database resets.
    project = os.getenv("COMPOSE_PROJECT_NAME", "")
    if (
        not hosted()
        and os.getenv("OTTERPOST_E2E") == "1"
        and project.startswith("otterpost_")
        and project.endswith("_check")
    ):
        return {"login": 120, "POST": 360}.get(bucket, 2400)
    return {"login": 20, "POST": 60}.get(bucket, 400)


@app.middleware("http")
async def limit(request: Request, call_next):
    if hosted():
        if request.url.path.startswith("/internal/") and request.headers.get("host") != "bff:8000":
            return Response(status_code=404)
        if request.url.path.startswith(("/api/demo/", "/hooks/twilio/", "/openapi.json")):
            return Response(status_code=404)
    if request.url.path.startswith("/api/") and request.client:
        bucket = "login" if request.url.path == "/api/session/login" else request.method
        now = monotonic()
        global next_sweep
        if now >= next_sweep:
            for key in list(limits):
                if not limits[key] or limits[key][-1] < now - 60:
                    del limits[key]
            next_sweep = now + 60
        times = limits[(request.client.host, bucket)]
        while times and times[0] < now - 60:
            times.popleft()
        if len(times) >= request_limit(bucket):
            return JSONResponse({"detail": "Please wait before retrying."}, 429)
        times.append(now)
    if investigations.ENABLED and request.method == "POST" and request.url.path.startswith("/api/"):
        async with app.state.investigation_gate:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/assets", StaticFiles(directory=ROOT / "assets", check_dir=False))


@app.get("/")
@app.get("/phone")
@app.get("/dispatch")
async def index():
    return FileResponse(ROOT / "index.html")


@app.get("/health/live")
async def live():
    return {"live": True}


@app.get("/health/ready")
async def ready():
    async with app.state.pool.connection() as db:
        if not await (await db.execute("SELECT 1 FROM migrations WHERE version=3")).fetchone():
            raise HTTPException(503)
    if not (await app.state.vendor.get("/health/ready")).is_success:
        raise HTTPException(503)
    state = app.state
    async with state.pool.connection() as db:
        row = await (
            await db.execute("""SELECT extract(epoch FROM now()-min(received_at))::int AS age
                                      FROM relay WHERE delivered_at IS NULL""")
        ).fetchone()
    now = monotonic()
    return {
        "ready": True,
        "automation": "disabled"
        if not state.enabled
        else "healthy"
        if state.available and now - state.relay_beat < 10
        else "degraded",
        "relay_age_s": round(now - state.relay_beat, 1) if state.relay_beat else None,
        "last_delivery_age_s": round(now - state.last_delivery, 1) if state.last_delivery else None,
        "oldest_pending_s": row["age"] if row else None,
    }


@app.exception_handler(httpx.HTTPError)
async def unavailable(request: Request, exc: httpx.HTTPError):
    return JSONResponse(
        {"detail": "Parcel service unavailable. Refresh to check the outcome."}, 503
    )


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def csrf(token: str) -> str:
    return digest("csrf:" + token).hex()


async def session(request: Request, role: str | None = None) -> tuple[Vendor, dict[str, Any]]:
    token = request.cookies.get(COOKIE, "")
    async with app.state.pool.connection() as db:
        user = await (
            await db.execute(
                "SELECT * FROM sessions WHERE token_hash=%s AND expires_at>now()", (digest(token),)
            )
        ).fetchone()
    if not user:
        raise HTTPException(401, "Sign in first.")
    if (role and user["role"] != role) or (
        request.method == "POST"
        and not secrets.compare_digest(request.headers.get("x-csrf-token", ""), csrf(token))
    ):
        raise HTTPException(403, "Access denied.")
    return Vendor(app.state.vendor, user["bearer"]), user


async def describe(client: Vendor, token: str):
    info = await client.request("/api/v1/identity")
    actor = info["actor"]
    return {
        "model_provider": os.getenv("MODEL_PROVIDER", "scripted"),
        "demo_controls": os.getenv("DEMO_CONTROLS") == "true",
        "display_name": actor["name"],
        "role": actor["role"],
        "csrf": csrf(token),
        "references": info["references"],
        "sms_mode": info["sms_mode"],
    }


@app.post("/api/session/login")
async def login(request: Request, response: Response, body: dict[str, Any]):
    if request.headers.get("X-OtterPost-Login") != "local":
        raise HTTPException(403)
    identity = await Vendor(app.state.vendor, "").request("/api/v1/tokens", body)
    token = secrets.token_hex(32)
    result = await describe(Vendor(app.state.vendor, identity["token"]), token)
    async with app.state.pool.connection() as db:
        await db.execute(
            "DELETE FROM sessions WHERE expires_at<=now() OR token_hash=%s",
            (digest(request.cookies.get(COOKIE, "")),),
        )
        await db.execute(
            """INSERT INTO sessions VALUES(%s,%s,%s,%s,%s,now()+interval '8 hours')""",
            (
                digest(token),
                identity["token"],
                identity["id"],
                identity["workspace_id"],
                identity["role"],
            ),
        )
    response.set_cookie(
        COOKIE,
        token,
        max_age=28800,
        httponly=True,
        samesite="strict",
        secure=hosted() or request.url.scheme == "https",
    )
    return result


@app.get("/api/session")
async def who(request: Request):
    client, _ = await session(request)
    return await describe(client, request.cookies[COOKIE])


@app.post("/api/session/logout")
async def logout(request: Request):
    client, user = await session(request)
    async with app.state.pool.connection() as db:
        await db.execute("DELETE FROM sessions WHERE token_hash=%s", (user["token_hash"],))
    with suppress(HTTPException, httpx.HTTPError):
        await client.request("/api/v1/tokens/current", method="DELETE")
    response = Response(status_code=204)
    response.delete_cookie(COOKIE)
    return response


@app.get("/api/me/parcels/{reference}")
async def customer(request: Request, reference: str):
    client, user = await session(request, "customer")
    p = await snapshot(app.state, client, reference, False)
    await investigations.attach(app.state, p, user["workspace_id"], False)
    return p


@app.get("/api/dispatch/parcels/{reference}")
async def staff(request: Request, reference: str):
    client, _ = await session(request, "operator")
    return await snapshot(app.state, client, reference, True)


@app.get("/api/dispatch/queue")
async def queue(request: Request):
    client, _ = await session(request, "operator")
    refs = (await client.request("/api/v1/identity"))["references"]
    paused = (await client.request("/api/v1/services/" + app.state.principal))["suspended"]
    parcels = await asyncio.gather(
        *(snapshot(app.state, client, r, True, queue_paused=paused) for r in refs)
    )
    priority = ["overdue", "review", "failed", "due_soon", "paused", "open", "resolved"]
    return sorted(
        map(queue_item, parcels),
        key=lambda i: (priority.index(i["state"]), i["deadline"] or "z", i["reference"]),
    )


@app.get("/api/dispatch/parcels/{reference}/traces/{trace}")
async def link(request: Request, reference: str, trace: UUID):
    p = await staff(request, reference)
    if not any(str(entry.get("trace_id")) == str(trace) for entry in p["timeline"]):
        raise HTTPException(404)
    origin = os.environ["TRACE_ORIGIN"]
    if origin not in ("https://eu.smith.langchain.com", "https://smith.langchain.com"):
        raise HTTPException(503)
    ids = (p["case_id"], trace)
    async with app.state.pool.connection() as db:
        cached = await (
            await db.execute("SELECT trace_url FROM activity WHERE case_id=%s AND trace_id=%s", ids)
        ).fetchone()
    url = cached["trace_url"] if cached else None
    # History and saved private URLs survive a worker outage. Only the worker
    # can ask LangSmith for its project-specific deep link on first use.
    if not url and app.state.available:
        with suppress(httpx.HTTPError, ValueError):
            link = await app.state.worker.get(f"/traces/{trace}", headers=app.state.event_headers)
            candidate = link.raise_for_status().text
            if (
                candidate.startswith(origin + "/")
                and urlsplit(candidate).netloc == urlsplit(origin).netloc
            ):
                async with app.state.pool.connection() as db:
                    await db.execute(
                        "UPDATE activity SET trace_url=%s WHERE case_id=%s AND trace_id=%s",
                        (candidate, *ids),
                    )
                url = candidate
    if not url or not url.startswith(origin + "/"):
        url = f"{origin}/runs/{trace}"
    return RedirectResponse(url, headers={"Referrer-Policy": "no-referrer"})


def validate(data: dict[str, Any], fields: str):
    if set(data) - set(fields.split()):
        raise HTTPException(422, "Unexpected fields.")
    try:
        UUID(data["request_id"])
    except KeyError, ValueError, TypeError, AttributeError:
        raise HTTPException(422, "Invalid request ID.") from None


@app.post("/api/me/parcels/{reference}/messages", status_code=202)
async def message(request: Request, reference: str, body: dict[str, Any]):
    client, _ = await session(request, "customer")
    validate(body, "request_id body")
    return await client.submit(reference, dict(body, action="customer.message"))


@app.post("/api/dispatch/parcels/{reference}/notes")
async def note(request: Request, reference: str, body: dict[str, Any]):
    client, _ = await session(request, "operator")
    validate(
        body,
        "request_id body scope subject visibility evidence_id verified supersedes expires_at expected_version",
    )
    return await client.submit(reference, dict(body, action="note"))


@app.post("/api/me/parcels/{reference}/commands")
async def customer_command(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request, "customer")
    validate(body, "request_id action expected_version body")
    if body.get("action") not in ("subscribe", "cancel", "sms_reply", "sms_stop", "sms_select"):
        raise HTTPException(403)
    if investigations.ENABLED and body["action"] in ("subscribe", "cancel"):
        async with app.state.pool.connection() as db:
            if await investigations.lookup(db, user["workspace_id"], reference):
                raise HTTPException(409, "Use the current investigation offer.")
    return await client.submit(reference, body)


@app.post("/api/investigations/{reference}")
async def investigation(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request)
    validate(
        body,
        "request_id expected_version action revision operation id task_revision depot summary private verified start end review claims channel cover question",
    )
    return await investigations.command(app.state, client, user, reference, body)


@app.post("/api/demo/parcels/{reference}/commands")
async def simulate(request: Request, reference: str, body: dict[str, Any]):
    client, _ = await session(request, "operator")
    validate(body, "request_id action expected_version local")
    reference_path(reference)
    if os.getenv("DEMO_CONTROLS") != "true":
        raise HTTPException(404)
    kind = body.get("action")
    if kind in ("clock", "clock_delivery") and investigations.ENABLED:
        try:
            target = investigations.local_time(body.pop("local"))
        except KeyError, ValueError, TypeError:
            raise HTTPException(422, "Choose an unambiguous London time.") from None
        body.update(
            action="advance_and_deliver" if kind == "clock_delivery" else "advance",
            due_at=target.replace("+00:00", "Z"),
        )
        result = await client.request("/fixtures/" + reference, body)
        await snapshot(app.state, client, reference, True)
        return result
    if kind in (
        "expire",
        "morning_review",
        "next_poll",
        "before_restart",
        "advance",
        "past_check",
        "deliver",
    ):
        p = (await client.facts(reference)).parcel
        clock = datetime.fromisoformat(p["clock_at"])
        if kind == "expire":
            target = clock + timedelta(minutes=31)
        elif kind == "next_poll":
            target = datetime.fromtimestamp((int(clock.timestamp()) // 300 + 1) * 300, UTC)
        elif kind == "morning_review":
            local = clock.astimezone(ZoneInfo("Europe/London"))
            target = (local + timedelta(days=int(local.hour >= 8))).replace(
                hour=8, minute=0, second=0, microsecond=0
            )
        else:
            if not p["due_at"]:
                raise HTTPException(409)
            target = datetime.fromisoformat(p["due_at"]) + timedelta(
                minutes={"before_restart": -10, "past_check": 1, "deliver": -1}.get(kind, 0)
            )
        body.update(
            action="advance_and_deliver" if kind == "deliver" else "advance",
            due_at=target.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        )
    elif kind not in ("depot_failed", "depot_delivered", "partner_delivered", "replay"):
        raise HTTPException(403)
    result = await client.request("/fixtures/" + reference, body)
    if investigations.ENABLED:
        await snapshot(app.state, client, reference, True)
    return result


@app.post("/api/v1/cases/{reference}/actions")
async def action(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request, "operator")
    kind = body.get("action")
    if investigations.ENABLED and kind in ("schedule", "send", "cancel"):
        async with app.state.pool.connection() as db:
            if await investigations.lookup(db, user["workspace_id"], reference):
                raise HTTPException(409, "Use the investigation controls.")
    if kind == "feedback":
        validate(body, "request_id action expected_version body decision_sequence rating")
        return await rate(app.state, client, reference, user, body)
    validate(
        body,
        "request_id action expected_version body due_at evidence_id slot approval_id generation selected_status courier_reference",
    )
    if kind in ("pause", "resume", "handback"):
        if not app.state.enabled:
            raise HTTPException(409, "Otto is disabled.")
        body.update(
            principal=app.state.principal,
            action={"pause": "suspend", "handback": "assign"}.get(kind, kind),
        )
    elif kind in ("suspend", "assign", "note"):
        raise HTTPException(403)
    result = await client.submit(reference, body)
    if kind == "takeover":
        case_id = (await client.facts(reference)).case_id
        async with app.state.pool.connection() as db:
            await db.execute(
                """UPDATE activity SET resolved_at=now()
              WHERE workspace_id=%s AND case_id=%s AND failed AND resolved_at IS NULL""",
                (user["workspace_id"], case_id),
            )
    return result


async def changes(client: Vendor, token: str, after: int):
    # Only tabs with the same authenticated session and cursor share a read.
    key = (digest(token), after)
    polls = app.state.polls
    if key not in polls:
        task = asyncio.create_task(client.request(f"/api/v1/changes?after={after}"))
        polls[key] = task
        task.add_done_callback(
            lambda _: asyncio.get_running_loop().call_later(0.30, polls.pop, key, None)
        )
    return await asyncio.shield(polls[key])


@app.get("/api/events")
async def stream(request: Request):
    client, user = await session(request)

    async def frames():
        last = request.headers.get("last-event-id", "")
        cursor = int(last) if last.isdecimal() and len(last) < 19 else -1
        active = (app.state.available, app.state.retrying)
        while True:
            try:
                await session(request)
                after = cursor % (1 << 32) if cursor >= 0 else -1
                change = await changes(client, request.cookies[COOKIE], after)
            except httpx.HTTPError:
                return
            except HTTPException as error:
                if error.status_code != 401:
                    return
                yield "event: expired\ndata: {}\n\n"
                return
            head, rows = change["head"], change["rows"]
            local = 0
            if user["role"] == "operator":
                async with app.state.pool.connection() as db:
                    local = (
                        await (
                            await db.execute(
                                "SELECT coalesce(max(position),0) AS head FROM activity WHERE workspace_id=%s",
                                (user["workspace_id"],),
                            )
                        ).fetchone()
                    )["head"]
            if investigations.ENABLED:
                async with app.state.pool.connection() as db:
                    row = await (
                        await db.execute(
                            """SELECT coalesce(sum(revision),0)::bigint AS head FROM investigations
                          WHERE workspace_id=%s AND (%s OR customer_id=%s)""",
                            (user["workspace_id"], user["role"] == "operator", user["account_id"]),
                        )
                    ).fetchone()
                    local += row["head"]
            prefix = local << 32
            if (
                after < 0
                or head - after != len(rows)
                or cursor >> 32 != local
                or active != (app.state.available, app.state.retrying)
            ):
                cursor = prefix + head
                active = (app.state.available, app.state.retrying)
                yield f"id: {cursor}\nevent: snapshot\ndata: {{}}\n\n"
            else:
                for row in rows:
                    cursor = prefix + row["position"]
                    kind = "timeline" if row["sequence"] else "clock"
                    yield f"id: {cursor}\nevent: {kind}\ndata: {json.dumps(row)}\n\n"
            await asyncio.sleep(0.35)

    return StreamingResponse(
        frames(), media_type="text/event-stream", headers={"Cache-Control": "no-store"}
    )


@app.post("/hooks/courier")
@app.post("/hooks/twilio/inbound")
@app.post("/hooks/twilio/status/{notification_id}")
async def callback(request: Request):
    # Do not discard parts of the signed URL or collapse duplicate headers.
    if request.url.path.startswith("/hooks/twilio/") and (
        request.url.query or len(request.headers.getlist("x-twilio-signature")) != 1
    ):
        raise HTTPException(403)
    headers = {
        k.replace("x-otterpost-", "x-courier-"): v
        for k, v in request.headers.items()
        if k
        in ("x-otterpost-timestamp", "x-otterpost-signature", "x-twilio-signature", "content-type")
    }
    result = await app.state.vendor.post(
        request.url.path, content=await request.body(), headers=headers
    )
    return Response(
        result.content, result.status_code, media_type=result.headers.get("content-type")
    )

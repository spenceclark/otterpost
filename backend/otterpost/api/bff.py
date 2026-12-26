"""The portals' server. Sessions, Dispatch and customer commands, and the case runtime."""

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
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.twilio import OPT_OUT, from_environment
from otterpost.api import cases, knowledge, review, texts
from otterpost.api.intake import router
from otterpost.api.portal import healthy, queue_item, snapshot
from otterpost.api.vendor import Vendor, reference_path
from otterpost.domain.case import Refused, moment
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
    # Portal writes, turns and deadlines take turns. Thinking happens outside the gate.
    state.gate = asyncio.Lock()
    state.available = False
    state.beat = 0.0
    state.clock = None
    # When Logistics stopped answering, and the same once that has lasted long enough to count.
    state.lost = state.outage = None
    state.paused = False
    state.sms_mode = "simulated"
    state.polls = {}
    state.phone = from_environment()
    state.stopped = False
    if state.phone and not state.enabled:
        raise ValueError("Real texts need Otto enabled")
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
        events = secret("EVENT_TOKEN", "/worker/events")
        if len({vendor_token, signing, events}) != 3:
            raise ValueError("Overlapping service credentials")
        state.service = Vendor(vendor, vendor_token)
        state.signing = signing.encode()
        state.event_headers = {"Authorization": "Bearer " + events}
        if state.phone:
            async with pool.connection() as db:
                state.stopped = await texts.stopped(db, state.phone)
        tasks = [asyncio.create_task(cases.loop(state))] if state.enabled else []
        if state.phone:
            tasks.append(asyncio.create_task(texts.loop(state)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/openapi.json")
app.include_router(router)
app.include_router(texts.router)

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
    changes_cases = request.url.path.startswith("/api/") and "/session" not in request.url.path
    if request.method == "POST" and changes_cases:
        async with app.state.gate:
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
    state = app.state
    async with state.pool.connection() as db:
        if not await (await db.execute("SELECT 1 FROM migrations WHERE version=11")).fetchone():
            raise HTTPException(503)
    # Restarting this application can't bring Logistics back, and it has promises to keep meanwhile.
    if not state.outage and not (await state.vendor.get("/health/ready")).is_success:
        raise HTTPException(503)
    return {
        "ready": True,
        "logistics": "unreachable" if state.outage else "healthy",
        "automation": "disabled"
        if not state.enabled
        else "healthy"
        if healthy(state)
        else "degraded",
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


async def identify(client: Vendor, user: dict[str, Any] | None) -> dict[str, Any]:
    if app.state.outage and user and user["role"] == "customer":
        rows = await cases.known(app.state, user)
        if rows:
            return {
                "actor": {"name": rows[0]["customer_name"], "role": "customer"},
                "references": [r["reference"] for r in rows],
                "sms_mode": app.state.sms_mode,
            }
    info = await client.request("/api/v1/identity")
    app.state.sms_mode = info["sms_mode"]
    return info


async def describe(client: Vendor, token: str, user: dict[str, Any] | None = None):
    info = await identify(client, user)
    actor = info["actor"]
    return {
        "model_provider": os.getenv("MODEL_PROVIDER", "scripted"),
        "demo_controls": os.getenv("DEMO_CONTROLS") == "true",
        "display_name": actor["name"],
        "role": actor["role"],
        "csrf": csrf(token),
        "references": info["references"],
        "sms_mode": app.state.phone.mode if app.state.phone else info["sms_mode"],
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
    client, user = await session(request)
    return await describe(client, request.cookies[COOKIE], user)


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
    return await snapshot(app.state, client, reference, user)


@app.get("/api/dispatch/parcels/{reference}")
async def staff(request: Request, reference: str):
    client, user = await session(request, "operator")
    return await snapshot(app.state, client, reference, user)


@app.get("/api/dispatch/queue")
async def queue(request: Request):
    client, user = await session(request, "operator")
    refs = (await client.request("/api/v1/identity"))["references"]
    paused = (await client.request("/api/v1/services/" + app.state.principal))["suspended"]
    parcels = await asyncio.gather(
        *(snapshot(app.state, client, r, user, queue_paused=paused) for r in refs)
    )
    priority = ["overdue", "review", "failed", "due_soon", "paused", "open", "resolved"]
    return sorted(
        map(queue_item, parcels),
        key=lambda i: (priority.index(i["state"]), i["deadline"] or "z", i["reference"]),
    )


@app.get("/api/dispatch/parcels/{reference}/turns")
async def turns(request: Request, reference: str):
    """Every step Otto took, for people. Dispatch only."""
    client, user = await session(request, "operator")
    await client.request(reference_path(reference))
    rows = await cases.turns(app.state, user["workspace_id"], reference)
    if knowledge.enabled():
        said = await knowledge.words(app.state, user)
        for row in rows:
            numbers = row["trace"].get("knowledge", {}).get("given", [])
            row["facts"] = [{"number": n, "fact": said.get(n)} for n in numbers]
    return rows


def knows() -> None:
    if not app.state.enabled or not knowledge.enabled():
        raise HTTPException(404)


@app.get("/api/dispatch/knowledge")
async def facts(request: Request):
    _, user = await session(request, "operator")
    knows()
    book = await knowledge.listing(app.state, user)
    return {**book, "review": await review.history(app.state, user)}


@app.post("/api/dispatch/knowledge")
async def fact(request: Request, body: dict[str, Any]):
    client, user = await session(request, "operator")
    knows()
    validate(body, "request_id operation number depot fact source reference answer check_at")
    # Logistics decides whether this account may still act, and whose name goes on the decision.
    name = (await client.request("/api/v1/identity"))["actor"]["name"]
    return await knowledge.command(app.state, user, body, name)


@app.post("/api/demo/review", status_code=202)
async def review_now(request: Request, body: dict[str, Any]):
    """Ask for tonight's review now. The loop runs it, because this request holds the gate."""
    client, user = await session(request, "operator")
    knows()
    validate(body, "request_id")
    if os.getenv("DEMO_CONTROLS") != "true":
        raise HTTPException(404)
    name = (await client.request("/api/v1/identity"))["actor"]["name"]
    return await review.ask(app.state, user, body["request_id"], name)


async def refresh(client: Vendor, user: dict[str, Any], references: list[str]) -> None:
    """Read cases back after a change Logistics would otherwise hide from Otto."""
    if app.state.enabled:
        for reference in references:
            await snapshot(app.state, client, reference, user)


def validate(data: dict[str, Any], fields: str):
    if set(data) - set(fields.split()):
        raise HTTPException(422, "Unexpected fields.")
    try:
        UUID(data["request_id"])
    except KeyError, ValueError, TypeError, AttributeError:
        raise HTTPException(422, "Invalid request ID.") from None


def held(p: dict[str, Any]) -> bool:
    """Whether this application takes the customer's message itself.

    Logistics closes the conversation at delivery, and can't take anything during an outage.
    """
    closed = p["delivered_at"] and not p["dispute_open"]
    return bool(app.state.enabled and (closed or app.state.outage))


@app.post("/api/me/parcels/{reference}/messages", status_code=202)
async def message(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request, "customer")
    validate(body, "request_id body")
    p = await snapshot(app.state, client, reference, user)
    if held(p):
        return await cases.message(app.state, user, reference, body)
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
    p = await snapshot(app.state, client, reference, user)
    if app.state.phone and body["action"].startswith("sms_"):
        return await texts.press(app.state, user, reference, body["action"])
    if app.state.enabled:
        if body["action"] in ("subscribe", "cancel"):
            raise HTTPException(409, "Use the follow-ups on this page.")
        if body["action"] == "sms_reply" and held(p):
            if p["sms_opted_out"]:
                raise HTTPException(409, "Texts are off.")
            if str(body.get("body", "")).strip().upper() in OPT_OUT:
                body = {
                    "request_id": body["request_id"],
                    "action": "sms_stop",
                    "expected_version": p["control_version"],
                }
            else:
                return await cases.message(app.state, user, reference, body, "sms")
    result = await client.submit(reference, body)
    # An opt-out covers every parcel, including delivered ones Otto can no longer read.
    await refresh(client, user, (await client.request("/api/v1/identity"))["references"])
    return result


@app.post("/api/cases/{reference}")
async def case_command(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request)
    validate(
        body,
        "request_id revision operation id request_revision title details reason channel body keeps "
        "check_at depot summary private verified start end review at_depot just_this_case",
    )
    await snapshot(app.state, client, reference, user)
    return await cases.command(app.state, client, user, reference, body)


@app.post("/api/demo/parcels/{reference}/commands")
async def simulate(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request, "operator")
    validate(body, "request_id action expected_version local")
    reference_path(reference)
    if os.getenv("DEMO_CONTROLS") != "true":
        raise HTTPException(404)
    kind = body.get("action")
    if kind in ("clock", "clock_delivery"):
        try:
            target = datetime.fromisoformat(moment(body.pop("local")))
        except KeyError, Refused:
            raise HTTPException(422, "Choose an unambiguous London time.") from None
        body.update(
            action="advance_and_deliver" if kind == "clock_delivery" else "advance",
            due_at=target.isoformat().replace("+00:00", "Z"),
        )
    elif kind in (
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
    # The clock is shared, so every parcel's deadlines may have moved.
    await refresh(client, user, (await client.request("/api/v1/identity"))["references"])
    return result


@app.post("/api/v1/cases/{reference}/actions")
async def action(request: Request, reference: str, body: dict[str, Any]):
    client, user = await session(request, "operator")
    kind = body.get("action")
    if kind in ("schedule", "send", "cancel") and app.state.enabled:
        raise HTTPException(409, "Otto keeps this case's follow-ups. Reply or take ownership.")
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
    if kind == "handback":
        await cases.briefed(app.state, user, reference, str(body.get("body") or ""))
    refs = [reference]
    if kind in ("pause", "resume"):
        refs = (await client.request("/api/v1/identity"))["references"]
    await refresh(client, user, refs)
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
        active = (app.state.available, app.state.outage)
        while True:
            try:
                await session(request)
                after = cursor % (1 << 32) if cursor >= 0 else -1
                # In an outage only this application's own changes can be reported.
                change = (
                    {"head": max(after, 0), "rows": []}
                    if app.state.outage
                    else await changes(client, request.cookies[COOKIE], after)
                )
            except httpx.HTTPError:
                return
            except HTTPException as error:
                if error.status_code != 401:
                    return
                yield "event: expired\ndata: {}\n\n"
                return
            head, rows = change["head"], change["rows"]
            async with app.state.pool.connection() as db:
                row = await (
                    await db.execute(
                        """SELECT (coalesce(sum(revision),0) + CASE WHEN %(staff)s THEN
                        (SELECT coalesce(sum(f.revision),0) FROM business_facts f
                          WHERE f.workspace_id=%(workspace)s) +
                        (SELECT coalesce(sum(r.revision),0) FROM review_runs r
                          WHERE r.workspace_id=%(workspace)s) ELSE 0 END)::bigint AS head
                      FROM otto_cases WHERE workspace_id=%(workspace)s
                      AND (%(staff)s OR customer_id=%(me)s)""",
                        {
                            "workspace": user["workspace_id"],
                            "staff": user["role"] == "operator",
                            "me": user["account_id"],
                        },
                    )
                ).fetchone()
            local = row["head"]
            prefix = local << 32
            if (
                after < 0
                or head - after != len(rows)
                or cursor >> 32 != local
                or active != (app.state.available, app.state.outage)
            ):
                cursor = prefix + head
                active = (app.state.available, app.state.outage)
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
async def callback(request: Request):
    headers = {
        k.replace("x-otterpost-", "x-courier-"): v
        for k, v in request.headers.items()
        if k in ("x-otterpost-timestamp", "x-otterpost-signature", "content-type")
    }
    result = await app.state.vendor.post(
        request.url.path, content=await request.body(), headers=headers
    )
    return Response(
        result.content, result.status_code, media_type=result.headers.get("content-type")
    )

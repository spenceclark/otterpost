import asyncio
import secrets
from hashlib import sha256
from time import monotonic
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from psycopg_pool import AsyncConnectionPool
from pydantic import Field, SecretStr

from otterpost.adapters.postgres import Connection, references
from otterpost.domain.contracts import Contract, Principal

router = APIRouter(prefix="/api/session")
hasher = PasswordHasher()
COOKIE = "otterpost_session"
SESSION_SECONDS = 8 * 3600


class Limits:
    """Single-process demo limits, independent of simulated time."""

    def __init__(self) -> None:
        self.counts: dict[tuple[str, str], int] = {}
        self.reset_at = monotonic() + 60

    def allow(self, address: str, bucket: str, limit: int) -> bool:
        now = monotonic()
        if now >= self.reset_at:
            self.counts.clear()
            self.reset_at = now + 60
        key = (address, bucket)
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key] <= limit


class Credentials(Contract):
    username: str = Field(min_length=1, max_length=60)
    password: SecretStr = Field(min_length=1, max_length=256)


class Session(Contract):
    model_provider: Literal["scripted", "openrouter"]
    display_name: str
    role: Literal["customer", "operator"]
    csrf: str
    references: list[str]


def pool(request: Request) -> AsyncConnectionPool[Connection]:
    return request.app.state.runtime.pool


def token_hash(token: str) -> bytes:
    return sha256(token.encode()).digest()


def csrf(token: str) -> str:
    return sha256(b"csrf:" + token.encode()).hexdigest()


async def identify(request: Request) -> Principal:
    token = request.cookies.get(COOKIE, "")
    if not token:
        raise HTTPException(401, "Sign in first.")
    async with pool(request).connection() as db:
        result = await db.execute(
            """SELECT a.workspace_id, a.id AS account_id, a.display_name, a.role
               FROM otterpost.web_sessions s JOIN otterpost.accounts a
                 ON (s.workspace_id, s.account_id) = (a.workspace_id, a.id)
               WHERE s.token_hash = %s AND s.expires_at > now()""",
            (token_hash(token),),
        )
        row = await result.fetchone()
    if not row:
        raise HTTPException(401, "Sign in first.")
    if request.method == "POST" and not secrets.compare_digest(
        request.headers.get("x-csrf-token", "").encode(), csrf(token).encode()
    ):
        raise HTTPException(403, "Invalid session token.")
    return Principal(**row)


async def describe(request: Request, actor: Principal, token: str) -> Session:
    async with pool(request).connection() as db:
        return Session(
            model_provider=request.app.state.runtime.model_provider,
            display_name=actor.display_name,
            role=actor.role,
            csrf=csrf(token),
            references=await references(db, actor),
        )


@router.post("/login")
async def login(request: Request, response: Response, credentials: Credentials) -> Session:
    # Cross-origin forms cannot supply this header. CORS is disabled.
    if request.headers.get("x-otterpost-login") != "local":
        raise HTTPException(403, "Use the local sign-in form.")
    async with pool(request).connection() as db:
        # Verify one hash even for an unknown username. Only exact matches can sign in.
        result = await db.execute(
            """SELECT workspace_id, id AS account_id, display_name, role, password_hash,
                      username = %s AS matched
               FROM otterpost.accounts
               ORDER BY matched DESC LIMIT 1""",
            (credentials.username,),
        )
        row = await result.fetchone()
    if not row:
        raise HTTPException(503, "Missing local accounts.")
    try:
        await asyncio.to_thread(
            hasher.verify, row.pop("password_hash"), credentials.password.get_secret_value()
        )
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid username or password.") from None
    if not row.pop("matched"):
        raise HTTPException(401, "Invalid username or password.")
    actor = Principal(**row)
    token = secrets.token_urlsafe(32)
    async with pool(request).connection() as db:
        await db.execute(
            "DELETE FROM otterpost.web_sessions WHERE expires_at <= now() OR token_hash = %s",
            (token_hash(request.cookies.get(COOKIE, "")),),
        )
        await db.execute(
            """INSERT INTO otterpost.web_sessions (workspace_id, account_id, token_hash, expires_at)
               VALUES (%s, %s, %s, now() + %s * interval '1 second')""",
            (actor.workspace_id, actor.account_id, token_hash(token), SESSION_SECONDS),
        )
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        max_age=SESSION_SECONDS,
    )
    return await describe(request, actor, token)


@router.get("")
async def session(request: Request) -> Session:
    return await describe(request, await identify(request), request.cookies[COOKIE])


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response) -> None:
    await identify(request)
    async with pool(request).connection() as db:
        await db.execute(
            "DELETE FROM otterpost.web_sessions WHERE token_hash = %s",
            (token_hash(request.cookies[COOKIE]),),
        )
    response.delete_cookie(COOKIE)

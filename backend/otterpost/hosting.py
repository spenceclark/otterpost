"""Fail closed for the hosted profile. Local Compose uses scoped file mounts."""

import os
import tempfile
from pathlib import Path

from psycopg import AsyncConnection
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import DictRow


def hosted() -> bool:
    mode = os.getenv("APP_ENV", "local")
    if mode not in {"local", "hosted"}:
        raise ValueError("Invalid application environment")
    return mode == "hosted"


def secret(key: str, path: str | None = None) -> str:
    value = Path(path).read_text().strip() if path and not hosted() else os.environ[key]
    if len(value) < 32 or value != value.strip():
        raise ValueError(f"Missing or invalid {key}")
    return value


def database(key: str, role: str) -> str:
    raw = os.environ[key]
    if not hosted():
        return raw
    params = conninfo_to_dict(raw)
    if (
        not params.get("host")
        or params.get("port", "5432") != "5432"
        or str(params.get("user", "")).partition(".")[0] != role
        or params.get("sslmode") != "verify-full"
        or "options" in params
    ):
        raise ValueError(f"Require verified TLS and the assigned role for {key}")
    with tempfile.NamedTemporaryFile(mode="w", delete=False) as cert:
        cert.write(os.environ["DB_CA_PEM"])
    os.environ["PGSSLROOTCERT"] = cert.name
    return make_conninfo(raw, sslrootcert=cert.name)


async def select_runtime_schema(db: AsyncConnection[DictRow]) -> None:
    # The session pooler may reuse a backend from before ALTER ROLE was applied.
    # Only these runtime logins can select a schema here.
    async with db.transaction():
        row = await (await db.execute("SELECT current_user AS login")).fetchone()
        if not row:
            raise ValueError("Missing runtime identity")
        match row["login"]:
            case "portal_app":
                await db.execute("SET search_path TO application")
            case "otto_app":
                await db.execute("SET search_path TO otto")
            case _:
                raise ValueError("Unexpected runtime identity")


def validate_hosted() -> None:
    if hosted() and (
        os.getenv("DEMO_CONTROLS") != "false"
        or os.getenv("LIVE_SMS_ENABLED") != "false"
        or os.getenv("MODEL_PROVIDER") != "scripted"
        or os.getenv("LANGSMITH_TRACING") != "false"
        or os.getenv("OTTO_ENABLED") != "true"
    ):
        raise ValueError("Unsafe hosted staging configuration")

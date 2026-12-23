"""Pre-deploy job. The migration login and checkpoint owner never serve traffic."""

import asyncio
import os
import subprocess
from pathlib import Path

from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import VerifyMismatchError
from otterpost.agent.langchain.checkpoints import setup
from otterpost.hosting import database, secret
from psycopg.conninfo import conninfo_to_dict


def main() -> None:
    env = os.environ
    if env.get("APP_ENV") != "hosted" or env["PGPORT"] != "5432" or not env["PGHOST"]:
        raise ValueError("Expected a hosted Postgres endpoint on port 5432")
    if env["SUBSCRIBER_URL"] != "http://bff:8000/internal/notifications":
        raise ValueError("Unexpected subscriber")
    if secret("VENDOR_TOKEN") == secret("SUBSCRIPTION_SECRET"):
        raise ValueError("Separate subscription and API credentials required")
    hashes = {env[key] for key in ("ALEX_HASH", "SAM_HASH", "DISPATCH_HASH")}
    if len(hashes) != 3 or not all(h.startswith("$argon2id$") and len(h) >= 80 for h in hashes):
        raise ValueError("Provide independent Argon2id hashes for the staging accounts")
    for hashed in hashes:
        params = extract_parameters(hashed)
        if params.type != Type.ID or params.memory_cost < 65536 or params.time_cost < 3:
            raise ValueError("Use staging Argon2id parameters")
        for public in ("blue-gate", "river-bank", "mill-lane"):
            try:
                PasswordHasher().verify(hashed, public)
            except VerifyMismatchError:
                continue
            raise ValueError("Public demo passwords are forbidden")
    env["OTTO_DSN"] = database("OTTO_DSN", "otto_setup")
    checkpoint = conninfo_to_dict(env["OTTO_DSN"])
    if (
        checkpoint.get("host") != env["PGHOST"]
        or checkpoint.get("dbname") != env["PGDATABASE"]
        or not env["PGUSER"]
        or not env["PGPASSWORD"]
    ):
        raise ValueError("Expected matching migration and checkpoint databases")
    env["PGSSLMODE"] = "verify-full"
    # Avoid psql echoing SQL with secret substitutions on a failed migration.
    result = subprocess.run(
        [
            "psql",
            "-X",
            "--no-password",
            "--quiet",
            "-f",
            str(Path(__file__).with_name("bootstrap.sql")),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        import re

        line = re.search(rb"psql:([/a-zA-Z0-9_.-]+:\d+):", result.stderr)
        location = line[1].decode() if line else "connection or setup"
        raise RuntimeError(f"Staging migration failed at {location}")
    asyncio.run(setup())


if __name__ == "__main__":
    main()

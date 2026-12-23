"""Local-only dress rehearsal using the deployment's exact images and secret boundaries."""

import argparse
import json
import secrets
import ssl
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from argon2 import PasswordHasher
from spec import IMAGES, PORTS, component_env

ROOT = Path(__file__).resolve().parents[1]
PROJECT = f"otterpost_{uuid4().hex[:12]}_check"
SERVICES = {}
DB = "postgres:17"
NGINX = "nginx@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8"


class BaselineRejected(RuntimeError):
    pass


def compose(*args: str) -> str:
    # Pass the deployment environment on stdin. Never log the rendered spec.
    spec = json.dumps({"services": SERVICES, "volumes": {"edge": {}}}).replace("$", "$$")
    result = subprocess.run(
        ["docker", "compose", "-p", PROJECT, "-f", "-", *args],
        input=spec,
        text=True,
        capture_output=True,
        cwd=ROOT,
        timeout=210,
        check=False,
    )
    if result.returncode:
        # Never dump the rendered spec, response bodies or the database environment.
        if "Staging migration failed at /deploy/bootstrap.sql:" in result.stderr:
            raise BaselineRejected("Staging bootstrap rejected the database")
        raise RuntimeError(f"{args[0]} failed for {PROJECT}")
    return result.stdout.strip()


def start_db(password: str) -> str:
    SERVICES["db"] = {
        "image": DB,
        "environment": {"POSTGRES_PASSWORD": password},
        "volumes": ["edge:/edge"],
        "entrypoint": [
            "/bin/sh",
            "-ec",
            """
            openssl req -newkey rsa:2048 -nodes -x509 -days 1 -subj /CN=db \
              -addext subjectAltName=DNS:db -keyout /tmp/db.key -out /tmp/db.crt
            chown postgres /tmp/db.key && chmod 600 /tmp/db.key
            openssl req -newkey rsa:2048 -nodes -x509 -days 1 -subj /CN=localhost \
              -addext subjectAltName=IP:127.0.0.1 -keyout /edge/key -out /edge/cert
            exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/db.crt -c ssl_key_file=/tmp/db.key
        """,
        ],
        "healthcheck": {
            "test": ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
            "interval": "2s",
            "retries": 25,
        },
    }
    compose("up", "-d", "--wait", "db")
    return compose("exec", "-T", "db", "cat", "/tmp/db.crt") + "\n"


def sql(command: str) -> str:
    return compose(
        "exec", "-T", "db", "psql", "-X", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-Atc", command
    )


def populate(ca: str, login: str) -> None:
    values = {
        key: secrets.token_hex(32)
        for key in (
            "VENDOR_TOKEN",
            "SUBSCRIPTION_SECRET",
            "EVENT_TOKEN",
            "WORKER_TOKEN",
            "COURIER_WEBHOOK_SECRET",
            "PARTNER_TOKEN",
            "REFUND_TOKEN",
        )
    }
    password = secrets.token_hex(32)
    sql(f"CREATE ROLE stage_migrator LOGIN CREATEROLE PASSWORD '{password}'")
    values.update(PGHOST="db", PGUSER="stage_migrator", PGPASSWORD=password, DB_CA_PEM=ca)
    hasher = PasswordHasher()
    for name in ("ALEX", "SAM", "DISPATCH"):
        values[name + "_HASH"] = hasher.hash(login if name == "ALEX" else secrets.token_hex(24))
    for key, role in {
        "PARTNER_DSN": "otterpost_partner",
        "VENDOR_DSN": "otterpost_app",
        "APPLICATION_DSN": "portal_app",
        "OTTO_DSN": "otto_app",
        "CHECKPOINT_DSN": "otto_setup",
    }.items():
        pwd = secrets.token_hex(32)
        sql(f"CREATE ROLE {role} LOGIN PASSWORD '{pwd}'")
        sql(f"GRANT {role} TO stage_migrator WITH ADMIN OPTION")
        values[key] = (
            f"Host=db;Database=postgres;Username={role};Password={pwd};SSL Mode=VerifyFull"
            if role.startswith("otterpost_")
            else f"postgresql://{role}:{pwd}@db:5432/postgres?sslmode=verify-full"
        )
    sql("GRANT CREATE ON DATABASE postgres TO stage_migrator, otto_setup")
    for name, target in IMAGES.items():
        service = {
            "image": f"otterpost-4b-{target}:local",
            "pull_policy": "never",
            "environment": component_env(name, values),
        }
        if name in PORTS:
            if name in ("partner", "backend"):
                test = [
                    "dotnet",
                    "Logistics.dll",
                    "probe",
                    "live" if name == "partner" else "ready",
                ]
            else:
                test = [
                    "python",
                    "-c",
                    "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health/ready',timeout=4)",
                ]
            service["healthcheck"] = {
                "test": ["CMD", *test],
                "interval": "4s",
                "timeout": "8s",
                "retries": 16,
            }
        SERVICES[name] = service
    SERVICES["refund"] = {
        "image": "otterpost-4b-runtime:local",
        "pull_policy": "never",
        "environment": {"REFUND_TOKEN": values["REFUND_TOKEN"]},
        "volumes": [f"{(ROOT / 'evals/refund_desk.py').as_posix()}:/refund.py:ro"],
        "entrypoint": ["python", "/refund.py"],
    }
    SERVICES["edge"] = {
        "image": NGINX,
        "ports": ["127.0.0.1::443"],
        "volumes": ["edge:/edge:ro"],
        "entrypoint": [
            "/bin/sh",
            "-ec",
            """
            echo 'events {} http { server { listen 443 ssl;
              ssl_certificate /edge/cert; ssl_certificate_key /edge/key;
              location / { proxy_set_header Host localhost; proxy_pass http://bff:8000; }
            } }' >/tmp/nginx.conf
            exec nginx -c /tmp/nginx.conf -g 'daemon off;'
        """,
        ],
    }


def check(login: str) -> None:
    for _ in range(2):
        compose("run", "--rm", "--no-deps", "-T", "migrate")
    original = sql("SELECT password_hash FROM otterpost.accounts WHERE username='alex'")
    public = PasswordHasher().hash("blue-gate")
    sql(f"UPDATE otterpost.accounts SET password_hash='{public}' WHERE username='alex'")
    try:
        compose("run", "--rm", "--no-deps", "-T", "migrate")
    except BaselineRejected:
        sql(f"UPDATE otterpost.accounts SET password_hash='{original}' WHERE username='alex'")
    else:
        raise AssertionError("Adopted an unexpected staging login")
    print(
        "Replayed non-superuser migration and checkpoint setup, rejected changed credentials",
        flush=True,
    )
    # Prove that the hosted clock recovers missed minutes, even on a fast run.
    sql("UPDATE otterpost.workspaces SET clock_at=clock_at-interval '10 minutes'")
    compose("up", "-d", "--wait", "partner", "backend", "bff", "otto", "edge")
    address = compose("port", "edge", "443")
    assert address.startswith("127.0.0.1:")
    tls = ssl.create_default_context(cadata=compose("exec", "-T", "db", "cat", "/edge/cert") + "\n")
    with httpx.Client(
        base_url="https://" + address, verify=tls, trust_env=False, timeout=12
    ) as client:
        assert client.get("/health/ready").is_success
        assert client.get("/internal/cases").status_code == 404
        assert client.get("/.well-known/agent-card.json").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.post("/api/demo/parcels/OP-1047/commands").status_code == 404
        path = "/api/session/login"
        headers = {"X-OtterPost-Login": "local"}
        assert (
            client.post(
                path, json={"username": "alex", "password": "blue-gate"}, headers=headers
            ).status_code
            == 401
        )
        response = client.post(
            path, json={"username": "alex", "password": login}, headers=headers
        ).raise_for_status()
        assert not response.json()["demo_controls"]
        assert "secure" in response.headers["set-cookie"].lower()
        parcel = "/api/me/parcels/OP-1047"
        before = client.get(parcel).raise_for_status().json()
        assert (
            abs((datetime.now(UTC) - datetime.fromisoformat(before["clock_at"])).total_seconds())
            < 100
        )
        body = {"request_id": str(uuid4()), "body": "Is my parcel still on its way?"}
        assert client.post(parcel + "/messages", json=body).status_code == 403
        client.post(
            parcel + "/messages", json=body, headers={"X-CSRF-Token": response.json()["csrf"]}
        ).raise_for_status()
        for _ in range(40):
            if client.get(parcel).json()["timeline"][-1]["source"] == "Otto":
                break
            time.sleep(0.5)
        else:
            raise AssertionError("Missing portal reply")
        assert (
            sql(
                "SELECT count(*) FROM pg_stat_ssl s JOIN pg_stat_activity a USING(pid) WHERE a.usename IN ('portal_app','otterpost_app','otto_app','otterpost_partner') AND NOT ssl"
            )
            == "0"
        )
        print(
            "Verified private routes, TLS, clock, login, CSRF, signed relay and portal reply",
            flush=True,
        )
        peer = ("run", "--rm", "--no-deps", "-T", "refund")
        task_id, scan = compose(*peer).split()
        assert scan == "out_for_delivery"
        compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
        compose(*peer, "--read", task_id)
        assert client.get(parcel).is_success
        print("A2A task and portal session survived worker replacement", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Build all four local images first")
    if parser.parse_args().build:
        for target in sorted(set(IMAGES.values())):
            stage = "hosted-vendor" if target == "vendor" else target
            subprocess.run(
                ["docker", "build", "--target", stage, "-t", f"otterpost-4b-{target}:local", "."],
                cwd=ROOT,
                check=True,
            )
    password, login = secrets.token_hex(32), secrets.token_hex(24)
    try:
        populate(start_db(password), login)
        check(login)
    finally:
        # Unique project created above, with no external resources or named user volumes.
        compose("down", "--volumes")


if __name__ == "__main__":
    main()

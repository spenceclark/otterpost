"""Unsafe staging configurations must fail before a service starts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from otterpost.hosting import database, secret, validate_hosted


@pytest.fixture
def staging(monkeypatch):
    for key, value in {
        "APP_ENV": "hosted",
        "MODEL_PROVIDER": "scripted",
        "LANGSMITH_TRACING": "false",
        "LIVE_SMS_ENABLED": "false",
        "DEMO_CONTROLS": "false",
        "OTTO_ENABLED": "true",
    }.items():
        monkeypatch.setenv(key, value)
    validate_hosted()
    return monkeypatch


@pytest.mark.parametrize(
    "key,value",
    [
        ("APP_ENV", "stagin"),
        ("MODEL_PROVIDER", "openrouter"),
        ("LANGSMITH_TRACING", "true"),
        ("LIVE_SMS_ENABLED", "true"),
        ("DEMO_CONTROLS", "true"),
        ("OTTO_ENABLED", "false"),
    ],
)
def test_staging_rejects_unsafe_combinations(staging, key, value):
    staging.setenv(key, value)
    with pytest.raises(ValueError):
        validate_hosted()


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://otto_app@db/postgres",
        "postgresql://otto_app@db/postgres?sslmode=require",
        "postgresql://otto_app@db:6543/postgres?sslmode=verify-full",
        "postgresql://postgres@db/postgres?sslmode=verify-full",
        "postgresql://otto_app@db/postgres?sslmode=verify-full&options=foo",
    ],
)
def test_rejects_unsafe_database_options(staging, dsn):
    staging.setenv("OTTO_DSN", dsn)
    with pytest.raises(ValueError):
        database("OTTO_DSN", "otto_app")


def test_hosted_secrets_never_fall_back_to_local_files(staging, tmp_path):
    path = tmp_path / "token"
    path.write_text("x" * 64)
    staging.delenv("REFUND_TOKEN", raising=False)
    with pytest.raises(KeyError):
        secret("REFUND_TOKEN", str(path))
    staging.setenv("REFUND_TOKEN", "short")
    with pytest.raises(ValueError):
        secret("REFUND_TOKEN", str(path))
    staging.setenv("REFUND_TOKEN", "y" * 64)
    assert secret("REFUND_TOKEN", str(path)) == "y" * 64


def test_example_spec_exposes_only_bff_and_keeps_credentials_scoped(staging):
    staging.setenv("REFUND_TOKEN", "never-copy-user-environment")
    script = Path(__file__).resolve().parents[2] / "deploy" / "spec.py"
    rendered = subprocess.check_output([sys.executable, str(script), "--example"], text=True)
    assert "never-copy-user-environment" not in rendered
    spec = json.loads(rendered)
    (route,) = spec["ingress"]["rules"]
    assert route["component"]["name"] == "bff"
    (job,) = spec["jobs"]
    assert job["kind"] == "PRE_DEPLOY"
    services = {service["name"]: service for service in spec["services"]}
    assert set(services) == {"backend", "bff", "otto", "partner"}
    for name, service in services.items():
        assert ("http_port" in service) == (name == "bff")
        assert ("internal_ports" in service) == (name != "bff")
        assert service["instance_count"] == 1
    recipients: dict[str, set[str]] = {}
    for component in [job, *services.values()]:
        assert "digest" in component["image"] and "tag" not in component["image"]
        for item in component["envs"]:
            assert item["scope"] == "RUN_TIME"
            if item["value"].startswith("placeholder-"):
                assert item["type"] == "SECRET"
                recipients.setdefault(item["value"][12:], set()).add(component["name"])
    assert recipients["PGPASSWORD"] == recipients["CHECKPOINT_DSN"] == {"migrate"}
    assert recipients["VENDOR_TOKEN"] == {"bff", "migrate"}
    assert recipients["VENDOR_DSN"] == {"backend"}
    assert recipients["PARTNER_DSN"] == {"partner"}
    assert recipients["APPLICATION_DSN"] == {"bff"}
    assert recipients["REFUND_TOKEN"] == recipients["OTTO_DSN"] == {"otto"}

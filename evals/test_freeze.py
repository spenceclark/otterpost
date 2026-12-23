"""Check both integration profiles against the same release and effective DDL."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from recording import compose, sql

ROOT = Path(__file__).resolve().parents[1]
RELEASE = json.loads((ROOT / "docs/vendor-release.json").read_text())


def test_release_inputs():
    for name, expected in RELEASE["sha256_lf"].items():
        assert (
            hashlib.sha256((ROOT / name).read_text(encoding="utf8").encode()).hexdigest()
            == expected
        ), name
    assert {path.name for path in (ROOT / "platform").glob("*.cs")} == {
        Path(name).name for name in RELEASE["sha256_lf"] if name.endswith(".cs")
    }


@pytest.mark.skipif(os.getenv("OTTERPOST_E2E") != "1", reason="Requires a local release stack")
def test_release_contract():
    assert sql("SELECT max(version) FROM otterpost.migrations") == "12"
    expected = json.loads((ROOT / "docs/vendor-12-openapi.json").read_text())
    live = compose(
        "exec",
        "-T",
        "bff",
        "python",
        "-c",
        "import httpx;print(httpx.get('http://backend:8080/openapi.json').raise_for_status().text)",
    )
    assert json.loads(live) == expected
    ddl = compose(
        "exec",
        "-T",
        "db",
        "pg_dump",
        "-U",
        "otterpost",
        "-s",
        "-n",
        "otterpost",
        "--no-owner",
        "--no-privileges",
    )
    ddl = ddl[ddl.index("CREATE SCHEMA") :].split("\\unrestrict")[0]
    ddl = "\n".join(line for line in ddl.splitlines() if not line.startswith("--"))
    expected_sql = (ROOT / "db/vendor/schema.sql").read_text().split("\n", 1)[1].strip()
    assert re.sub(r"\n{3,}", "\n\n", ddl).strip() == expected_sql
    # Local registry-free reproductions may use a newer SDK. Pin both runs to
    # the same image and optionally enforce the original machine's exact DLL.
    original = os.getenv("OTTERPOST_ORIGINAL_RELEASE") == "1"
    if original or "compose.frozen.yaml" in os.getenv("COMPOSE_FILE", ""):

        def inspect(target: str, field: str) -> str:
            return subprocess.check_output(
                ["docker", "inspect", "--format", "{{." + field + "}}", target],
                text=True,
                timeout=15,
            ).strip()

        image = inspect(RELEASE["tag"], "Id")
        assert all(
            inspect(compose("ps", "-q", role), "Image") == image for role in ("backend", "partner")
        )
        if original:
            assert image == RELEASE["local_image_id"]
    if original:
        assert (
            compose("exec", "-T", "backend", "sha256sum", "/app/Logistics.dll").split()[0]
            == RELEASE["dll_sha256"]
        )

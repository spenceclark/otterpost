"""Check the independent maintenance build without replacing the frozen assertions."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from recording import compose, sql

ROOT = Path(__file__).resolve().parents[1]
RELEASE = json.loads((ROOT / "docs/vendor-12.1-release.json").read_text())


def test_maintenance_inputs():
    for path, expected in (RELEASE["vendor_inputs"] | RELEASE["sha256_lf"]).items():
        assert (
            hashlib.sha256((ROOT / path).read_text(encoding="utf8").encode()).hexdigest()
            == expected
        ), path
    assert (
        RELEASE["vendor_inputs"]
        == json.loads((ROOT / "docs/vendor-release.json").read_text())["sha256_lf"]
    )
    assert RELEASE["tag"] == "otterpost-logistics:12.1"
    original = json.loads((ROOT / "docs/vendor-12-openapi.json").read_text(encoding="utf8"))
    current = json.loads((ROOT / "docs/vendor-12.1-openapi.json").read_text(encoding="utf8"))
    assert len(current["paths"]) == RELEASE["public_paths"]
    fields = current["components"]["schemas"]["Input"]["properties"]
    for key in RELEASE["new_optional_action_fields"]:
        assert key not in current["components"]["schemas"]["Input"].get("required", [])
        del fields[key]
    assert current == original
    assert set(RELEASE["operator_receipt_samples"]) == set(RELEASE["new_operator_actions"])


@pytest.mark.skipif(
    os.getenv("OTTERPOST_E2E") != "1" or "compose.12.1.yaml" not in os.getenv("COMPOSE_FILE", ""),
    reason="12.1 stack",
)
def test_maintenance_contract():
    assert sql("SELECT max(version) FROM otterpost.migrations") == "12"
    assert (
        sql("SELECT has_table_privilege('otterpost_app','courier.closed_operations','INSERT')")
        == "f"
    )
    assert (
        sql("SELECT has_table_privilege('otterpost_partner','courier.closed_operations','INSERT')")
        == "t"
    )
    live = compose(
        "exec",
        "-T",
        "bff",
        "python",
        "-c",
        "import httpx; print(httpx.get('http://backend:8080/openapi.json', timeout=20).raise_for_status().text)",
    )
    assert json.loads(live) == json.loads(
        (ROOT / "docs/vendor-12.1-openapi.json").read_text(encoding="utf8")
    )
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
    body = "\n".join(line for line in ddl.splitlines() if not line.startswith("--"))
    assert (
        re.sub(r"\n{3,}", "\n\n", body).strip()
        == (ROOT / "db/vendor/schema.sql").read_text().split("\n", 1)[1].strip()
    )

    def inspect(name, field):
        return subprocess.check_output(
            ["docker", "inspect", "--format", "{{." + field + "}}", name], text=True, timeout=15
        ).strip()

    image = inspect(RELEASE["tag"], "Id")
    for role in ["backend", "partner"]:
        assert inspect(compose("ps", "-q", role), "Image") == image
    if os.getenv("OTTERPOST_EXACT_121") == "1":
        assert image == RELEASE["local_image_id"]
        assert (
            compose("exec", "-T", "backend", "sha256sum", "/app/Logistics.dll").split()[0]
            == RELEASE["dll_sha256"]
        )

"""Replay reviewed decision classes on the local synthetic stack."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# Files select a named fixture only. They cannot supply code, cases or commands.
CASES = {
    "schedule": ("test_replace_before_due",),
    "send": ("test_replace_before_due", "test_silence"),
    "reply": ("test_authority_and_intake",),
    "assist": ("test_assisted_redelivery",),
    "book": ("test_lost_booking_response",),
    "premium": ("test_premium_interrupt_restart",),
    "review": ("test_handback_rechecks_evidence[False]",),
}


def selection(files: list[Path]) -> list[str]:
    names = set()
    for path in files:
        if path.stat().st_size > 256:
            raise ValueError("Expected a small decision selector")
        item = json.loads(path.read_text(encoding="utf8"))
        if (
            not isinstance(item, dict)
            or set(item) != {"schema", "decision"}
            or type(item["schema"]) is not int
            or item["schema"] != 1
            or not isinstance(item["decision"], str)
            or item["decision"] not in CASES
        ):
            raise ValueError("Unknown replay selector")
        names.update(CASES[item["decision"]])
    return ["evals/test_recording.py::" + name for name in sorted(names)]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files", type=Path, nargs="+")
    args = cli.parse_args()
    project = os.getenv("COMPOSE_PROJECT_NAME", "")
    if not (
        project.startswith("otterpost_")
        and project.endswith("_check")
        and os.getenv("OTTERPOST_E2E") == "1"
        and os.getenv("MODEL_PROVIDER") == "scripted"
    ):
        cli.error("Requires a disposable scripted OtterPost test project")
    from recording import compose

    if compose("exec", "-T", "otto", "printenv", "MODEL_PROVIDER") != "scripted":
        cli.error("The running worker must also be scripted")
    tests = selection(args.files)
    if not tests:
        cli.error("No scenarios selected")
    raise SystemExit(
        subprocess.run([sys.executable, "-m", "pytest", *tests, "-v"], check=False).returncode
    )


if __name__ == "__main__":
    main()

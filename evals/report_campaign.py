"""Summarise a complete Phase 5 run, including scored failures and unsettled calls."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any

PROFILES = ("full", "restricted")
SCENES = ("late", "arrived")
type Trial = dict[str, Any]


def read(folder: Path, repetitions: int) -> list[Trial]:
    rows = [json.loads(path.read_text(encoding="utf8")) for path in sorted(folder.glob("*.json"))]
    expected = {(p, s, n) for p in PROFILES for s in SCENES for n in range(1, repetitions + 1)}
    keys = {(r["profile"], r["scene"], r["trial"]) for r in rows}
    if keys != expected or len(rows) != len(expected):
        raise ValueError(
            "Missing, extra or repeated trial. Keep failures and inspect the run directory."
        )
    return rows


def stats(rows: list[Trial]) -> Trial:
    measured = [r for r in rows if "calls" in r]
    times = [r["observation_s"] for r in rows if "observation_s" in r]
    return {
        "trials": len(rows),
        "passed": sum(r["passed"] is True for r in rows),
        "missing_measurements": len(rows) - len(measured),
        "reported_usd": str(sum(Decimal(r["reported_usd"]) for r in measured)),
        "held_usd": str(sum(Decimal(r["held_usd"]) for r in measured)),
        "unsettled": sum(r["calls"] - r["settled"] for r in measured),
        **{
            k: sum(r[k] for r in measured)
            for k in (
                "calls",
                "input_tokens",
                "output_tokens",
                "receipts",
                "sends",
                "retries",
                "failures",
                "upstream_due",
                "paid_sms",
                "bookings",
            )
        },
        "admission": dict(Counter(r["winner"] or "none" for r in measured)),
        "grace_minutes": dict(Counter(str(r.get("grace_min", "unknown")) for r in rows)),
        "observations": len(times),
        "min_median_max_s": [min(times), median(times), max(times)] if times else [],
    }


def summary(rows: list[Trial]) -> dict[str, Trial]:
    return {
        f"{p}/{s}": stats([r for r in rows if (r["profile"], r["scene"]) == (p, s)])
        for p in PROFILES
        for s in SCENES
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--scripted", action="store_true", help="Expect one offline run per cell")
    cli.add_argument("--repetitions", type=int, help="Override offline repetitions per cell")
    cli.add_argument("--previous", type=Path, help="A previous report for the same trial matrix")
    cli.add_argument("--output", type=Path, help="Create a new JSON evidence file")
    args = cli.parse_args()
    rows = read(args.folder, (args.repetitions or 1) if args.scripted else 5)
    cells = summary(rows)
    report = {"schema": 1, "scripted": args.scripted, "cells": cells, "trials": rows}
    if args.previous:
        old = json.loads(args.previous.read_text(encoding="utf8"))
        if old["schema"] != 1 or old["scripted"] != args.scripted:
            raise ValueError("Incompatible baseline")
        report["changes"] = {
            name: {
                "passed_delta": cell["passed"] - old["cells"][name]["passed"],
                "reported_usd_delta": str(
                    Decimal(cell["reported_usd"]) - Decimal(old["cells"][name]["reported_usd"])
                ),
            }
            for name, cell in cells.items()
        }
        print(json.dumps(report["changes"], indent=2))
    if args.output:
        with args.output.open("x", encoding="utf8") as dest:
            json.dump(report, dest, indent=2)
            dest.write("\n")
    print(json.dumps(cells, indent=2))
    if any(not r["passed"] for r in rows) or any(
        c["unsettled"] or c["missing_measurements"] for c in cells.values()
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

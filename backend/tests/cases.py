"""Build a case the way the portal does: from Logistics readings and customer messages."""

from datetime import timedelta
from typing import Any

from otterpost.domain import events
from otterpost.domain.case import dt, initial, replay

NOW = "2026-12-21T16:00:00+00:00"
CUSTOMER = "Jo Bloggs"


class Case:
    def __init__(
        self,
        memory: dict[str, Any] | None = None,
        knowledge: dict[str, Any] | None = None,
        **changes: Any,
    ):
        self.parcel: dict[str, Any] = {
            "reference": "OP-1",
            "clock_at": NOW,
            "eta": "2026-12-21T18:00:00+00:00",
            "scan_at": "2026-12-21T09:00:00+00:00",
            "scan_status": "out_for_delivery",
            "tracking_uncertain": False,
            "fresh": True,
            "sms_mode": "simulated",
            "sms_opted_out": False,
            "control_version": 1,
            "dispute_open": False,
            "delivered_at": None,
            "task_kind": None,
            "task_status": None,
            "booking_status": None,
            "timeline": [],
            **changes,
        }
        self.facts: dict[str, Any] = {"can_assist": False, "finding": None, "slots": []}
        self.owner = "otto"
        self.s = initial()
        if memory is not None:
            self.s["memory"] = memory
        if knowledge is not None:
            self.s["knowledge"] = knowledge
        self.read()

    def read(self, **changes: Any) -> bool:
        self.parcel.update(changes)
        return events.observe(self.s, self.parcel, CUSTOMER, self.owner, dict(self.facts))

    def says(self, body: str, sms: bool = False) -> int:
        """The customer writes. Returns the id Otto sees on the message."""
        self.parcel["timeline"].append(
            {
                "sequence": len(self.parcel["timeline"]) + 1,
                "source": CUSTOMER + (" · SMS" if sms else ""),
                "body": body,
                "occurred_at": self.parcel["clock_at"],
            }
        )
        self.parcel["control_version"] += 1
        self.read()
        return self.s["history"][-1]["id"]

    def at(self, hhmm: str, day: int = 21) -> str:
        """December has no summer time, so London and UTC agree."""
        return f"2026-12-{day}T{hhmm}"

    def clock(self, hhmm: str, day: int = 21, stuck: bool = False) -> None:
        self.read(clock_at=self.at(hhmm, day) + ":00+00:00")
        events.tick(self.s, stuck)

    def does(self, *calls: tuple[str, dict[str, Any]]) -> None:
        replay(self.s, [{"name": n, "args": a} for n, a in calls])

    def texts(self) -> list[dict[str, Any]]:
        return [m for m in self.sent() if m["channel"] == "sms"]

    def sent(self) -> list[dict[str, Any]]:
        return [m for m in self.s["history"] if m["shared"] and not m.get("inbound")]

    def kinds(self) -> set[str]:
        return {r["kind"] for r in self.s["reasons"]}

    def desk(self, operation: str, actor: str = "robin", **fields: Any) -> None:
        r = next((r for r in self.s["requests"] if r["state"] == "active"), None)
        if r and operation not in ("message", "request", "correct"):
            fields = {"id": r["id"], "request_revision": r["revision"], **fields}
        events.staff_command(self.s, {"operation": operation, **fields}, actor, actor.title())


def follow_up(case: Case, check: str = "17:00", by: str = "17:30", **more: Any) -> dict[str, Any]:
    return {
        "about": "whether it has arrived",
        "check_at": case.at(check),
        "contact_by": case.at(by),
        "channel": "web",
        **more,
    }


def nothing_known() -> dict[str, Any]:
    """A customer Otto has never saved anything about, with memory switched on."""
    return {"last": 0, "removed": [], "items": []}


def approved(number: int, fact: str, **more: Any) -> dict[str, Any]:
    """A fact as the application loads it, with the parts that only Dispatch should see."""
    return {
        "number": number,
        "depot": "Croydon",
        "fact": fact,
        "source": "Croydon depot",
        "state": "approved",
        "confirmed": "2026-12-21T09:00:00+00:00",
        "check_at": "2027-01-18T09:00:00+00:00",
        "reference": "OP-SOURCE",
        "answer": 1,
        "written_by": "Robin",
        **more,
    }


def depot(*facts: dict[str, Any], name: str | None = "Croydon") -> dict[str, Any]:
    """What the application loads for a parcel that this depot handles."""
    return {"depot": name, "by": "Robin", "at": NOW, "facts": list(facts)}


def carried(memory: dict[str, Any]) -> dict[str, Any]:
    """What the application would load for this customer's next parcel."""
    items = [dict(i) for i in memory["items"] if i["state"] == "active"]
    return {"last": memory["last"], "removed": [], "items": items}


def next_parcel(case: Case, reference: str = "OP-2", **changes: Any) -> Case:
    """Another parcel for the same customer."""
    return Case(carried(case.s["memory"]), reference=reference, **changes)


def later(value: str, minutes: int) -> str:
    return (dt(value) + timedelta(minutes=minutes)).isoformat()

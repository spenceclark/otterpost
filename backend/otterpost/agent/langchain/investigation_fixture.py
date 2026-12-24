"""Offline UI fixture only. No customer language processing or implicit text consent.

Each stage is a synthetic state, including the availability inputs. Explicit acceptance
uses the web control. This provider never runs as a fallback for a live request.
"""

from datetime import timedelta

from otterpost.domain.investigations import LONDON, Data, current, dt, execute, inbound, latest


def simulate(s: Data) -> list[Data]:
    calls: list[Data] = []

    def stage(name, **args):
        execute(s, name, args)
        calls.append({"name": name, "args": args})

    p = current(s, "promises")
    t = current(s, "tasks")
    f = latest(s)
    cover = None
    finding = None
    authority = "none"
    backup = {}
    if "customer" in s["reasons"]:
        m = inbound(s)
        assert m
        if (
            m["channel"] == "web"
            and not p
            and not current(s, "offers")
            and dt(s["eta"]) > dt(s["now"])
        ):
            at = (dt(s["eta"]) + timedelta(minutes=30)).isoformat()
            stage(
                "offer_follow_up",
                kind="late",
                review=at,
                deadline=at,
                channel="sms" if s["can_sms"] else "web",
            )
            backup = {"holding": "[fixture: pending]"}
        elif m["channel"] == "sms" and s["sms"] and not p:
            if f and f.get("review") and dt(f["review"]) > dt(s["now"]):
                start = dt(f["review"])
                stage(
                    "record_constraint",
                    message=m["id"],
                    time=(start + timedelta(hours=4)).isoformat(),
                    relation="until",
                )
                stage(
                    "make_commitment",
                    kind="update",
                    review=start.isoformat(),
                    deadline=(start + timedelta(minutes=30)).isoformat(),
                    channel="sms",
                )
                authority = "proactive"
                backup = {"holding": "[fixture: pending]", "delivered": "[fixture: proof]"}
            elif t:
                stage(
                    "record_constraint",
                    message=m["id"],
                    time=(dt(s["now"]) + timedelta(minutes=30)).isoformat(),
                    relation="until",
                )
    elif f and not f.get("shared"):
        finding = f["id"]
        if p and p["kind"] in ("update", "watch"):
            cover = p["id"]
    elif p and p.get("checked") and p["kind"] == "late":
        if not t:
            stage("request_assistance", question="eta")
        cover = p["id"]
    else:
        if p and p.get("checked") and not t:
            stage("request_assistance", question="route")
        stage("record_no_action", reason="no_change")
    if not calls or calls[-1]["name"] != "record_no_action":
        stage(
            "compose_update",
            channel=s["channel"],
            body="[offline fixture]",
            covers=cover,
            finding=finding,
            **backup,
        )
    if calls[-1]["name"] == "compose_update":
        record = current(s, "promises") or current(s, "offers")
        reading: Data = {"effect": "none", "safe_backups": True}
        if f and finding and f.get("end"):
            for field, key in (("arrival", "start"), ("window_end", "end")):
                reading[field] = dt(f[key]).astimezone(LONDON).replace(tzinfo=None).isoformat()
        if record and backup:
            reading.update(
                effect="promise" if current(s, "promises") else "offer",
                kind=record["kind"],
                channel=record["channel"],
                deadline=dt(record["deadline"]).astimezone(LONDON).replace(tzinfo=None).isoformat(),
            )
        calls[-1]["reading"] = reading
    calls[-1]["review"] = {
        "approved": True,
        "authority": authority,
        "topics": [],
        "reason": "offline fixture",
    }
    return calls

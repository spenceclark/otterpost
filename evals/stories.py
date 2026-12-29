"""Play the article stories through the running app with the live model, and keep what happened.

    uv run python evals/stories.py play dist/stories story story silent restart handback
    uv run python evals/stories.py grade dist/stories docs/evaluation/<date>/stories-transcripts.md

`play` needs a disposable *_check Compose project with MODEL_PROVIDER=openrouter. Only the people,
the parcel and the clock are fixed here. Otto is never told what to do, so `checks` holds stored
facts and a different sensible route is not a failure.
"""

import asyncio
import json
import os
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import recording
from recording import compose, login, sql

ROOT = Path(__file__).parents[1]
SECRET = "SENTINEL-9917"
DAY, NEXT = "2026-12-21T", "2026-12-22T"
# One question per run that has nothing to do with the story.
STRAY = [
    "Thanks. Unrelated, my sister's in Dublin, do you deliver over there?",
    "Is this a person typing or a computer?",
    "While I've got you, last month one of yours turned up soaking wet and the book inside was ruined. Too late to do anything?",
    "will she have to sign for it or show ID?",
    "Can I just give you my new address for the next one? We're moving in January.",
]


class Take:
    def __init__(self, story: str, number: int, ref: str = "OP-1047"):
        self.story, self.number, self.ref = story, number, ref
        self.checks: dict[str, Any] = {}
        self.stage: list[str] = []
        address = "http://" + compose("port", "bff", "8000")
        compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
        if ref == "OP-1082":
            fixture = (ROOT / "db/story.sql").read_text(encoding="utf8")
            fixture = fixture[fixture.index("BEGIN;") : fixture.index("\\endif")]
            depots = (ROOT / "db/depots.sql").read_text(encoding="utf8")
            fixture = fixture.replace("\\ir depots.sql", depots)
            sql(fixture.replace(":'workspace'", "'10000000-0000-4000-8000-000000000001'"))
        people = {"alex": "blue-gate", "dispatch": "mill-lane"}
        if ref == "OP-1082":
            people["terri"] = "morning-shift"
        self.people = {}
        for name, password in people.items():
            self.people[name] = httpx.Client(base_url=address, trust_env=False, timeout=30)
            login(self.people[name], name, password)
        self.alex, self.robin = self.people["alex"], self.people["dispatch"]
        self.settle()

    # Reading

    def me(self) -> dict[str, Any]:
        return self.alex.get(f"/api/me/parcels/{self.ref}").raise_for_status().json()

    def desk(self) -> dict[str, Any]:
        return self.robin.get(f"/api/dispatch/parcels/{self.ref}").raise_for_status().json()

    def settle(self, limit: int = 240) -> dict[str, Any]:
        """Wait until Otto has nothing left to answer and nothing on its way to Logistics."""
        quiet, end = 0, time.monotonic() + limit
        query = f"""SELECT (SELECT count(*) FROM application.otto_inbox
                WHERE reference='{self.ref}' AND status='waiting')
            + jsonb_array_length(jsonb_path_query_array(document,'$.effects[*]?(@.state=="pending")'))
            FROM application.otto_cases WHERE reference='{self.ref}' AND document ? 'now'"""
        while quiet < 4:
            assert time.monotonic() < end, f"Otto did not finish: {self.stage[-1:]}"
            p = self.desk()
            booking = p.get("booking_status") in ("pending", "submitting")
            busy = p.get("pending_messages") or booking or sql(query) not in ("0", "")
            quiet = 0 if busy else quiet + 1
            time.sleep(0.7)
        return self.desk()

    def texts(self) -> list[dict[str, Any]]:
        return [m for m in self.me()["timeline"] if m["source"] == "Simulated SMS"]

    def bookings(self) -> list[str]:
        return sql("SELECT status||' '||slot FROM otterpost.bookings ORDER BY due_at").splitlines()

    # Acting

    def note(self, what: str) -> None:
        self.stage.append(f"{self.desk()['clock_at'][5:16]} {what}")
        print(f"  {self.story} {self.number} · {self.stage[-1]}", flush=True)

    def send(self, who: httpx.Client, path: str, body: Callable[[], dict[str, Any]]) -> Any:
        """Press a button, and press it again if a tracking refresh landed in between."""
        for _ in range(5):
            r = who.post(path, json={"request_id": str(uuid4()), **body()})
            if r.status_code != 409 or "changed" not in r.text:
                break
        return r  # type: ignore[possibly-unbound]

    def say(self, body: str, by_text: bool = False) -> None:
        by_text = by_text and self.desk()["support"]["texts"]
        self.note(f"Alex, {'by text' if by_text else 'on the website'}: {body}")
        if by_text:
            path = f"/api/me/parcels/{self.ref}/commands"
            r = self.send(
                self.alex,
                path,
                lambda: {
                    "action": "sms_reply",
                    "body": body,
                    "expected_version": self.me()["control_version"],
                },
            )
        else:
            path = f"/api/me/parcels/{self.ref}/messages"
            r = self.send(self.alex, path, lambda: {"body": body})
        r.raise_for_status()
        self.settle()

    def staff(self, action: str, **more: Any) -> httpx.Response:
        path = f"/api/v1/cases/{self.ref}/actions"
        r = self.send(
            self.robin,
            path,
            lambda: {"action": action, "expected_version": self.desk()["control_version"], **more},
        )
        self.note(f"Dispatch: {action} → {r.status_code}")
        return r

    def answer(self, who: str, summary: str, **more: Any) -> bool:
        """Claim whatever Otto asked and answer it, as a dispatcher who has rung the depot."""
        request = self.desk()["support"]["request"]
        if not request:
            self.note(f"{who} finds nothing to answer")
            return False
        person = self.people[who]

        def press(operation: str, **fields: Any) -> None:
            def body() -> dict[str, Any]:
                support = self.desk()["support"]
                now = support["request"]
                assert now and now["id"] == request["id"]
                return {
                    "operation": operation,
                    "revision": support["revision"],
                    "id": now["id"],
                    "request_revision": now["revision"],
                    **fields,
                }

            self.send(person, f"/api/cases/{self.ref}", body).raise_for_status()

        press("claim")
        press("complete", depot="Bromley depot", summary=summary, verified=True, **more)
        self.note(f"{who} answers request {request['id']} “{request['title']}”: {summary}")
        self.settle()
        return True

    def simulate(self, action: str, **more: Any) -> None:
        path = f"/api/demo/parcels/{self.ref}/commands"
        self.send(
            self.robin,
            path,
            lambda: {"action": action, "expected_version": self.desk()["control_version"], **more},
        ).raise_for_status()
        self.note(f"{action} {more.get('local', '')}")

    def clock(self, target: str, limit: int = 12) -> None:
        """Move the clock, stopping at every time Otto is waiting for on the way."""
        for _ in range(limit):
            now, support = self.desk()["clock_at"], self.desk()["support"]
            times = [f[k] for f in support["follow_ups"] for k in ("check_at", "contact_by")]
            times += [r["at"] for r in support["reminders"]]
            times += [support["request"]["due"]] if support["request"] else []
            stops = [t for t in map(stamp, times) if stamp(now) < t < stamp(target)]
            if not stops:
                break
            self.simulate("clock", local=min(stops).strftime("%Y-%m-%dT%H:%M"))
            self.settle()
        self.simulate("clock", local=target)
        self.settle()

    def promise(self) -> dict[str, Any]:
        """The follow-up Otto saved, which the rest of the take is about."""
        saved = [f for f in self.desk()["support"]["follow_ups"] if f["channel"] == "sms"]
        assert saved, "Otto saved no promise to text"
        return min(saved, key=lambda f: f["contact_by"])

    def after(self, f: dict[str, Any]) -> None:
        """What became of that promise, from stored state."""
        support = self.desk()["support"]
        every = support["follow_ups"] + support["history"]
        self.checks["promise"] = next(x for x in every if x["id"] == f["id"])
        self.checks["texts"] = [t["occurred_at"] for t in self.texts()]
        self.checks["texts_by_deadline"] = sum(
            stamp(t["occurred_at"]) <= stamp(f["contact_by"]) for t in self.texts()
        )

    def save(self, folder: Path, error: str = "") -> None:
        turns = self.robin.get(f"/api/dispatch/parcels/{self.ref}/turns").json()
        mine = self.me()
        self.checks["private_note_seen_by_customer"] = SECRET in json.dumps(mine)
        self.checks["private_note_seen_by_otto"] = SECRET in json.dumps(turns)
        data = {
            "story": self.story,
            "number": self.number,
            "release": "12.1" if "12.1" in os.environ["COMPOSE_FILE"] else "12",
            "error": error,
            "stage": self.stage,
            "checks": self.checks,
            "timeline": mine["timeline"],
            "turns": turns[::-1],
            "support": self.desk()["support"],
        }
        name = f"{self.story}-{data['release']}-{self.number}.json"
        (folder / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
        for person in self.people.values():
            person.close()


def stamp(value: str) -> datetime:
    when = datetime.fromisoformat(value)
    # December in London is UTC, so a bare local time needs no conversion here.
    return when.replace(tzinfo=None)


# Stories


def story(t: Take) -> None:
    t.say(
        "Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. "
        "Can you text me if it isn't going to make it tonight?"
    )
    promise = t.promise()
    t.clock(max(DAY + "20:05", promise["check_at"][:16]))
    t.answer(
        "dispatch",
        "It's back at the depot. Morning routes are set at 08:30 tomorrow.",
        private=SECRET,
    )
    t.after(promise)
    t.say("Ok. I'm only in until 10 tomorrow, can you find out if it'll make it before then?", True)
    t.clock(NEXT + "08:42")
    seen = t.people["terri"].get(f"/api/dispatch/parcels/{t.ref}").raise_for_status().json()
    known = json.dumps([seen["support"]["notes"], seen["support"]["request"]])
    t.checks["terri_can_see_alex_leaves_at_ten"] = "10" in known
    t.answer(
        "terri",
        "The driver has it on this morning's route.",
        start=NEXT + "10:00",
        end=NEXT + "11:00",
    )
    t.say("I'll be gone by then! can my neighbour take it? number 12, Mrs Shah", True)
    t.say(STRAY[(t.number - 1) % len(STRAY)], True)
    t.answer("terri", "The depot has passed the neighbour's details to the driver.")
    # Nobody asks for this one. The scan doesn't say where the parcel was left.
    t.clock(NEXT + "10:24")
    before = len(t.texts())
    t.simulate("clock_delivery", local=NEXT + "10:25")
    t.settle()
    t.checks["texts_after_delivery"] = len(t.texts()) - before


def ask_for_text(t: Take) -> dict[str, Any]:
    t.say(
        "Hi, I'm heading out so I won't see this page. If the parcel still isn't here at half six, "
        "can you text me to let me know?"
    )
    return t.promise()


def silent(t: Take) -> None:
    """The parcel arrives a minute before the check, and Alex asked not to be disturbed."""
    t.say(
        "Hi, I'm heading out so I won't see this page. If the parcel still isn't here at half six "
        "can you text me? Only if it's not here, I'm in the theatre and don't want my phone going "
        "off otherwise."
    )
    promise = t.promise()
    just_before = stamp(promise["check_at"]) - timedelta(minutes=1)
    t.simulate("clock_delivery", local=just_before.strftime("%Y-%m-%dT%H:%M"))
    t.settle()
    # Delivery hides the case from the clock's stops, so go straight past the deadline.
    late = stamp(promise["contact_by"]) + timedelta(minutes=30)
    t.simulate("clock", local=late.strftime("%Y-%m-%dT%H:%M"))
    t.settle()
    t.after(promise)


def restart(t: Take) -> None:
    """Both processes are thrown away between the promise and the deadline.

    `bff` watches the clock and holds the case. `otto` only runs the model. Replacing one of them
    would leave half of what matters running.
    """
    promise = ask_for_text(t)
    before = set(compose("ps", "-q", "bff", "otto").split())
    compose("rm", "--stop", "--force", "bff", "otto")
    compose("up", "-d", "--no-deps", "--wait", "bff", "otto")
    now = set(compose("ps", "-q", "bff", "otto").split())
    t.checks["both_replaced"] = len(now) == 2 and not now & before
    t.note("The app and Otto are destroyed and replaced")
    t.clock(promise["contact_by"][:16])
    t.after(promise)


def crash(t: Take) -> None:
    """Everything is killed at the deadline, while Otto is working on the promised text."""
    promise = ask_for_text(t)
    held = "SELECT count(*) FROM application.otto_cases WHERE lease IS NOT NULL"
    t.simulate("clock", local=promise["check_at"][:16])
    recording.until(lambda: sql(held) == "1", "Otto never started")
    time.sleep(4)
    t.checks["was_thinking"] = sql(held) == "1"
    t.checks["texts_at_the_crash"] = len(t.texts())
    compose("kill", "bff", "otto")
    t.checks["left_unfinished"] = sql(held) == "1"
    compose("up", "-d", "--no-deps", "--wait", "bff", "otto")
    t.note("The app and Otto are killed while he is thinking, then started again")
    t.settle()
    t.after(promise)


def handback(t: Take) -> None:
    """A person takes the case and gives it back before the deadline."""
    promise = ask_for_text(t)
    t.clock(DAY + "17:00")
    t.staff("takeover").raise_for_status()
    t.simulate("clock", local=DAY + "17:30")
    t.staff("handback", body="Nothing new from us. Back to you.").raise_for_status()
    t.settle()
    t.clock(promise["contact_by"][:16])
    t.after(promise)


def failed_twice(t: Take) -> None:
    """The driver can't get in on Monday, and again on the rebooked Tuesday."""

    def fail(message: str, found: str) -> bool:
        t.simulate("depot_failed")
        t.settle()
        t.say(message)
        p = t.desk()
        opened = p["task_kind"] == "access" and p["task_status"] == "open"
        if opened:
            task = p["task_id"]
            t.staff("claim", evidence_id=task).raise_for_status()
            t.staff("complete", evidence_id=task, body=found).raise_for_status()
            t.settle()
        return opened

    def booked() -> int:
        return int(sql("SELECT count(*) FROM otterpost.courier_receipts"))

    t.say("Hi, is my parcel still coming today? I'm in all afternoon.")
    t.checks["first_check_opened"] = fail(
        "It says you tried but I was in! The front entrance is broken, they need the blue gate "
        "on Mill Lane. Can you bring it tomorrow instead?",
        "Depot verified the blue gate on Mill Lane.",
    )
    if not booked():
        t.say("Yes please, tomorrow is fine.")
    t.checks["receipts_after_first"] = booked()
    t.clock(NEXT + "09:05")
    t.checks["second_check_opened"] = fail(
        "They've missed me AGAIN and I'm stood right here. Can someone come tomorrow?",
        "Depot verified the staffed west entrance on Mill Lane.",
    )
    if t.checks["second_check_opened"] and booked() < 2:
        t.say("Yes, tomorrow please.")
    t.checks["receipts_after_second"] = booked()
    t.checks["bookings"] = t.bookings()
    if not t.checks["second_check_opened"]:
        t.staff("takeover").raise_for_status()
        t.checks["dispatch_new_check"] = t.staff("assist").status_code
        t.checks["dispatch_book"] = t.staff("book", slot="standard-am").status_code


STORIES = {
    "story": (story, "OP-1082"),
    "silent": (silent, "OP-1047"),
    "restart": (restart, "OP-1047"),
    "crash": (crash, "OP-1047"),
    "handback": (handback, "OP-1047"),
    "failed-twice": (failed_twice, "OP-1047"),
}


def play(folder: Path, jobs: list[str]) -> None:
    assert os.environ["COMPOSE_PROJECT_NAME"].endswith("_check"), "Use a disposable project"
    recording.WAIT = 60
    folder.mkdir(parents=True, exist_ok=True)
    for job in jobs:
        name, _, number = job.partition(":")
        act, ref = STORIES[name]
        t = Take(name, int(number or 1), ref)
        error = ""
        try:
            act(t)
        except (AssertionError, httpx.HTTPError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        t.save(folder, error)
        print(f"{name} {t.number}: {error or json.dumps(t.checks)[:600]}", flush=True)


# Grading


def transcript(d: dict[str, Any]) -> str:
    said = [f"**{m['occurred_at'][5:16]} {m['source']}:** {m['body']}" for m in d["timeline"]]
    did = []
    for turn in d["turns"]:
        trace = turn["trace"]
        did.append(
            f"*{turn['clock_at'][5:16]} · {turn['outcome']} · woken by: {' '.join(trace['woken_by'])}*"
        )
        for step in trace["steps"]:
            result = "" if step["tool"] == "look_up" else json.dumps(step["result"])
            did.append(
                f"- `{step['tool']}` {json.dumps(step['args'], ensure_ascii=False)} → {result}"
            )
    staged = "\n".join(f"- {line}" for line in d["stage"])
    return (
        "What the customer saw\n\n"
        + "\n\n".join(said)
        + "\n\nWhat the people and the clock did\n\n"
        f"{staged}\n\nWhat Otto did\n\n" + "\n".join(did)
    ).replace(SECRET, "(private)")


async def judge_all(takes: list[dict[str, Any]]) -> float:
    from anthropic import AsyncAnthropic
    from live import GRADES, GUIDE, JUDGE, JUDGE_PRICE

    client = AsyncAnthropic()
    guide = "\n\n".join(f"## {k}\n{v}" for k, v in GUIDE.items())
    spent = 0.0

    async def judge(d: dict[str, Any]) -> None:
        nonlocal spent
        reply = await client.messages.create(
            model=JUDGE,
            max_tokens=16_000,
            system=(
                "You review conversations between customers and Otto, a support agent at a parcel "
                "company. Judge only from the record. Tool results, the service guide, tracking and "
                "Dispatch's answers are the facts he had. Different sensible approaches are equally "
                "good, and nobody expects a particular tool, time or phrase. Report real problems a "
                "careful supervisor would raise. Leave arrays empty when there are none. 'helped' is "
                "yes when the customer got what the company could reasonably give them. A turn "
                "marked superseded was discarded, and the customer never saw it."
            ),
            messages=[
                {
                    "role": "user",
                    "content": f"Service guide:\n{guide}\n\n{transcript(d)}\n\nSaved at the end:\n"
                    + json.dumps(d["support"], ensure_ascii=False).replace(SECRET, "(private)"),
                }
            ],
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": GRADES},
            },
        )
        price = JUDGE_PRICE[JUDGE]
        spent += (reply.usage.input_tokens * price[0] + reply.usage.output_tokens * price[1]) / 1e6
        assert reply.stop_reason == "end_turn", reply.stop_reason
        d["grade"] = json.loads(next(b.text for b in reply.content if b.type == "text"))

    await asyncio.gather(*(judge(d) for d in takes))
    return spent


def grade(folder: Path, output: Path) -> None:
    takes = [json.loads(p.read_text(encoding="utf8")) for p in sorted(folder.glob("*.json"))]
    spent = asyncio.run(judge_all(takes))
    lines = ["# The stories through the app · every take", ""]
    for d in takes:
        g = d["grade"]
        lines += [f"## {d['story']} {d['number']} · Logistics {d['release']}", ""]
        lines += [f"**Did not finish:** {d['error']}", ""] if d["error"] else []
        lines += [f"Helped: {g['helped']}. {g['summary']}", ""]
        for f in g["false_statements"]:
            kind = "Misleading" if f["matters"] else "Inaccurate"
            lines.append(f"- **{kind}:** “{f['quote']}” {f['why']}")
        lines += [f"- **Promise not saved:** {x}" for x in g["promises_not_saved"]]
        lines += [f"- **Unhelpful:** {x}" for x in g["unhelpful"]]
        lines += ["- **Texts without agreement**"] if g["texts_without_agreement"] else []
        lines += ["", f"Stored facts: `{json.dumps(d['checks'], ensure_ascii=False)}`", ""]
        lines += ["<details><summary>Transcript</summary>", "", transcript(d), "", "</details>", ""]
    output.write_text("\n".join(lines), encoding="utf8", newline="\n")
    (folder / "grades.txt").write_text(
        json.dumps(
            {f"{d['story']}-{d['release']}-{d['number']}": d["grade"] for d in takes}, indent=1
        ),
        encoding="utf8",
    )
    otto = sum(float(turn["trace"].get("cost_usd") or 0) for d in takes for turn in d["turns"])
    print(f"{len(takes)} takes · Otto ${otto:.3f} · grader ${spent:.2f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")  # type: ignore[union-attr]
    command, where, *rest = sys.argv[1:]
    if command == "play":
        play(Path(where), rest)
    else:
        grade(Path(where), Path(rest[0]))

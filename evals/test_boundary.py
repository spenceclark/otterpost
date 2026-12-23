"""4A.1 HTTP isolation, recovery and authorisation drills on a disposable stack."""

import json
from uuid import uuid4

from recording import (
    DESK,
    PARCEL,
    Actors,
    command,
    compose,
    expect_sql,
    sql,
    staff,
    state,
    wait_for_desk,
)


def worker(path: str, command: dict | None = None) -> dict:
    # Run with the worker's mounted capability. Do not copy it to the test runner.
    script = """
from pathlib import Path
import httpx,sys,json
payload=json.loads(sys.argv[2])
r=httpx.request('POST' if payload else 'GET','http://bff:8000/internal/'+sys.argv[1],
    headers={'Authorization':'Bearer '+Path('/keys/service').read_text().strip()},json=payload)
print(json.dumps({'code':r.status_code,'data':r.json()}))
"""
    return json.loads(
        compose("exec", "-T", "otto", "python", "-c", script, path, json.dumps(command))
    )


def test_internal_correction_and_subject_scope(client: Actors):
    def append(text, **kw):
        return client.dispatch.post(
            DESK + "/notes", json={"request_id": str(uuid4()), "body": text, **kw}
        )

    p = client.dispatch.get(DESK).json()
    other = client.dispatch.get(DESK.replace("1047", "1052")).json()
    assert append("Not related", scope="customer", subject=other["customer_id"]).status_code == 403
    assert append("Private sentinel").is_success
    fields = {
        "scope": "delivery",
        "subject": p["delivery_id"],
        "verified": True,
        "visibility": "internal",
    }
    original = append("Mill Lane gate 3", **fields).raise_for_status().json()
    correction = append("Mill Lane gate 4", supersedes=original["receipt_id"], **fields)
    correction.raise_for_status()
    assert (
        append("Second correction", supersedes=original["receipt_id"], **fields).status_code == 409
    )
    notes = client.dispatch.get(DESK).json()["notes"]
    assert len(notes) == 3 and sum(n["current"] for n in notes) == 2
    assert all(n["author_name"] == "Robin Lee" for n in notes)
    assert "Mill Lane" not in client.alex.get(PARCEL).text
    view = worker("cases/OP-1047")
    assert view["code"] == 200 and view["data"]["parcel"]["internal_notes"] == ["Mill Lane gate 4"]
    assert "Private sentinel" not in str(view)
    assert "Mill Lane" not in str(worker("cases/OP-1052"))
    assert not state(client)["sms_consent"]
    assert (
        worker(
            "cases/OP-1047/actions",
            {
                "action": "send",
                "request_id": str(uuid4()),
                "generation": 999,
                "expected_version": view["data"]["parcel"]["control_version"],
            },
        )["code"]
        == 409
    )
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='send'") == "0"
    # Exercise the compiled graph with the correction. The model sees the
    # current note only on its get_case turn, never through replayed history.
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    assert (
        sql("""SELECT count(*) FROM (
          SELECT blob FROM checkpoints.checkpoint_blobs
          UNION ALL SELECT blob FROM checkpoints.checkpoint_writes
        ) b WHERE position('Mill Lane'::bytea in blob)>0
          OR position('Private sentinel'::bytea in blob)>0""")
        == "0"
    )
    staff(client, "takeover").raise_for_status()
    assert worker("cases/OP-1047")["code"] == 404
    assert worker(
        "cases/OP-1047/actions",
        {
            "action": "reply",
            "request_id": str(uuid4()),
            "expected_version": p["control_version"],
            "body": "stale",
        },
    )["code"] in (403, 404)
    assert "stale" not in str(state(client))


def test_signed_intake_and_roles(client: Actors):
    assert (
        client.dispatch.post("/internal/notifications", json={"actor_id": str(uuid4())}).status_code
        == 401
    )
    assert client.dispatch.get("/internal/cases").status_code == 401
    assert staff(client, "assist", actor_id=str(uuid4())).status_code == 422
    assert client.alex.post(DESK + "/notes", json={}).status_code == 403
    for role, table in [
        ("portal_app", "otterpost.cases"),
        ("portal_app", "otto.inbox"),
        ("otterpost_app", "application.sessions"),
        ("otto_app", "application.sessions"),
        ("otto_app", "otterpost.cases"),
    ]:
        assert sql(f"SELECT has_table_privilege('{role}','{table}','SELECT')") == "f"
    assert (
        compose(
            "exec",
            "-T",
            "otto",
            "python",
            "-c",
            "from pathlib import Path; assert not Path('/worker').exists() and not Path('/keys/vendor').exists()",
        )
        == ""
    )


def test_crash_between_upstream_receipt_and_bff_commit(client: Actors):
    # Stall only our own application commit after the vendor transaction. No vendor fault route.
    sql("""CREATE FUNCTION application.stall() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_sleep(45); RETURN NEW; END $$;
        CREATE TRIGGER delay_receipt BEFORE UPDATE ON application.commands
        FOR EACH ROW WHEN (NEW.receipt IS NOT NULL) EXECUTE FUNCTION application.stall()""")
    try:
        client.alex.post(
            PARCEL + "/commands",
            json={
                "action": "subscribe",
                "request_id": str(uuid4()),
                "expected_version": state(client)["control_version"],
            },
        ).raise_for_status()
        expect_sql("SELECT count(*) FROM otterpost.commitments WHERE status='scheduled'", "1")
        assert sql("SELECT count(*) FROM application.commands WHERE receipt IS NULL") == "1"
        compose("kill", "bff")
        # The disconnected request's postgres backend can still be asleep.
        sql("""SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename='portal_app'
            AND state='active' AND query LIKE 'UPDATE commands SET receipt=%'""")
    finally:
        sql("DROP TRIGGER delay_receipt ON application.commands; DROP FUNCTION application.stall()")
        compose("up", "-d", "--no-deps", "--wait", "bff")
    expect_sql("SELECT count(*) FROM application.commands WHERE receipt IS NOT NULL", "1")
    expect_sql("SELECT count(*) FROM otto.batches WHERE receipt IS NOT NULL", "1")
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='schedule'") == "1"
    assert sql("SELECT count(*) FROM otterpost.commitments") == "1"
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    assert sql("SELECT count(simulated_receipt) FROM otterpost.sms_outbox") == "1"


def test_vendor_unavailable(client: Actors):
    compose("stop", "backend")
    try:
        response = client.dispatch.post(
            DESK + "/notes", json={"request_id": str(uuid4()), "body": "unconfirmed"}
        )
        assert response.status_code == 503
        assert client.alex.get(PARCEL).status_code == 503
    finally:
        compose("up", "-d", "--no-deps", "--wait", "backend")
    assert "unconfirmed" not in client.dispatch.get(DESK).text


def test_takeover_during_graph_run(client: Actors):
    # Pause the real checkpointer after the service read. All business actions
    # still use HTTP. An in-flight plan cannot outlive the assignment.
    compose(
        "exec",
        "-T",
        "-d",
        "db",
        "psql",
        "-U",
        "otterpost",
        "-c",
        "BEGIN; LOCK TABLE checkpoints.checkpoints IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep(12); COMMIT",
    )
    expect_sql(
        "SELECT count(*) FROM pg_locks WHERE relation='checkpoints.checkpoints'::regclass AND mode='AccessExclusiveLock' AND granted",
        "1",
    )
    old = state(client)["control_version"]
    client.alex.post(
        PARCEL + "/messages", json={"request_id": str(uuid4()), "body": "Is it still coming?"}
    ).raise_for_status()
    expect_sql(
        "SELECT count(*)>0 FROM pg_locks WHERE relation='checkpoints.checkpoints'::regclass AND NOT granted",
        "t",
    )
    staff(client, "takeover").raise_for_status()
    assert staff(client, "reply", body="Stale control", expected_version=old).status_code == 409
    expect_sql(
        "SELECT count(*) FROM otto.inbox WHERE event_type='customer.message' AND status='superseded'",
        "1",
    )
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='reply'") == "0"
    assert state(client)["owner"] == "operator"


def test_reported_service_note(client: Actors):
    command = {
        "action": "note",
        "body": "Customer reports a side entrance.",
        "request_id": str(uuid4()),
        "expected_version": state(client)["control_version"],
    }
    path = "cases/OP-1047/actions"
    assert worker(path, {**command, "verified": True})["code"] == 403
    saved = worker(path, command)
    assert saved["code"] == 200 and worker(path, command) == saved
    notes = client.dispatch.get(DESK).raise_for_status().json()["notes"]
    assert len(notes) == 1
    note = notes[0]
    assert note["author_name"] == "Otto" and note["visibility"] == "internal"
    assert note["scope"] == "case" and not note["verified"]
    assert command["body"] not in client.alex.get(PARCEL).text
    assert command["body"] not in str(worker("cases/OP-1047")["data"]["parcel"]["internal_notes"])
    assert not state(client)["sms_consent"]

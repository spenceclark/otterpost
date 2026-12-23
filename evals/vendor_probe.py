"""Standalone black-box subscriber. Uses no OtterPost Python packages or DB access."""

import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import httpx

events: list[dict] = []


class Subscriber(BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers["content-length"]))
        message = self.headers["x-timestamp"].encode() + b"." + data
        expected = hmac.digest(b"local-subscription-synthetic-only-000", message, "sha256").hex()
        assert hmac.compare_digest(self.headers["x-signature"], expected)
        events.append(json.loads(data))
        self.send_response(503 if len(events) == 1 else 204)
        self.end_headers()


def probe():
    server = HTTPServer(("", 9000), Subscriber)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://backend:8080"
    limited = httpx.Client(base_url=base, headers={"Authorization": "Bearer local-limited-service"})
    staff = httpx.Client(base_url=base, timeout=15)
    token = (
        staff.post("/api/v1/tokens", json={"username": "dispatch", "password": "mill-lane"})
        .raise_for_status()
        .json()["token"]
    )
    staff.headers["Authorization"] = "Bearer " + token
    path = "/api/v1/cases/OP-1047"

    def view(client=staff):
        return client.get(path).raise_for_status().json()

    def send(client, action, **kw):
        state = view(client)
        data = dict(
            action=action,
            request_id=str(uuid4()),
            expected_version=state["parcel"]["control_version"],
            assignment=state["assignment"],
            **kw,
        )
        result = client.post(path + "/actions", json=data).raise_for_status()
        assert result.json() == client.post(path + "/actions", json=data).raise_for_status().json()
        return result.json()["receipt_id"]

    assert limited.get(path).status_code == 404
    principal = "50000000-0000-4000-8000-000000000002"
    send(staff, "assign", principal=principal, body="Check delivery")
    assert limited.get("/api/v1/cases/OP-1052").status_code == 404
    assert len(limited.get("/api/v1/cases?limit=1").json()) == 1
    send(staff, "note", body="Private sentinel")
    assert "Private sentinel" not in str(view(limited))
    assert not limited.get(path + "/notes").json()
    send(limited, "note", body="Gate", visibility="internal")
    assert staff.get(path + "/notes").json()[-1]["author_name"] == "Depot desk" or any(
        x["author_name"] == "Depot desk" for x in staff.get(path + "/notes").json()
    )
    data = json.dumps(
        {
            "event_id": str(uuid4()),
            "reference": "OP-1047",
            "status": "attempt_failed",
            "occurred_at": "2026-12-21T14:00:00Z",
        }
    ).encode()
    stamp = str(int(time.time()))
    sig = hmac.digest(
        b"synthetic-independent-vendor-scans-only", stamp.encode() + b"." + data, "sha256"
    ).hex()
    staff.post(
        "/hooks/courier",
        headers={"X-Courier-Signature": sig, "X-Courier-Timestamp": stamp},
        content=data,
    ).raise_for_status()
    send(limited, "assist")
    assert (
        limited.post(
            path + "/actions", json={"action": "approve", "request_id": str(uuid4())}
        ).status_code
        == 403
    )
    task = view()["parcel"]["task_id"]
    send(staff, "claim", evidence_id=task)
    send(staff, "complete", body="Verified entrance", evidence_id=task, slot="standard-am")
    send(staff, "book", slot="standard-am", evidence_id=task)
    for _ in range(60):
        if view()["parcel"]["confirmation"] and any(
            e["event_type"] == "booking.confirmed" for e in events
        ):
            break
        time.sleep(0.2)
    assert view()["parcel"]["booking_status"] == "confirmed"
    assert events[0]["event_id"] == events[1]["event_id"]
    assert "Private sentinel" not in str(events)
    assert any(e["event_type"] == "booking.confirmed" for e in events)
    assert any(row["source"] == "Depot desk" for row in view()["parcel"]["timeline"])
    print("Verified assigned reads, note scope, task, denial, booking, audit and signed retry.")
    print(json.dumps(events[-1]))
    server.shutdown()


if __name__ == "__main__":
    probe()

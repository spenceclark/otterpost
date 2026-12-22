import json

import pytest
from otterpost.adapters.courier import authenticated, signature
from otterpost.api.events import frame


@pytest.mark.parametrize(
    ("stamp", "valid"),
    [
        ("1797897600", True),
        ("1797897300", True),
        ("1797897299", False),
        ("1797897901", False),
        ("not-a-date", False),
    ],
)
def test_webhook_transport_time_is_real_and_body_is_bound(monkeypatch, stamp, valid):
    monkeypatch.setattr("otterpost.adapters.courier.time.time", lambda: 1797897600)
    key = b"local-only-fixture"
    body = b'{"status":"delivered"}'
    tag = signature(key, stamp, body)
    assert authenticated(key, stamp, tag, body) is valid
    assert not authenticated(key, stamp, tag, body + b" ")
    assert not authenticated(key, stamp, "", body)


def test_stream_framing_keeps_newlines_inside_json():
    body = "Line one\r\n\nevent: expired\nid: 888"
    wire = frame("timeline", 21, {"body": body})
    assert wire.count("\n\n") == 1
    cursor, event, data = wire.strip().splitlines()
    assert (cursor, event) == ("id: 21", "event: timeline")
    assert json.loads(data.removeprefix("data: ")) == {"body": body}

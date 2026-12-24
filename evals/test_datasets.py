"""The LangSmith datasets and guard, without LangSmith."""

import json
from typing import Any

import experiment
import pytest
import requests
import smith
from scenarios import SCENARIOS


def answer(url: str, headers: dict[str, str]) -> requests.Response:
    got = requests.Response()
    got.request = requests.Request("GET", url).prepare()
    got.headers.update(headers)
    return got


SENT: list[Any] = []


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> smith.Smith:
    def request(_: Any, method: str, url: str, **more: Any) -> requests.Response:
        if more.get("request_kwargs"):
            SENT.append((method, url, more["request_kwargs"]["json"]))
        got = answer(url, {})
        ids = {"id": "0" * 32, "tenant_id": "1" * 32, "reference_dataset_id": None}
        got._content = json.dumps(ids).encode()
        return got

    SENT.clear()
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "https://langsmith.invalid")
    monkeypatch.setenv("LANGSMITH_API_KEY", "test")
    monkeypatch.setattr(smith.Smith, "request_with_retries", request)
    return smith.Smith()


def test_a_deprecated_route_stops_the_run_even_from_the_tracing_thread(client: smith.Smith) -> None:
    client.check(answer("https://langsmith.invalid/api/v2/sessions", {}))
    client.verify()
    old = answer("https://langsmith.invalid/sessions?limit=1", {"Deprecation": "true"})
    with pytest.raises(smith.Deprecated, match="GET /sessions"):
        client.check(old)
    with pytest.raises(smith.Deprecated, match="GET /sessions"):
        client.verify()


def test_experiments_use_v2_and_leave_out_the_author(client: smith.Smith) -> None:
    git = {"commit": "abc", "author_name": "A Person", "author_email": "a@example.com"}
    client.create_project("x", metadata={"git": git}, reference_dataset_id="2" * 32)
    client.update_project("0" * 32, metadata={"git": git})
    assert [(m, u.partition("/api/")[2][:11]) for m, u, _ in SENT] == [
        ("POST", "v2/sessions"),
        ("PATCH", "v2/sessions"),
    ]
    assert "author" not in json.dumps(SENT)
    assert "abc" in json.dumps(SENT)


def test_every_example_can_be_played() -> None:
    assert len(experiment.examples("conversations")) == len(SCENARIOS)
    for example in experiment.examples("troublesome"):
        says = [b for b in example["inputs"]["beats"] if b[0] == "say"]
        # Fixed words. A number would need a simulated customer.
        assert says and all(isinstance(b[1], str) for b in says)
        known = example["outputs"]
        assert known.get("faults") or known.get("checks") or "texts" in known


@pytest.mark.parametrize(
    ("body", "cut"),
    [
        ("I'll text you by 5pm today with whatever", True),
        ("You can reach them on", True),
        ("I'll text you by 5pm today.", False),
        ("Is that alright?", False),
        ("Here's what I have:\n- **Name:** Jo\n- **Texts:** off", False),
        ("Merry Christmas 🎄", False),
        ("Dobrze, dam znać (na stronie).", False),
    ],
)
def test_cut_off_replies_are_counted(body: str, cut: bool) -> None:
    assert experiment.cut_off(body) is cut

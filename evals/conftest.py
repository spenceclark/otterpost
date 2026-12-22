"""Only run destructive recording tests on explicitly opted-in disposable stacks."""

import os
from collections.abc import Iterator

import httpx
import pytest
from recording import Actors, compose, login


@pytest.fixture
def client() -> Iterator[Actors]:
    if os.getenv("OTTERPOST_E2E") != "1":
        pytest.skip("Requires a disposable *_check Compose project")
    project = os.environ["COMPOSE_PROJECT_NAME"]
    assert project.startswith("otterpost_") and project.endswith("_check")
    address = compose("port", "backend", "8080")
    assert address.startswith("127.0.0.1:")
    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    url = f"http://{address}"
    try:
        with (
            httpx.Client(base_url=url, trust_env=False) as alex,
            httpx.Client(base_url=url, trust_env=False) as dispatch,
            httpx.Client(base_url=url, trust_env=False) as sam,
        ):
            login(alex, "alex", "blue-gate")
            login(dispatch, "dispatch", "mill-lane")
            yield Actors(alex, dispatch, sam)
    finally:
        compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")

"""Demo-sized stream fan-out. Count upstream reads separately with the controlled unit test."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from recording import PARCEL, Actors, read_event


def test_concurrent_replay(client: Actors):
    cursor = int(read_event(client.alex)["id"])
    tabs = 6
    started = Barrier(tabs + 1, timeout=10)

    def listen():
        started.wait()
        frame = read_event(client.alex, cursor)
        return frame, time.monotonic()

    with ThreadPoolExecutor(max_workers=tabs) as pool:
        readers = [pool.submit(listen) for _ in range(tabs)]
        started.wait()
        start = time.monotonic()
        client.alex.post(
            PARCEL + "/messages", json={"request_id": str(uuid4()), "body": "Any news?"}
        ).raise_for_status()
        results = [future.result(timeout=10) for future in readers]
    # A new message can arrive with a change to Otto's side of the case, which sends a snapshot.
    for frame, _ in results:
        assert frame["event"] in ("timeline", "snapshot") and int(frame["id"]) > cursor
    queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
    assert len(queue) == 3
    print(f"Last of {tabs} tabs updated after {max(t for _, t in results) - start:.3f}s")

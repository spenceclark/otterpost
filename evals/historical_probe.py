"""Check the populated v11 rehearsal through the two portals with Otto absent."""

import os
from urllib.parse import urlsplit

import httpx
from recording import DESK, PARCEL, compose, login


def check():
    project = os.environ["COMPOSE_PROJECT_NAME"]
    assert project.startswith("otterpost_") and project.endswith("_check")
    address = compose("port", "bff", "8000")
    assert address.startswith("127.0.0.1:")
    assert not compose("--profile", "otto", "ps", "-q", "otto")
    with (
        httpx.Client(base_url="http://" + address, trust_env=False) as staff,
        httpx.Client(base_url="http://" + address, trust_env=False) as alex,
    ):
        login(staff, "dispatch", "mill-lane")
        login(alex, "alex", "blue-gate")
        history = staff.get(DESK).raise_for_status().json()["timeline"]
        decision = next(r for r in history if r["body"] == "Historic promise")
        assert decision["rating"] == "helpful" and not decision["can_rate"]
        trace = decision["trace_id"]
        assert trace
        path = DESK + "/traces/" + trace
        response = staff.get(path)
        assert response.status_code == 307
        link = urlsplit(response.headers["location"])
        assert (
            link.scheme == "https"
            and link.hostname == "eu.smith.langchain.com"
            and trace in link.path
        )
        assert staff.get(path.replace("1047", "1052")).status_code == 404
        assert alex.get(path).status_code == 403
        public = alex.get(PARCEL).raise_for_status().text
        assert "Historic promise" in public and trace not in public
        for private in ("Private historical rating", "Historic staff note"):
            assert private in str(history) and private not in public
    print(
        "Verified migrated decision, private comment, staff note and case-scoped redirect without Otto."
    )


if __name__ == "__main__":
    check()

"""Private HTTP peer fixture with one scoped token and no database credentials."""

import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx


def main() -> None:
    with httpx.Client(base_url="http://otto:8000", trust_env=False) as client:
        path = "/peer/tasks"
        assert client.get(f"{path}/{uuid4()}").status_code == 401
        client.headers["Authorization"] = "Bearer " + Path("/peer/refund").read_text().strip()
        if len(sys.argv) == 2:
            assert client.get(f"{path}/{sys.argv[1]}").status_code == 404
            return
        message = {"message_id": str(uuid4()), "reference": "OP-1047"}
        assert client.post(path, json={**message, "reference": "OP-1052"}).status_code == 404
        assert client.get("http://backend:8080/api/v1/cases").status_code == 401
        first = client.post(path, json=message)
        assert first.status_code == 202
        assert client.post(path, json=message).json() == first.json()
        task_id = first.json()["task_id"]
        for _ in range(50):
            result = client.get(f"{path}/{task_id}").raise_for_status().json()
            if result["status"] != "pending":
                assert set(result) == {"status", "scan"} and result["status"] == "completed"
                print(task_id, result["scan"])
                return
            time.sleep(0.2)
        raise TimeoutError("No peer task result")


if __name__ == "__main__":
    main()

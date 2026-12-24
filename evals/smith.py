"""LangSmith without its deprecated routes, and without the author's name and email.

The SDK's experiment runner still creates, reads and closes projects on routes LangSmith has
deprecated, so those calls go to v2 here. Every response is checked for a deprecation header.
"""

import os
import re
from collections import Counter
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

import requests
from langsmith import Client
from langsmith.schemas import TracerSession, TracerSessionResult
from langsmith.utils import LangSmithNotFoundError

PRIVATE = {"author_name", "author_email", "remote_url"}
ID = re.compile(r"[0-9a-f]{8}-[0-9a-f-]{27}")


class Deprecated(RuntimeError):
    """LangSmith says a route we used is going away."""


def cleaned(extra: dict[str, Any] | None) -> dict[str, Any]:
    """The SDK adds the last commit's author to every experiment. Leave that out."""
    metadata = dict((extra or {}).get("metadata") or {})
    if git := metadata.get("git"):
        metadata["git"] = {k: v for k, v in git.items() if k not in PRIVATE}
    return {**(extra or {}), "metadata": metadata}


class Smith(Client):
    __slots__ = ("deprecated", "routes")

    def __init__(self) -> None:
        self.routes: Counter[str] = Counter()
        self.deprecated: Counter[str] = Counter()
        session = requests.Session()
        session.hooks["response"].append(self.check)
        super().__init__(
            os.environ["LANGSMITH_ENDPOINT"], session=session, omit_traced_runtime_info=True
        )

    def check(self, response: requests.Response, *_: Any, **__: Any) -> None:
        path = ID.sub("{id}", response.request.path_url.partition("?")[0])
        route = f"{response.request.method} {path}"
        self.routes[route] += 1
        if {"deprecation", "sunset"} & {h.lower() for h in response.headers}:
            # Traces are sent from a background thread, which swallows errors. verify() reports them.
            self.deprecated[route] += 1
            raise Deprecated(f"{route}: use {response.headers.get('link', 'a newer route')}")

    def verify(self) -> None:
        self.flush()
        if self.deprecated:
            raise Deprecated(", ".join(self.deprecated))

    def v2(self, method: Any, path: str = "", **more: Any) -> Any:
        root = self.api_url.removesuffix("/api/v1").rstrip("/")
        return self.request_with_retries(method, f"{root}/api/v2/sessions{path}", **more).json()

    def _get_optional_tenant_id(self) -> UUID | None:
        """The workspace, for links. The SDK asks a deprecated route."""
        if self._tenant_id is None:
            rows = self.request_with_retries("GET", "/datasets", params={"limit": 1}).json()
            self._tenant_id = UUID(rows[0]["tenant_id"]) if rows else None
        return self._tenant_id

    def create_project(  # type: ignore[override]
        self,
        project_name: str,
        *,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
        reference_dataset_id: UUID | str | None = None,
        num_examples: int | None = None,
        num_repetitions: int | None = None,
        evaluator_keys: list[str] | None = None,
        **_: Any,
    ) -> TracerSession:
        body = {
            "id": str(uuid4()),
            "name": project_name,
            "type": "EXPERIMENT" if reference_dataset_id else "PROJECT",
            "description": description,
            "extra": cleaned({"metadata": metadata}),
            "reference_dataset_id": str(reference_dataset_id) if reference_dataset_id else None,
            "num_examples": num_examples,
            "num_repetitions": num_repetitions,
            "evaluator_keys": evaluator_keys,
        }
        made = self.v2("POST", request_kwargs={"json": {k: v for k, v in body.items() if v}})
        return TracerSession(**made, _host_url=self._host_url)

    def update_project(  # type: ignore[override]
        self,
        project_id: UUID | str,
        *,
        metadata: dict[str, Any] | None = None,
        end_time: datetime | None = None,
        **_: Any,
    ) -> TracerSession:
        body: dict[str, Any] = {"end_time": end_time.isoformat()} if end_time else {}
        if metadata:
            body["extra"] = cleaned({"metadata": metadata})
        done = self.v2("PATCH", f"/{project_id}", request_kwargs={"json": body})
        return TracerSession(**done, _host_url=self._host_url)

    def read_project(  # type: ignore[override]
        self,
        *,
        project_id: str | None = None,
        project_name: str | None = None,
        include_stats: bool = False,
    ) -> TracerSessionResult:
        params: dict[str, Any] = {"include_stats": include_stats}
        if project_id:
            found = self.v2("GET", f"/{project_id}", params=params)
        else:
            page = self.v2("GET", params={**params, "name": project_name})
            rows = page["items"]
            if not rows:
                raise LangSmithNotFoundError(f"No project called {project_name}")
            found = rows[0]
        return TracerSessionResult(**found, _host_url=self._host_url)  # type: ignore[call-arg]

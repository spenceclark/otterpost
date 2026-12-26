"""Finite vendor client. No inbound headers or browser-supplied actor IDs cross this boundary."""

import re
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException
from pydantic import BaseModel


class Unreachable(HTTPException):
    """Logistics didn't answer, or answered that it can't. A write may still have gone through."""

    def __init__(self) -> None:
        super().__init__(503, "Parcel service unavailable. Refresh to check the outcome.")


class Facts(BaseModel):
    parcel: dict[str, Any]
    case_id: UUID
    workspace: UUID
    assignment: int
    consent_id: UUID | None
    commitment_id: UUID | None
    finding: str | None
    delivery_id: UUID
    customer_id: UUID
    slots: list[str]
    can_assist: bool
    consent_current: bool
    permissions: list[str]


def reference_path(reference: str) -> str:
    if not re.fullmatch("[a-zA-Z0-9_-]{1,80}", reference):
        raise HTTPException(404)
    return "/api/v1/cases/" + reference


class Vendor:
    def __init__(self, http: httpx.AsyncClient, token: str):
        self.http = http
        self.headers = {"Authorization": "Bearer " + token} if token else {}

    async def request(
        self,
        path: str,
        body: dict[str, Any] | None = None,
        method: str | None = None,
        **options: Any,
    ) -> Any:
        try:
            response = await self.http.request(
                method or ("GET" if body is None else "POST"),
                path,
                json=body,
                headers=self.headers,
                **options,
            )
        except httpx.HTTPError:
            raise Unreachable from None
        if not response.is_success:
            if response.status_code >= 500:
                raise Unreachable
            try:
                message = response.json()["detail"]
            except ValueError, KeyError, TypeError:
                message = "Request unavailable."
            raise HTTPException(
                response.status_code,
                message,
                headers={"Retry-After": response.headers["retry-after"]}
                if "retry-after" in response.headers
                else None,
            )
        return response.json() if response.content else None

    async def facts(self, reference: str) -> Facts:
        return Facts.model_validate(await self.request(reference_path(reference)))

    async def notes(self, reference: str) -> list[dict[str, Any]]:
        return await self.request(reference_path(reference) + "/notes")

    async def submit(self, reference: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self.request(reference_path(reference) + "/actions", body)

    async def assigned(self) -> list[dict[str, Any]]:
        rows = []
        while True:
            page = await self.request(f"/api/v1/cases?offset={len(rows)}&limit=100", timeout=5)
            rows.extend(page)
            if len(page) < 100:
                return rows

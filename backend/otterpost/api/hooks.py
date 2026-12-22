"""The local depot signs the exact bytes it sends. Reject invalid input before any write."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from otterpost.adapters.courier import Scan, authenticated, ingest
from otterpost.api.auth import pool

router = APIRouter()


@router.post("/hooks/courier")
async def courier(request: Request) -> dict[str, str]:
    runtime = request.app.state.runtime
    secret = runtime.courier_webhook_secret
    if not secret:
        raise HTTPException(503, "Depot webhook is disabled.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            raise HTTPException(413, "Scan too large.")
        body.extend(chunk)
    if not authenticated(
        secret.get_secret_value().encode(),
        request.headers.get("x-otterpost-timestamp", ""),
        request.headers.get("x-otterpost-signature", ""),
        bytes(body),
    ):
        raise HTTPException(401, "Invalid depot signature.")
    try:
        scan = Scan.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid depot scan.") from None
    async with pool(request).connection() as db:
        outcome = await ingest(db, runtime.courier_workspace_id, scan)
    return {"outcome": outcome}

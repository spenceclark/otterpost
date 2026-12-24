"""Signed notifications from Logistics. The portal reads cases itself, so only proof matters here."""

import hashlib
import hmac
import json
import time

from fastapi import APIRouter, HTTPException, Request

from otterpost.api import cases

router = APIRouter(prefix="/internal")


@router.post("/notifications")
async def intake(request: Request):
    state = request.app.state
    raw = await request.body()
    stamp = request.headers.get("x-timestamp", "")
    expected = hmac.new(state.signing, stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if (
        not stamp.isascii()
        or not stamp.isdigit()
        or len(stamp) != 10
        or abs(time.time() - int(stamp)) > 300
        or not hmac.compare_digest(expected, request.headers.get("x-signature", ""))
    ):
        raise HTTPException(401)
    try:
        event = json.loads(raw)
        payload = event["payload"]
        delivered = (
            event["event_type"] in ("courier.scan", "tracking.changed")
            and payload.get("status") == "delivered"
            and payload.get("outcome") == "applied"
        )
        if delivered:
            await cases.proof(state, event)
    except KeyError, ValueError, TypeError, AttributeError:
        raise HTTPException(422, "Malformed notification") from None
    return {"accepted": True}

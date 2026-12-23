"""Transport contract for retrying the exact command after losing a response."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from otterpost.adapters.platform import Command, Platform


def test_receipt_identity_is_checked():
    command = Command(action="send", request_id=uuid4(), expected_version=4, generation=3)

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/internal/cases/OP-1047/actions"
        assert Command.model_validate_json(request.content) == command
        return httpx.Response(
            200,
            json={
                "request_id": str(uuid4()),
                "receipt_id": str(uuid4()),
                "version": 5,
                "status": "queued",
            },
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://fixture", transport=httpx.MockTransport(handle)
        ) as http:
            with pytest.raises(ValueError, match="Mismatched receipt"):
                await Platform(http).submit("OP-1047", command)

    asyncio.run(run())

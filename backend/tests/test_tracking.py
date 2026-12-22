import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from otterpost.runtime.tracking import Poll, fetch


def read(cursor: int, reference: str = "OP-1047"):
    poll = Poll(
        workspace_id=uuid4(),
        shipment_id=uuid4(),
        case_id=uuid4(),
        clock_at=datetime(2026, 12, 21, 14, 5, tzinfo=UTC),
        reference="OP-1047",
        last_cursor=4,
        claim_token=uuid4(),
    )

    def partner(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/tracking/{poll.workspace_id}/{poll.shipment_id}"
        assert request.url.params["after"] == "4"
        assert request.url.params["as_of"] == poll.clock_at.isoformat()
        return httpx.Response(
            200,
            json={
                "cursor": cursor,
                "scan": {
                    "event_id": str(uuid4()),
                    "reference": reference,
                    "occurred_at": "2026-12-21T14:03:00Z",
                    "status": "delivered",
                },
            },
        )

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(partner), base_url="http://fixture"
        ) as client:
            return await fetch(client, poll)

    return asyncio.run(run())


def test_partner_only_returns_new_observations():
    assert read(4) is None
    observation = read(5)
    assert observation and observation.scan.status == "delivered"


@pytest.mark.parametrize(
    ("cursor", "reference"), [(3, "OP-1047"), (5, "OP-1061"), (2**63, "OP-1047")]
)
def test_untrusted_partner_response_is_rejected(cursor: int, reference: str):
    with pytest.raises(ValueError):
        read(cursor, reference)

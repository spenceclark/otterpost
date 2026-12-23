"""Unknown state may never license a second public promise or a send."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from otterpost.adapters.platform import Eligible, Platform
from otterpost.runtime.timers import check_due


@pytest.mark.parametrize(
    ("code", "attempt", "expected"),
    [(503, 1, "waiting"), (503, 4, "unresolved"), (404, 1, "superseded")],
)
def test_private_check_http_errors(code, attempt, expected):
    now = datetime.now(UTC)
    item = Eligible(
        workspace_id=uuid4(),
        case_id=uuid4(),
        reference="OP-1047",
        assignment=1,
        case_version=3,
        opened_at=now,
        clock_at=now,
    )
    row = {
        **item.model_dump(),
        "id": uuid4(),
        "due_at": now,
        "reads": attempt,
        "due_attempts": attempt - 1,
        "unknown_reads": 0,
        "claim_version": attempt,
    }
    db = Mock()
    db.execute = AsyncMock(
        side_effect=[
            SimpleNamespace(fetchone=AsyncMock(return_value=row)),
            SimpleNamespace(rowcount=1),
        ]
    )

    @asynccontextmanager
    async def connection():
        yield db

    async def run():
        transport = httpx.MockTransport(lambda req: httpx.Response(code))
        async with httpx.AsyncClient(transport=transport, base_url="http://bff") as client:
            await check_due(Mock(connection=connection), Platform(client), [item])

    asyncio.run(run())
    assert db.execute.await_count == 2
    query, params = db.execute.await_args.args
    assert "UPDATE otto.private_checks" in query and params[0] == expected

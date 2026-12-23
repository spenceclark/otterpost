"""Scripted refund desk using A2A discovery and HTTP+JSON. No vendor or database keys."""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from a2a.client import A2ACardResolver, Client, ClientConfig, ClientFactory
from a2a.types import a2a_pb2 as proto
from a2a.utils.constants import TransportProtocol
from a2a.utils.errors import TaskNotFoundError
from google.protobuf.json_format import MessageToDict, ParseDict


async def submit(client: Client, message_id: str, reference: str) -> proto.Task:
    request = proto.SendMessageRequest()
    request.message.role = proto.ROLE_USER
    request.message.message_id = message_id
    part = request.message.parts.add(media_type="application/json")
    ParseDict({"reference": reference}, part.data)
    events = [event async for event in client.send_message(request)]
    (response,) = events
    assert response.task.context_id == str(UUID(response.task.id))
    return response.task


async def main() -> None:
    origin = "http://otto:8000"
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=10) as http:
        card = await A2ACardResolver(http, origin).get_agent_card()
        assert [s.id for s in card.skills] == ["shipment-status"]
        # Never forward the token to another host named by a discovery response.
        (interface,) = card.supported_interfaces
        if interface.url != origin + "/a2a" or interface.protocol_binding != "HTTP+JSON":
            raise ValueError("Unexpected agent endpoint")
        assert card.security_schemes["partner"].http_auth_security_scheme.scheme == "bearer"
        assert (await http.get(f"/a2a/tasks/{uuid4()}")).status_code == 401
        token = os.getenv("REFUND_TOKEN") or await asyncio.to_thread(Path("/peer/refund").read_text)
        http.headers["Authorization"] = "Bearer " + token.strip()
        client = ClientFactory(
            ClientConfig(
                streaming=False,
                polling=True,
                httpx_client=http,
                supported_protocol_bindings=[TransportProtocol.HTTP_JSON],
                accepted_output_modes=["application/json"],
            )
        ).create(card)
        if len(sys.argv) == 3 and sys.argv[1] == "--read":
            found = await client.get_task(proto.GetTaskRequest(id=sys.argv[2]))
            assert found.id == sys.argv[2] and found.status.state == proto.TASK_STATE_COMPLETED
            assert len(found.artifacts) == 1
            return
        if len(sys.argv) == 2:
            try:
                await client.get_task(proto.GetTaskRequest(id=sys.argv[1]))
            except TaskNotFoundError:
                return
            raise AssertionError("Revoked task remained readable")
        message_id = str(uuid4())
        try:
            await submit(client, message_id, "OP-1052")
        except TaskNotFoundError:
            pass
        else:
            raise AssertionError("Out-of-scope case accepted")
        # A peer never needs to send its credential to a different service.
        assert (await http.get(f"/traces/{uuid4()}")).status_code == 401
        first = await submit(client, message_id, "OP-1047")
        assert first.status.state == proto.TASK_STATE_SUBMITTED and not first.artifacts
        task_id = first.id
        assert (await submit(client, message_id, "OP-1047")).id == task_id
        for _ in range(50):
            result = await client.get_task(proto.GetTaskRequest(id=task_id))
            assert result.id == task_id and result.context_id == task_id
            if result.status.state != proto.TASK_STATE_SUBMITTED:
                assert result.status.state == proto.TASK_STATE_COMPLETED
                assert not result.history and not result.metadata
                (artifact,) = result.artifacts
                (part,) = artifact.parts
                evidence = MessageToDict(part)["data"]
                assert set(evidence) <= {
                    "scan",
                    "as_of",
                    "observed_at",
                    "estimated_delivery_at",
                    "next_review_at",
                }
                assert datetime.fromisoformat(evidence["as_of"]).tzinfo
                assert await submit(client, message_id, "OP-1047") == result
                print(task_id, evidence["scan"])
                return
            await asyncio.sleep(0.2)
        raise TimeoutError("No peer task result")


if __name__ == "__main__":
    asyncio.run(main())

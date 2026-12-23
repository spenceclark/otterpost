"""Private A2A 1.0 HTTP+JSON binding over Otto's existing durable task journal."""

from typing import Never
from uuid import UUID

from a2a.server.context import ServerCallContext
from a2a.server.request_handlers.request_handler import RequestHandler
from a2a.server.request_handlers.response_helpers import agent_card_to_dict
from a2a.server.routes.rest_dispatcher import RestDispatcher
from a2a.types import a2a_pb2 as proto
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH, TransportProtocol
from a2a.utils.errors import (
    InternalError,
    InvalidParamsError,
    TaskNotFoundError,
    UnsupportedOperationError,
)
from fastapi import APIRouter, HTTPException, Request, Response
from google.protobuf.json_format import MessageToDict, ParseDict

from otterpost.api import peer

router = APIRouter()
JSON = "application/json"


@router.get(AGENT_CARD_WELL_KNOWN_PATH)
async def card():
    # Never construct a credential destination from forwarded headers.
    origin = "http://otto:8000"
    return agent_card_to_dict(
        proto.AgentCard(
            name="Otto",
            description="Read-only parcel status for an authorised partner.",
            version="1.0.0",
            supported_interfaces=[
                proto.AgentInterface(
                    url=origin + "/a2a",
                    protocol_binding=TransportProtocol.HTTP_JSON.value,
                    protocol_version="1.0",
                )
            ],
            capabilities=proto.AgentCapabilities(),
            default_input_modes=[JSON],
            default_output_modes=[JSON],
            security_schemes={
                "partner": proto.SecurityScheme(
                    http_auth_security_scheme=proto.HTTPAuthSecurityScheme(scheme="bearer")
                )
            },
            security_requirements=[
                proto.SecurityRequirement(schemes={"partner": proto.StringList()})
            ],
            skills=[
                proto.AgentSkill(
                    id="shipment-status",
                    name="Check shipment status",
                    description=(
                        "Send one JSON data part containing only reference, with a UUID "
                        "message ID and returnImmediately. Poll the returned task for dated "
                        "scan evidence. This skill cannot authorise refunds."
                    ),
                    tags=["shipment", "status"],
                )
            ],
        )
    )


def identifier(value: str) -> UUID:
    try:
        parsed = UUID(value)
    except ValueError:
        raise InvalidParamsError("Expected a UUID.") from None
    if not parsed.int:
        raise InvalidParamsError("Expected a nonzero UUID.")
    return parsed


def status_request(params: proto.SendMessageRequest) -> peer.StatusRequest:
    message = params.message
    config = params.configuration
    if (
        params.tenant
        or params.HasField("metadata")
        or not config.return_immediately
        or config.HasField("task_push_notification_config")
        or any(mode != JSON for mode in config.accepted_output_modes)
        or message.role != proto.ROLE_USER
        or message.context_id
        or message.task_id
        or message.HasField("metadata")
        or message.extensions
        or message.reference_task_ids
        or len(message.parts) != 1
    ):
        raise InvalidParamsError("Expected one non-blocking status request.")
    part = MessageToDict(message.parts[0])
    data = part.get("data")
    if (
        set(part) - {"data", "mediaType"}
        or part.get("mediaType", JSON) != JSON
        or not isinstance(data, dict)
        or set(data) != {"reference"}
        or not isinstance(data["reference"], str)
    ):
        raise InvalidParamsError("Expected one shipment reference.")
    return peer.StatusRequest(
        message_id=identifier(message.message_id), reference=data["reference"]
    )


def task(task_id: UUID, status: str, evidence: peer.StatusEvidence | None) -> proto.Task:
    state = {
        "pending": proto.TASK_STATE_SUBMITTED,
        "completed": proto.TASK_STATE_COMPLETED,
        "unavailable": proto.TASK_STATE_FAILED,
    }[status]
    # A fresh context per task. Expose neither the internal case nor checkpoint IDs.
    result = proto.Task(
        id=str(task_id), context_id=str(task_id), status=proto.TaskStatus(state=state)
    )
    if evidence:
        part = result.artifacts.add(
            artifact_id="shipment-status", name="Shipment status"
        ).parts.add(media_type=JSON)
        ParseDict(evidence.model_dump(mode="json", exclude_none=True), part.data)
    return result


class StatusHandler(RequestHandler):
    """Bind only send and get. The SDK never owns a second in-memory task store."""

    def __init__(self, request: Request):
        self.request = request

    async def on_message_send(
        self, params: proto.SendMessageRequest, context: ServerCallContext
    ) -> proto.Task:
        message = status_request(params)
        try:
            receipt = await peer.admit(self.request, message)
        except HTTPException as exc:
            if exc.status_code in (404, 409):
                raise TaskNotFoundError() from None
            raise InternalError() from None
        return task(*receipt)

    async def on_get_task(
        self, params: proto.GetTaskRequest, context: ServerCallContext
    ) -> proto.Task:
        task_id = identifier(params.id)
        try:
            status, evidence = await peer.lookup(self.request, task_id)
        except HTTPException as exc:
            if exc.status_code == 404:
                raise TaskNotFoundError() from None
            raise InternalError() from None
        return task(task_id, status, evidence)

    def _unsupported(self, *args: object, **kwargs: object) -> Never:
        raise UnsupportedOperationError()

    on_list_tasks = on_cancel_task = on_subscribe_to_task = _unsupported
    on_get_extended_agent_card = on_message_send_stream = _unsupported
    on_get_task_push_notification_config = on_create_task_push_notification_config = _unsupported
    on_delete_task_push_notification_config = on_list_task_push_notification_configs = _unsupported


@router.post("/a2a/message:send")
async def send(request: Request) -> Response:
    peer.authenticate(request)
    if len(await request.body()) > 4096:
        raise HTTPException(413)
    response = await RestDispatcher(StatusHandler(request)).on_message_send(request)
    return retry_if_polling(request, response)


@router.get("/a2a/tasks/{id}")
async def get(request: Request) -> Response:
    peer.authenticate(request)
    response = await RestDispatcher(StatusHandler(request)).on_get_task(request)
    return retry_if_polling(request, response)


def retry_if_polling(request: Request, response: Response) -> Response:
    if getattr(request.state, "tracking_pending", False):
        response.status_code = 503
        response.headers["Retry-After"] = "2"
    return response

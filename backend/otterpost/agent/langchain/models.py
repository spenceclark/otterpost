"""Construct the LangChain model. Both providers use the same graph and tools."""

import json
from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import Any, Literal
from uuid import uuid4

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_openrouter import ChatOpenRouter
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1214"
# USD per million tokens. The same ceilings drive routing and reservations.
MAX_PRICE = {"prompt": 1, "completion": 4, "request": 0}


class AgentSettings(BaseSettings):
    """Keys are read only by the server. A configured key alone never enables spend."""

    model_config = SettingsConfigDict(hide_input_in_errors=True)
    model_provider: Literal["scripted", "openrouter"] = "scripted"
    inference_daily_limit_usd: Decimal = Field(default=Decimal("1.00"), ge=0, allow_inf_nan=False)
    model_id: str = Field(default=DEFAULT_MODEL, min_length=1)
    openrouter_api_key: SecretStr | None = None
    model_reasoning: Literal["disabled"] = "disabled"
    model_timeout_seconds: int = Field(default=25, ge=1, le=90)
    model_output_tokens: int = Field(default=384, ge=64, le=2048)
    langsmith_tracing: bool = False
    langsmith_trace_mode: Literal["metadata", "redacted", "synthetic"] = "redacted"
    langsmith_project: str = "otterpost-dev"
    langsmith_endpoint: Literal[
        "https://eu.api.smith.langchain.com",
        "https://api.smith.langchain.com",
        "https://aws.api.smith.langchain.com",
    ] = "https://eu.api.smith.langchain.com"
    langsmith_api_key: SecretStr | None = None


class ScriptedChat(BaseChatModel):
    """A deterministic LangChain model for CI. Only this adapter scripts tool choices."""

    model_name: str = "otto-fixture"

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        # LangChain binds tools afresh on each turn. Keep the list on the bound
        # runnable, never on this model instance shared by concurrent cases.
        return self.bind(available=tuple(t.name for t in tools if isinstance(t, BaseTool)))

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        # Returning real tool calls exercises the same validation, dispatch and
        # checkpoint writes as OpenRouter, without any network connection.
        last = messages[-1]
        args: dict[str, Any] = {}
        if isinstance(last, HumanMessage):
            name = "get_case"
        elif isinstance(last, ToolMessage) and last.name == "get_case":
            facts = json.loads(last.text)
            if facts["request"] == "premium_review":
                name = "request_premium"
            elif facts["request"] == "delay_text":
                name = "schedule_follow_up"
                args = {"minutes": facts["allowed_minutes"][0]}
            elif facts["request"] == "investigation":
                # The fixture prefers action on clear evidence. Real providers
                # choose independently, including clarification on a handback.
                name = next(
                    tool
                    for tool in (
                        "notify_customer",
                        "request_assistance",
                        "arrange_redelivery",
                        "record_no_action",
                    )
                    if tool in facts["permitted"]
                )
                if name == "arrange_redelivery":
                    args = {"slot": facts["delivery_options"][0]}
                elif name == "record_no_action":
                    args = {"reason": facts["allowed_reasons"][0]}
            else:
                name = "stage_reply"
                user = next(m for m in reversed(messages) if isinstance(m, HumanMessage))
                args = {
                    "reply": "include_status"
                    if "?" in user.text or facts["late"] or facts["delivered"]
                    else "received"
                }
        else:
            raise ValueError("Unexpected fixture turn")
        if name not in kwargs["available"]:
            raise ValueError("Fixture selected an unavailable tool")
        message = AIMessage(
            content="",
            tool_calls=[{"name": name, "args": args, "id": uuid4().hex, "type": "tool_call"}],
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


def build_model(settings: AgentSettings) -> BaseChatModel:
    """Build one provider per process. A failed live request never switches models."""
    if settings.model_provider == "scripted":
        return ScriptedChat()
    if not settings.openrouter_api_key:
        raise ValueError("OpenRouter mode requires OPENROUTER_API_KEY")
    # ChatOpenRouter expects milliseconds. Let the durable worker own retries
    # so an SDK retry cannot silently exceed the wall-clock and call budgets.
    return ChatOpenRouter(
        model=settings.model_id,
        api_key=settings.openrouter_api_key,
        timeout=settings.model_timeout_seconds * 1000,
        max_tokens=settings.model_output_tokens,
        max_retries=0,
        # With max_retries=0 LangChain omits retry_config. The underlying
        # OpenRouter SDK then uses its own backoff unless explicitly disabled.
        model_kwargs={"retries": None},
        openrouter_provider={"max_price": MAX_PRICE},
        reasoning={"effort": "none"},
        temperature=0,
    )

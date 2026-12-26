"""Build the model. The scripted one is an offline stand-in for UI and recovery tests."""

import json
import re
import time
from collections.abc import Callable, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import uuid4

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_openrouter import ChatOpenRouter
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from otterpost.domain.case import Data, active, dt, messages, reply_channel

DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1214"
# USD per million tokens. The same ceilings drive routing and reservations.
MAX_PRICE = {"prompt": 1, "completion": 4, "request": 0}


def ceiling(messages: Sequence[BaseMessage | None], output_tokens: int) -> Decimal:
    """The most a request can cost: one token per byte, plus the tool schemas and chat template."""
    size = 16_000 + sum(len(m.model_dump_json().encode()) for m in messages if m is not None)
    return Decimal(size * MAX_PRICE["prompt"] + output_tokens * MAX_PRICE["completion"]) / 1_000_000


def reported_cost(message: AIMessage) -> Decimal | None:
    """ChatOpenRouter places the total USD charge beside its usage metadata."""
    try:
        amount = Decimal(str(message.response_metadata.get("cost")))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and amount >= 0 else None


class AgentSettings(BaseSettings):
    """Keys are read only by the server. A configured key alone never enables spend."""

    model_config = SettingsConfigDict(hide_input_in_errors=True)
    model_provider: Literal["scripted", "openrouter"] = "scripted"
    inference_daily_limit_usd: Decimal = Field(default=Decimal("1.00"), ge=0, allow_inf_nan=False)
    model_id: str = Field(default=DEFAULT_MODEL, min_length=1)
    openrouter_api_key: SecretStr | None = None
    model_reasoning: Literal["disabled", "low", "medium", "high"] = "low"
    model_timeout_seconds: int = Field(default=45, ge=1, le=90)
    model_output_tokens: int = Field(default=8000, ge=64, le=16000)
    turn_timeout_seconds: int = Field(default=90, ge=5, le=100)


class ScriptedChat(BaseChatModel):
    """Runs the calls a test wrote into the customer's message, then acknowledges it.

    It never interprets language. `[[tool {json}]]` in the latest message is run as written, with
    "$message" standing for that message's id. `[[wait {"seconds": 5}]]` holds the turn open, so a
    test can interrupt it. Says nothing about how Otto behaves.
    """

    plan: list[Data]
    model_name: str = "otto-fixture"

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> Any:
        return {"ls_provider": "scripted", "ls_model_name": self.model_name}

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        return self.bind()

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        done = sum(isinstance(m, AIMessage) for m in messages)
        if done >= len(self.plan):
            raise ValueError("The scripted plan was refused")
        if self.plan[done]["name"] == "wait":
            time.sleep(self.plan.pop(done)["args"]["seconds"])
        call = {**self.plan[done], "id": uuid4().hex, "type": "tool_call"}
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content="", tool_calls=[call]))]
        )


def scripted_plan(case: Data) -> list[Data]:
    last = next((m for m in reversed(messages(case)) if m.get("inbound")), None)
    asked = any(r["kind"] == "customer" for r in case["reasons"])
    plan = []
    if asked and last:
        for name, raw in re.findall(r"\[\[(\w+) (\{.*?\})\]\]", last["body"], re.DOTALL):
            plan.append(
                {"name": name, "args": json.loads(raw.replace('"$message"', str(last["id"])))}
            )
    if plan and plan[-1]["name"] in ("reply", "stay_quiet"):
        return noted(plan)
    due = [
        f
        for f in active(case, "follow_ups")
        if dt(f["check_at"]) <= dt(case["now"]) and not f.get("blocked")
    ]
    if due:
        channel = due[0]["channel"]
        keeps = [f["id"] for f in due if f["channel"] == channel]
        body = "[scripted] Here is the update you were promised."
        plan.append(
            {"name": "reply", "args": {"body": body, "channel": channel, "keeps_follow_ups": keeps}}
        )
    elif asked or any(r["kind"] == "answer" for r in case["reasons"]):
        body = (
            "[scripted] Your message has been read."
            if asked
            else "[scripted] Dispatch has answered."
        )
        plan.append({"name": "reply", "args": {"body": body, "channel": reply_channel(case)}})
    else:
        plan.append({"name": "stay_quiet", "args": {"reason": "[scripted] Nothing to add."}})
    return noted(plan)


def noted(plan: list[Data]) -> list[Data]:
    if plan[-1]["name"] == "reply":
        plan[-1]["args"].setdefault("so_far", "[scripted] Nothing to record.")
    return plan


def build_model(settings: AgentSettings, case: Data) -> BaseChatModel:
    """A failed live request never switches models."""
    if settings.model_provider == "scripted":
        return ScriptedChat(plan=scripted_plan(case))
    if not settings.openrouter_api_key:
        raise ValueError("OpenRouter mode requires OPENROUTER_API_KEY")
    effort = "none" if settings.model_reasoning == "disabled" else settings.model_reasoning
    return ChatOpenRouter(
        model=settings.model_id,
        api_key=settings.openrouter_api_key,
        timeout=settings.model_timeout_seconds * 1000,
        max_tokens=settings.model_output_tokens,
        # The portal retries whole turns. Turn off the SDK's own retries and backoff.
        max_retries=0,
        model_kwargs={"retries": None},
        openrouter_provider={"max_price": MAX_PRICE},
        reasoning={"effort": effort},
        temperature=0,
    )

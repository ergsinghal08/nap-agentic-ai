
from dataclasses import dataclass, field
from typing import Any, Literal

from agents import AgentHooks, RunContextWrapper


class RequestLimitExceeded(RuntimeError):
    """Raised when a request exceeds an agent or tool call limit."""

    def __init__(
        self,
        message: str,
        *,
        limit_kind: Literal["model", "tool"],
    ) -> None:
        super().__init__(message)
        self.limit_kind = limit_kind


@dataclass
class RequestLimits:
    max_model_calls_per_agent: int = 5
    max_calls_per_tool: int = 3


@dataclass
class RequestUsage:
    limits: RequestLimits = field(default_factory=RequestLimits)
    model_calls: dict[str, int] = field(default_factory=dict)
    tool_calls: dict[str, int] = field(default_factory=dict)

    def record_model_call(self, agent_name: str) -> None:
        current = self.model_calls.get(agent_name, 0)

        if current >= self.limits.max_model_calls_per_agent:
            raise RequestLimitExceeded(
                f"{agent_name} exceeded its model-call limit "
                f"({self.limits.max_model_calls_per_agent}).",
                limit_kind="model",
            )

        self.model_calls[agent_name] = current + 1

    def record_tool_call(self, tool_name: str) -> None:
        current = self.tool_calls.get(tool_name, 0)

        if current >= self.limits.max_calls_per_tool:
            raise RequestLimitExceeded(
                f"{tool_name} exceeded its tool-call limit "
                f"({self.limits.max_calls_per_tool}).",
                limit_kind="tool",
            )

        self.tool_calls[tool_name] = current + 1


class RequestLimitHooks(AgentHooks[Any]):
    def __init__(self, agent_name: str, count_tools: bool = False):
        self.agent_name = agent_name
        self.count_tools = count_tools

    async def on_llm_start(
        self,
        context: RunContextWrapper[Any],
        agent: Any,
        system_prompt: str | None,
        input_items: list[Any],
    ) -> None:
        context.context.usage.record_model_call(self.agent_name)

    async def on_tool_start(
        self,
        context: RunContextWrapper[Any],
        agent: Any,
        tool: Any,
    ) -> None:
        if self.count_tools:
            context.context.usage.record_tool_call(tool.name)

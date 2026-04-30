"""Base classes for tools and the tool registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable


Approver = Callable[[str, str], bool]
"""A callable that asks the user to approve an action.

Signature: ``approver(tool_name, summary) -> bool``.
"""


@dataclass
class ToolResult:
    """Outcome of a tool invocation."""

    content: str
    is_error: bool = False
    metadata: dict[str, Any] | None = None

    def to_message(self) -> str:
        prefix = "[error] " if self.is_error else ""
        return prefix + self.content


class Tool:
    """Base class for tools the agent can invoke.

    Subclasses set ``name``, ``description``, ``parameters`` (JSON Schema), and
    implement :meth:`run`.
    """

    name: str = ""
    description: str = ""
    parameters: dict[str, Any] = {"type": "object", "properties": {}}
    requires_approval: bool = False

    def __init__(self, approver: Approver | None = None) -> None:
        self.approver = approver

    def schema(self) -> dict[str, Any]:
        """Return the Ollama/OpenAI-style tool schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def summary(self, args: dict[str, Any]) -> str:
        """One-line preview shown to the user before execution."""
        return f"{self.name}({', '.join(f'{k}={v!r}' for k, v in args.items())})"

    def maybe_approve(self, args: dict[str, Any]) -> bool:
        if not self.requires_approval or self.approver is None:
            return True
        return self.approver(self.name, self.summary(args))

    def run(self, **kwargs: Any) -> ToolResult:  # pragma: no cover - abstract
        raise NotImplementedError


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if not tool.name:
            raise ValueError("Tool must define a name")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def __iter__(self) -> Iterable[Tool]:
        return iter(self._tools.values())

    def schemas(self) -> list[dict[str, Any]]:
        return [t.schema() for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools.keys())

"""In-session todo list tool.

Lets the model track progress on multi-step tasks. State lives on the agent
so it persists across calls within a session.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tehalka.tools.base import Tool, ToolResult


VALID_STATUSES = {"pending", "in_progress", "completed"}


@dataclass
class TodoStore:
    items: list[dict[str, str]] = field(default_factory=list)

    def replace(self, items: list[dict[str, str]]) -> None:
        self.items = items

    def render(self) -> str:
        if not self.items:
            return "(no todos)"
        icons = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}
        return "\n".join(
            f"  {icons.get(t['status'], '[?]')} {t['content']}" for t in self.items
        )


class TodoWriteTool(Tool):
    name = "todo_write"
    description = (
        "Create or replace the agent's working todo list for the current "
        "session. Use this for multi-step tasks. Each item has 'content' and "
        "'status' (pending|in_progress|completed). At most one item should be "
        "in_progress at a time."
    )
    parameters = {
        "type": "object",
        "properties": {
            "todos": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string"},
                        "status": {
                            "type": "string",
                            "enum": sorted(VALID_STATUSES),
                        },
                    },
                    "required": ["content", "status"],
                },
            }
        },
        "required": ["todos"],
    }

    def __init__(self, approver: Any = None) -> None:
        super().__init__(approver=approver)
        self.store = TodoStore()

    def run(self, todos: list[dict[str, str]]) -> ToolResult:
        cleaned: list[dict[str, str]] = []
        for t in todos:
            content = (t.get("content") or "").strip()
            status = (t.get("status") or "pending").strip()
            if not content:
                continue
            if status not in VALID_STATUSES:
                status = "pending"
            cleaned.append({"content": content, "status": status})
        self.store.replace(cleaned)
        return ToolResult("Todos updated:\n" + self.store.render())

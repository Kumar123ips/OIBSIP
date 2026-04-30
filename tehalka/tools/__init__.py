"""Tool registry for Tehalka."""

from __future__ import annotations

from tehalka.tools.base import Tool, ToolResult, ToolRegistry
from tehalka.tools.file_tools import (
    ReadFileTool,
    WriteFileTool,
    EditFileTool,
    ListDirTool,
)
from tehalka.tools.bash_tool import BashTool
from tehalka.tools.search_tools import GrepTool, SearchFilesTool
from tehalka.tools.project_tool import ScaffoldProjectTool
from tehalka.tools.todo_tool import TodoWriteTool
from tehalka.tools.misc_tools import FetchUrlTool, FinishTool


def build_default_registry(approver=None) -> ToolRegistry:
    reg = ToolRegistry()
    for tool in (
        ReadFileTool(),
        WriteFileTool(approver=approver),
        EditFileTool(approver=approver),
        ListDirTool(),
        BashTool(approver=approver),
        GrepTool(),
        SearchFilesTool(),
        ScaffoldProjectTool(approver=approver),
        TodoWriteTool(),
        FetchUrlTool(),
        FinishTool(),
    ):
        reg.register(tool)
    return reg


__all__ = [
    "Tool",
    "ToolResult",
    "ToolRegistry",
    "build_default_registry",
]

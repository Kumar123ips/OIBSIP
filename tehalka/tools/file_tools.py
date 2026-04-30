"""File-system tools: read, write, edit, list."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from tehalka.tools.base import Tool, ToolResult


MAX_READ_BYTES = 256 * 1024
MAX_LIST_ENTRIES = 500


def _resolve(path: str) -> Path:
    return Path(path).expanduser().resolve()


class ReadFileTool(Tool):
    name = "read_file"
    description = (
        "Read a UTF-8 text file from disk and return its contents with line "
        "numbers. Use this before editing any existing file."
    )
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Absolute or relative file path."},
            "offset": {
                "type": "integer",
                "description": "1-based line to start reading from.",
                "minimum": 1,
            },
            "limit": {
                "type": "integer",
                "description": "Maximum lines to return (default 2000).",
                "minimum": 1,
            },
        },
        "required": ["path"],
    }

    def run(self, path: str, offset: int = 1, limit: int = 2000) -> ToolResult:
        p = _resolve(path)
        if not p.exists():
            return ToolResult(f"File not found: {p}", is_error=True)
        if p.is_dir():
            return ToolResult(f"Path is a directory: {p}", is_error=True)
        try:
            data = p.read_bytes()
        except OSError as e:
            return ToolResult(f"Cannot read file: {e}", is_error=True)
        if len(data) > MAX_READ_BYTES:
            return ToolResult(
                f"File too large ({len(data)} bytes); refusing to read more "
                f"than {MAX_READ_BYTES}.",
                is_error=True,
            )
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return ToolResult(
                f"File is not valid UTF-8 ({len(data)} bytes).", is_error=True
            )

        lines = text.splitlines()
        start = max(0, offset - 1)
        end = min(len(lines), start + limit)
        out = []
        for i in range(start, end):
            out.append(f"{i + 1:6d}\t{lines[i]}")
        if not out:
            return ToolResult(f"(empty file or empty range) {p}")
        header = f"# {p} ({len(lines)} lines)"
        return ToolResult(header + "\n" + "\n".join(out))


class WriteFileTool(Tool):
    name = "write_file"
    description = (
        "Create a new file or overwrite an existing one with the given content. "
        "Parent directories are created automatically."
    )
    requires_approval = True
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
    }

    def summary(self, args: dict[str, Any]) -> str:
        size = len(args.get("content", ""))
        return f"write_file -> {args.get('path')} ({size} chars)"

    def run(self, path: str, content: str) -> ToolResult:
        p = _resolve(path)
        if not self.maybe_approve({"path": str(p), "content": content}):
            return ToolResult("User declined write_file.", is_error=True)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        except OSError as e:
            return ToolResult(f"Failed to write {p}: {e}", is_error=True)
        return ToolResult(f"Wrote {len(content)} chars to {p}")


class EditFileTool(Tool):
    name = "edit_file"
    description = (
        "Replace exactly one occurrence of ``old_text`` with ``new_text`` in "
        "a file. The old_text must appear exactly once. Use replace_all=true "
        "to replace every occurrence."
    )
    requires_approval = True
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "old_text": {"type": "string"},
            "new_text": {"type": "string"},
            "replace_all": {"type": "boolean"},
        },
        "required": ["path", "old_text", "new_text"],
    }

    def summary(self, args: dict[str, Any]) -> str:
        return (
            f"edit_file {args.get('path')} "
            f"(replace_all={args.get('replace_all', False)})"
        )

    def run(
        self,
        path: str,
        old_text: str,
        new_text: str,
        replace_all: bool = False,
    ) -> ToolResult:
        p = _resolve(path)
        if not p.exists():
            return ToolResult(f"File not found: {p}", is_error=True)
        if not self.maybe_approve(
            {"path": str(p), "old_text": old_text[:60], "new_text": new_text[:60]}
        ):
            return ToolResult("User declined edit_file.", is_error=True)
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return ToolResult(f"Cannot read {p}: {e}", is_error=True)

        count = text.count(old_text)
        if count == 0:
            return ToolResult(
                "old_text not found. Read the file again and adjust your patch.",
                is_error=True,
            )
        if count > 1 and not replace_all:
            return ToolResult(
                f"old_text appears {count} times; pass replace_all=true or add "
                "more surrounding context to make the match unique.",
                is_error=True,
            )

        if replace_all:
            new = text.replace(old_text, new_text)
        else:
            new = text.replace(old_text, new_text, 1)

        try:
            p.write_text(new, encoding="utf-8")
        except OSError as e:
            return ToolResult(f"Failed to write {p}: {e}", is_error=True)

        return ToolResult(
            f"Edited {p}: replaced {count if replace_all else 1} occurrence(s)."
        )


class ListDirTool(Tool):
    name = "list_dir"
    description = "List entries in a directory (non-recursive by default)."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "recursive": {"type": "boolean"},
        },
        "required": ["path"],
    }

    def run(self, path: str, recursive: bool = False) -> ToolResult:
        p = _resolve(path)
        if not p.exists():
            return ToolResult(f"Path not found: {p}", is_error=True)
        if not p.is_dir():
            return ToolResult(f"Not a directory: {p}", is_error=True)

        entries: list[str] = []
        if recursive:
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__"}]
                for d in dirs:
                    rel = os.path.relpath(os.path.join(root, d), p)
                    entries.append(f"d  {rel}/")
                for f in files:
                    rel = os.path.relpath(os.path.join(root, f), p)
                    entries.append(f"f  {rel}")
                if len(entries) >= MAX_LIST_ENTRIES:
                    entries.append(f"... (truncated at {MAX_LIST_ENTRIES})")
                    break
        else:
            try:
                for child in sorted(p.iterdir()):
                    kind = "d" if child.is_dir() else "f"
                    suffix = "/" if child.is_dir() else ""
                    entries.append(f"{kind}  {child.name}{suffix}")
            except OSError as e:
                return ToolResult(f"Cannot list {p}: {e}", is_error=True)

        if not entries:
            return ToolResult(f"(empty) {p}")
        return ToolResult(f"# {p}\n" + "\n".join(entries))

"""Search tools: grep and filename glob."""

from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path

from tehalka.tools.base import Tool, ToolResult


SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
MAX_HITS = 200


class GrepTool(Tool):
    name = "grep"
    description = (
        "Search for a regex pattern across files under a directory. Returns "
        "matching ``path:line:content`` rows."
    )
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "Python regex."},
            "path": {"type": "string", "description": "Directory to search in."},
            "include": {
                "type": "string",
                "description": "Optional filename glob (e.g. '*.py').",
            },
            "ignore_case": {"type": "boolean"},
        },
        "required": ["pattern"],
    }

    def run(
        self,
        pattern: str,
        path: str = ".",
        include: str | None = None,
        ignore_case: bool = False,
    ) -> ToolResult:
        try:
            flags = re.IGNORECASE if ignore_case else 0
            regex = re.compile(pattern, flags)
        except re.error as e:
            return ToolResult(f"Invalid regex: {e}", is_error=True)

        root = Path(path).expanduser().resolve()
        if not root.exists():
            return ToolResult(f"Path not found: {root}", is_error=True)

        hits: list[str] = []
        files_scanned = 0
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in files:
                if include and not fnmatch.fnmatch(fname, include):
                    continue
                fpath = Path(dirpath) / fname
                files_scanned += 1
                try:
                    with fpath.open("r", encoding="utf-8", errors="ignore") as fh:
                        for lineno, line in enumerate(fh, 1):
                            if regex.search(line):
                                rel = fpath.relative_to(root)
                                hits.append(f"{rel}:{lineno}:{line.rstrip()}")
                                if len(hits) >= MAX_HITS:
                                    break
                except OSError:
                    continue
                if len(hits) >= MAX_HITS:
                    break
            if len(hits) >= MAX_HITS:
                break

        if not hits:
            return ToolResult(
                f"No matches for /{pattern}/ in {root} (scanned {files_scanned} files)."
            )
        suffix = ""
        if len(hits) >= MAX_HITS:
            suffix = f"\n...[truncated at {MAX_HITS} hits]"
        return ToolResult("\n".join(hits) + suffix)


class SearchFilesTool(Tool):
    name = "search_files"
    description = "Find files matching a filename glob (e.g. '**/*.py')."
    parameters = {
        "type": "object",
        "properties": {
            "glob": {"type": "string"},
            "path": {"type": "string"},
        },
        "required": ["glob"],
    }

    def run(self, glob: str, path: str = ".") -> ToolResult:
        root = Path(path).expanduser().resolve()
        if not root.exists():
            return ToolResult(f"Path not found: {root}", is_error=True)
        results: list[str] = []
        for match in root.rglob(glob):
            if any(part in SKIP_DIRS for part in match.parts):
                continue
            results.append(str(match.relative_to(root)))
            if len(results) >= MAX_HITS:
                results.append(f"...[truncated at {MAX_HITS}]")
                break
        if not results:
            return ToolResult(f"No files matching {glob} under {root}.")
        return ToolResult("\n".join(results))

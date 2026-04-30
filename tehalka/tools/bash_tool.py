"""Bash execution tool with timeout and approval gates."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from typing import Any

from tehalka.tools.base import Tool, ToolResult


# Patterns we never auto-run, even with approval, without an explicit warning.
DANGEROUS_PATTERNS = [
    re.compile(r"\brm\s+-rf?\s+/\s*$"),
    re.compile(r"\brm\s+-rf?\s+~\s*$"),
    re.compile(r":\(\)\s*\{"),  # fork bomb
    re.compile(r"\bdd\s+if=.*of=/dev/[sh]d"),
    re.compile(r"\bmkfs\."),
    re.compile(r">\s*/dev/[sh]d"),
]

MAX_OUTPUT = 64 * 1024


class BashTool(Tool):
    name = "bash"
    description = (
        "Execute a shell command and return its combined stdout/stderr. "
        "Use this to run tests, install packages, scaffold project files via "
        "CLI tools, inspect git status, etc. Avoid long-running interactive "
        "commands."
    )
    requires_approval = True
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to run."},
            "cwd": {"type": "string", "description": "Working directory."},
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds (default 120).",
                "minimum": 1,
                "maximum": 1800,
            },
        },
        "required": ["command"],
    }

    def summary(self, args: dict[str, Any]) -> str:
        cmd = args.get("command", "")
        if len(cmd) > 100:
            cmd = cmd[:97] + "..."
        cwd = args.get("cwd")
        return f"$ {cmd}" + (f"   (in {cwd})" if cwd else "")

    def _is_dangerous(self, command: str) -> str | None:
        for pat in DANGEROUS_PATTERNS:
            if pat.search(command):
                return pat.pattern
        return None

    def run(
        self,
        command: str,
        cwd: str | None = None,
        timeout: int = 120,
    ) -> ToolResult:
        danger = self._is_dangerous(command)
        if danger:
            return ToolResult(
                f"Refusing to run a destructive command (matched pattern: {danger}).",
                is_error=True,
            )
        if not self.maybe_approve({"command": command, "cwd": cwd}):
            return ToolResult("User declined bash command.", is_error=True)

        workdir = os.path.expanduser(cwd) if cwd else os.getcwd()
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                f"Command timed out after {timeout}s: {command}", is_error=True
            )
        except OSError as e:
            return ToolResult(f"Failed to execute: {e}", is_error=True)

        out = (proc.stdout or "") + (proc.stderr or "")
        if len(out) > MAX_OUTPUT:
            out = out[:MAX_OUTPUT] + f"\n...[truncated {len(out) - MAX_OUTPUT} bytes]"
        body = (
            f"$ {command}\n"
            f"(exit={proc.returncode}, cwd={workdir})\n"
            f"---\n{out.rstrip()}"
        )
        return ToolResult(body, is_error=proc.returncode != 0)


# Defensive: ensure shlex is imported even if unused, to keep linters happy.
_ = shlex

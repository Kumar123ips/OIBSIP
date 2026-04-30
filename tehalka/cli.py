"""Command-line entry point for Tehalka."""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML

from tehalka import __version__
from tehalka.agent import Agent
from tehalka.config import Config
from tehalka.history import get_history
from tehalka.llm import OllamaClient
from tehalka.session import (
    Session,
    delete_session,
    list_sessions,
    rename_session,
)
from tehalka.tools import build_default_registry
from tehalka.ui import (
    confirm,
    console,
    print_assistant_md,
    print_banner,
    print_error,
    print_help,
    print_info,
    print_sessions_table,
    print_tool_call,
    print_tool_result,
    print_warn,
)


# ---------------------------------------------------------------------------
# argument parser
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="tehalka",
        description=(
            "Tehalka - an AI coding agent in your terminal. "
            "Powered by gpt-oss:20b via the CCIL Ollama gateway."
        ),
    )
    p.add_argument("-v", "--version", action="version", version=f"tehalka {__version__}")
    p.add_argument("--model", help="Override model (default: gpt-oss:20b).")
    p.add_argument("--gateway", help="Override gateway URL.")
    p.add_argument(
        "--auto", action="store_true", help="Auto-approve all tool calls."
    )
    p.add_argument(
        "-r", "--resume", metavar="ID",
        help="Resume a saved session by id (use 'last' for the most recent).",
    )
    p.add_argument(
        "-p", "--prompt", metavar="TEXT",
        help="Run a single prompt non-interactively and exit.",
    )

    sub = p.add_subparsers(dest="command")

    sub.add_parser("sessions", help="List saved sessions")
    pr = sub.add_parser("rename", help="Rename a session")
    pr.add_argument("id")
    pr.add_argument("title", nargs="+")

    pd = sub.add_parser("delete", help="Delete a session")
    pd.add_argument("id")

    sub.add_parser("config", help="Show effective configuration")

    return p


# ---------------------------------------------------------------------------
# top-level dispatchers
# ---------------------------------------------------------------------------
def cmd_sessions() -> int:
    print_sessions_table(list_sessions())
    return 0


def cmd_rename(session_id: str, new_title: str) -> int:
    if rename_session(session_id, new_title):
        print_info(f"renamed {session_id} -> {new_title}")
        return 0
    print_error(f"session not found: {session_id}")
    return 1


def cmd_delete(session_id: str) -> int:
    if delete_session(session_id):
        print_info(f"deleted {session_id}")
        return 0
    print_error(f"session not found: {session_id}")
    return 1


def cmd_config(cfg: Config) -> int:
    console.print(
        {
            "gateway": cfg.gateway,
            "model": cfg.model,
            "temperature": cfg.temperature,
            "auto_approve": cfg.auto_approve,
            "max_tool_iterations": cfg.max_tool_iterations,
        }
    )
    return 0


# ---------------------------------------------------------------------------
# REPL
# ---------------------------------------------------------------------------
class Repl:
    def __init__(self, cfg: Config, session: Session) -> None:
        self.cfg = cfg
        self.session = session
        self.client = OllamaClient(
            gateway=cfg.gateway,
            model=cfg.model,
            api_key=cfg.api_key,
            extra_headers=cfg.extra_headers,
        )
        self.registry = build_default_registry(approver=self._approve)
        self.agent = Agent(
            config=cfg,
            client=self.client,
            registry=self.registry,
            session=session,
            on_tool_call=print_tool_call,
            on_tool_result=print_tool_result,
        )
        self.prompt_session: PromptSession = PromptSession(history=get_history())

    # -- approvals ---------------------------------------------------------
    def _approve(self, tool_name: str, summary: str) -> bool:
        if self.cfg.auto_approve:
            print_info(f"[auto] {tool_name}: {summary}")
            return True
        return confirm(f"approve [bold]{tool_name}[/bold]: {summary}?")

    # -- slash commands ----------------------------------------------------
    def handle_slash(self, line: str) -> bool:
        """Handle a slash command. Return True to continue, False to exit."""
        parts = line.strip().split(maxsplit=1)
        cmd = parts[0]
        rest = parts[1] if len(parts) > 1 else ""

        if cmd in {"/exit", "/quit"}:
            return False
        if cmd == "/help":
            print_help()
        elif cmd == "/sessions":
            print_sessions_table(list_sessions())
        elif cmd == "/new":
            self.session.save()
            self.session = Session(
                title=rest or "untitled",
                cwd=os.getcwd(),
                model=self.cfg.model,
            )
            self.agent.session = self.session
            print_info(f"new session: {self.session.id}")
        elif cmd == "/resume":
            if not rest:
                print_error("usage: /resume <id|last>")
            else:
                self._resume(rest)
        elif cmd == "/rename":
            try:
                sid, title = rest.split(maxsplit=1)
            except ValueError:
                print_error("usage: /rename <id> <title>")
            else:
                cmd_rename(sid, title)
        elif cmd == "/delete":
            if not rest:
                print_error("usage: /delete <id>")
            else:
                cmd_delete(rest)
        elif cmd == "/clear":
            self.session.messages = [
                m for m in self.session.messages if m.get("role") == "system"
            ]
            self.session.save()
            print_info("conversation cleared")
        elif cmd == "/cwd":
            if rest:
                target = Path(rest).expanduser().resolve()
                if not target.is_dir():
                    print_error(f"not a directory: {target}")
                else:
                    os.chdir(target)
                    self.session.cwd = str(target)
                    print_info(f"cwd -> {target}")
            else:
                print_info(f"cwd = {os.getcwd()}")
        elif cmd == "/model":
            if not rest:
                print_info(f"model = {self.cfg.model}")
            else:
                self.cfg.model = rest
                self.client.model = rest
                self.session.model = rest
                print_info(f"model -> {rest}")
        elif cmd == "/auto":
            if rest in {"on", "1", "true"}:
                self.cfg.auto_approve = True
                print_warn("auto-approve ON: tool calls will run without prompting")
            elif rest in {"off", "0", "false"}:
                self.cfg.auto_approve = False
                print_info("auto-approve OFF")
            else:
                print_info(f"auto_approve = {self.cfg.auto_approve}")
        elif cmd == "/tools":
            for t in self.registry:
                console.print(f"  [yellow]{t.name}[/yellow] - {t.description}")
        elif cmd == "/todos":
            todo = self.registry.get("todo_write")
            if todo is None:
                print_info("no todo tool registered")
            else:
                console.print(todo.store.render())  # type: ignore[attr-defined]
        elif cmd == "/save":
            self.session.save()
            print_info(f"saved -> {self.session.path}")
        elif cmd.startswith("/!"):
            shell_cmd = (cmd[2:] + " " + rest).strip()
            self._run_shell(shell_cmd)
        else:
            print_error(f"unknown command: {cmd}  (try /help)")
        return True

    def _resume(self, ident: str) -> None:
        try:
            if ident == "last":
                latest = Session.latest()
                if latest is None:
                    print_error("no previous sessions")
                    return
                self.session = latest
            else:
                self.session = Session.load(ident)
        except FileNotFoundError:
            print_error(f"session not found: {ident}")
            return
        self.agent.session = self.session
        print_info(
            f"resumed {self.session.id} ({len(self.session.messages)} messages)"
        )

    def _run_shell(self, cmd: str) -> None:
        if not cmd:
            print_error("usage: /!<command>")
            return
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
            out = (r.stdout or "") + (r.stderr or "")
            console.print(out.rstrip() or f"(exit={r.returncode})")
        except subprocess.TimeoutExpired:
            print_error("command timed out")

    # -- main loop ---------------------------------------------------------
    def run(self) -> int:
        print_banner(self.cfg.model, self.cfg.gateway, os.getcwd())
        if not self.client.health():
            print_warn(
                "gateway health check failed - check connectivity and "
                "TEHALKA_API_KEY. You can still try sending prompts."
            )
        else:
            print_info("gateway ok")

        while True:
            try:
                line = self.prompt_session.prompt(
                    HTML("<ansibrightmagenta>›</ansibrightmagenta> ")
                )
            except (EOFError, KeyboardInterrupt):
                console.print()
                break
            line = line.strip()
            if not line:
                continue
            if line.startswith("/"):
                if not self.handle_slash(line):
                    break
                continue
            self._chat(line)

        self.session.save()
        print_info(f"session saved as {self.session.id}")
        return 0

    def _chat(self, user_text: str) -> None:
        try:
            text = self.agent.turn(user_text)
        except RuntimeError as e:
            print_error(str(e))
            return
        except KeyboardInterrupt:
            print_warn("interrupted")
            return
        if text:
            print_assistant_md(text)


# ---------------------------------------------------------------------------
# main entry
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    cfg = Config.load()
    if args.model:
        cfg.model = args.model
    if args.gateway:
        cfg.gateway = args.gateway
    if args.auto:
        cfg.auto_approve = True

    if args.command == "sessions":
        return cmd_sessions()
    if args.command == "rename":
        return cmd_rename(args.id, " ".join(args.title))
    if args.command == "delete":
        return cmd_delete(args.id)
    if args.command == "config":
        return cmd_config(cfg)

    # Resolve session.
    if args.resume:
        try:
            session = (
                Session.latest() if args.resume == "last" else Session.load(args.resume)
            )
            if session is None:
                print_error("no previous sessions")
                return 1
        except FileNotFoundError:
            print_error(f"session not found: {args.resume}")
            return 1
    else:
        session = Session(
            title="untitled",
            cwd=os.getcwd(),
            model=cfg.model,
        )

    repl = Repl(cfg, session)

    if args.prompt:
        try:
            text = repl.agent.turn(args.prompt)
        except RuntimeError as e:
            print_error(str(e))
            return 2
        if text:
            print_assistant_md(text)
        repl.session.save()
        return 0

    return repl.run()


# Keep shlex imported for future shell-arg parsing helpers.
_ = shlex


if __name__ == "__main__":
    sys.exit(main())

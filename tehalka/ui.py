"""Rich-powered UI helpers.

Centralises all user-facing output so the rest of the codebase stays plain.
"""

from __future__ import annotations

from typing import Iterable

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text


console = Console()


BANNER = r"""
[bold magenta]   _____      _           _ _         [/]
[bold magenta]  |_   _|__  | |__   __ _| | | ____ _ [/]
[bold magenta]    | |/ _ \ | '_ \ / _` | | |/ / _` |[/]
[bold magenta]    | |  __/ | | | | (_| | |   < (_| |[/]
[bold magenta]    |_|\___| |_| |_|\__,_|_|_|\_\__,_|[/]
"""


def print_banner(model: str, gateway: str, cwd: str) -> None:
    console.print(BANNER)
    console.print(
        Panel(
            Text.from_markup(
                f"[bold]Tehalka[/bold] - AI coding agent in your terminal\n"
                f"model: [cyan]{model}[/cyan]   gateway: [dim]{gateway}[/dim]\n"
                f"cwd: [yellow]{cwd}[/yellow]\n"
                f"\nType [green]/help[/green] for commands, "
                f"[green]/exit[/green] to quit."
            ),
            border_style="magenta",
            title="welcome",
        )
    )


def print_user(text: str) -> None:
    console.print(Panel(text, title="you", border_style="cyan"))


def print_assistant_md(text: str) -> None:
    if not text.strip():
        return
    console.print(Panel(Markdown(text), title="tehalka", border_style="green"))


def stream_assistant(chunks: Iterable[str]) -> str:
    """Print streaming text live; return the full accumulated string."""
    buffer: list[str] = []
    console.print("[bold green]tehalka[/bold green] ", end="")
    for ch in chunks:
        if not ch:
            continue
        buffer.append(ch)
        console.print(ch, end="", markup=False, highlight=False)
    console.print()
    return "".join(buffer)


def print_tool_call(name: str, summary: str) -> None:
    console.print(f"[dim]→[/dim] [bold yellow]{name}[/bold yellow]  [dim]{summary}[/dim]")


def print_tool_result(name: str, result: str, is_error: bool) -> None:
    style = "red" if is_error else "blue"
    title = f"{name} (error)" if is_error else name
    snippet = result if len(result) < 4000 else result[:4000] + "\n...[truncated]"
    console.print(Panel(snippet, title=title, border_style=style))


def print_code(code: str, lang: str = "python", theme: str = "monokai") -> None:
    console.print(Syntax(code, lang, theme=theme, line_numbers=True))


def print_error(msg: str) -> None:
    console.print(f"[bold red]error:[/bold red] {msg}")


def print_info(msg: str) -> None:
    console.print(f"[dim]i[/dim] {msg}")


def print_warn(msg: str) -> None:
    console.print(f"[bold yellow]![/bold yellow] {msg}")


def print_sessions_table(rows: list[dict]) -> None:
    if not rows:
        console.print("[dim]no sessions yet[/dim]")
        return
    table = Table(title="sessions", show_lines=False)
    table.add_column("id", style="cyan")
    table.add_column("title")
    table.add_column("model", style="magenta")
    table.add_column("msgs", justify="right")
    table.add_column("updated", style="dim")
    table.add_column("cwd", style="yellow")
    for r in rows:
        table.add_row(
            r["id"],
            r["title"],
            r.get("model", ""),
            str(r["messages"]),
            r["updated_at"],
            r["cwd"],
        )
    console.print(table)


def print_help() -> None:
    table = Table(title="slash commands", show_header=False)
    table.add_column("cmd", style="green")
    table.add_column("what it does")
    rows = [
        ("/help", "show this help"),
        ("/exit, /quit", "leave Tehalka (Ctrl-D also works)"),
        ("/new [title]", "start a fresh session (optionally titled)"),
        ("/sessions", "list saved sessions"),
        ("/resume <id>", "resume a previous session by id"),
        ("/rename <id> <title>", "rename a session"),
        ("/delete <id>", "delete a session"),
        ("/clear", "clear in-memory chat (keep session file)"),
        ("/cwd [path]", "show or change working directory"),
        ("/model <name>", "switch model on the fly"),
        ("/auto on|off", "toggle auto-approve for tool calls"),
        ("/tools", "list registered tools"),
        ("/todos", "show current task list"),
        ("/save", "force-save the current session"),
        ("/!cmd", "run a shell command directly (no AI)"),
    ]
    for c, d in rows:
        table.add_row(c, d)
    console.print(table)


def confirm(prompt: str) -> bool:
    """Yes/No prompt that defaults to no."""
    answer = console.input(f"[bold yellow]?[/bold yellow] {prompt} [y/N] ").strip().lower()
    return answer in {"y", "yes"}

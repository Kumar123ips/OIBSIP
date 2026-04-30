"""Persistent prompt history (the line-edit kind).

Each line entered by the user at the REPL is appended to
``~/.tehalka/history.txt`` so that prompt_toolkit can offer up-arrow
recall across sessions.
"""

from __future__ import annotations

from prompt_toolkit.history import FileHistory

from tehalka.config import HISTORY_PATH


def get_history() -> FileHistory:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.touch(exist_ok=True)
    return FileHistory(str(HISTORY_PATH))

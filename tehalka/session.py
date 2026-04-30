"""Session management.

A *session* is a JSON file under ``~/.tehalka/sessions/`` containing:

  {
    "id": "...",
    "created_at": "...",
    "updated_at": "...",
    "title": "user-given or auto",
    "cwd": "/path/where/started",
    "model": "gpt-oss:20b",
    "messages": [ {role, content, ...}, ... ],
    "todos": [...],
  }

Sessions support resume, list, delete, and rename. Messages list is the
authoritative chat history; the agent reads/writes it directly.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from tehalka.config import SESSIONS_DIR


def _ts() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = "untitled"
    cwd: str = field(default_factory=os.getcwd)
    model: str = ""
    created_at: str = field(default_factory=_ts)
    updated_at: str = field(default_factory=_ts)
    messages: list[dict[str, Any]] = field(default_factory=list)
    todos: list[dict[str, str]] = field(default_factory=list)

    @property
    def path(self) -> Path:
        return SESSIONS_DIR / f"{self.id}.json"

    def add_message(self, message: dict[str, Any]) -> None:
        self.messages.append(message)
        self.updated_at = _ts()

    def save(self) -> None:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, session_id: str) -> "Session":
        path = SESSIONS_DIR / f"{session_id}.json"
        if not path.exists():
            raise FileNotFoundError(f"No such session: {session_id}")
        data = json.loads(path.read_text())
        return cls(**data)

    @classmethod
    def latest(cls) -> "Session | None":
        sessions = list_sessions()
        if not sessions:
            return None
        return cls.load(sessions[0]["id"])


def list_sessions() -> list[dict[str, Any]]:
    """Return session metadata sorted by last-updated descending."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    out: list[dict[str, Any]] = []
    for f in SESSIONS_DIR.glob("*.json"):
        try:
            data = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        out.append(
            {
                "id": data.get("id", f.stem),
                "title": data.get("title", "untitled"),
                "cwd": data.get("cwd", ""),
                "model": data.get("model", ""),
                "messages": len(data.get("messages", [])),
                "updated_at": data.get("updated_at", ""),
                "created_at": data.get("created_at", ""),
            }
        )
    out.sort(key=lambda r: r.get("updated_at", ""), reverse=True)
    return out


def delete_session(session_id: str) -> bool:
    path = SESSIONS_DIR / f"{session_id}.json"
    if path.exists():
        path.unlink()
        return True
    return False


def rename_session(session_id: str, new_title: str) -> bool:
    try:
        s = Session.load(session_id)
    except FileNotFoundError:
        return False
    s.title = new_title
    s.updated_at = _ts()
    s.save()
    return True


# Touch ``time`` so ruff doesn't complain on a future refactor.
_ = time

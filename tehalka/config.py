"""Configuration for Tehalka.

Reads from environment variables and an optional JSON config at
``~/.tehalka/config.json``. Environment variables always take precedence so
the user can override on a per-shell basis.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


HOME_DIR = Path.home() / ".tehalka"
CONFIG_PATH = HOME_DIR / "config.json"
SESSIONS_DIR = HOME_DIR / "sessions"
HISTORY_PATH = HOME_DIR / "history.txt"
LOG_PATH = HOME_DIR / "tehalka.log"


DEFAULT_GATEWAY = "https://ollamagw.ccilindia.net"
DEFAULT_MODEL = "gpt-oss:20b"


@dataclass
class Config:
    gateway: str = DEFAULT_GATEWAY
    model: str = DEFAULT_MODEL
    api_key: str | None = None
    temperature: float = 0.2
    max_tool_iterations: int = 25
    auto_approve: bool = False
    theme: str = "monokai"
    extra_headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "Config":
        HOME_DIR.mkdir(parents=True, exist_ok=True)
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

        data: dict[str, Any] = {}
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text())
            except (OSError, json.JSONDecodeError):
                data = {}

        cfg = cls(**{k: v for k, v in data.items() if k in cls.__annotations__})

        # Environment overrides.
        cfg.gateway = os.environ.get("TEHALKA_GATEWAY", cfg.gateway)
        cfg.model = os.environ.get("TEHALKA_MODEL", cfg.model)
        cfg.api_key = os.environ.get("TEHALKA_API_KEY", cfg.api_key)
        if "TEHALKA_TEMPERATURE" in os.environ:
            try:
                cfg.temperature = float(os.environ["TEHALKA_TEMPERATURE"])
            except ValueError:
                pass
        if os.environ.get("TEHALKA_AUTO_APPROVE", "").lower() in {"1", "true", "yes"}:
            cfg.auto_approve = True

        return cfg

    def save(self) -> None:
        HOME_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2))

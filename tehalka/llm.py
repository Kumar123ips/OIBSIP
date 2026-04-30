"""Thin client for the Ollama-compatible gateway.

The CCIL gateway speaks the same protocol as ``ollama serve``. We use
``/api/chat`` with streaming JSON-line responses. Tool-calling is supported
natively when the model emits structured ``tool_calls`` in the assistant
message.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterator

import requests


@dataclass
class StreamChunk:
    """A single delta from the streaming chat endpoint."""

    content: str = ""
    tool_calls: list[dict[str, Any]] | None = None
    done: bool = False
    raw: dict[str, Any] | None = None


class OllamaClient:
    """Streaming Ollama chat client."""

    def __init__(
        self,
        gateway: str,
        model: str,
        api_key: str | None = None,
        extra_headers: dict[str, str] | None = None,
        timeout: int = 600,
    ) -> None:
        self.gateway = gateway.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.extra_headers = extra_headers or {}
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/x-ndjson",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self.extra_headers)
        return headers

    def health(self) -> bool:
        try:
            r = requests.get(f"{self.gateway}/api/tags", headers=self._headers(), timeout=10)
            return r.status_code < 500
        except requests.RequestException:
            return False

    def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
    ) -> Iterator[StreamChunk]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if tools:
            payload["tools"] = tools

        url = f"{self.gateway}/api/chat"
        with requests.post(
            url,
            headers=self._headers(),
            data=json.dumps(payload),
            stream=True,
            timeout=self.timeout,
        ) as resp:
            if resp.status_code >= 400:
                body = resp.text[:500]
                raise RuntimeError(
                    f"Gateway returned HTTP {resp.status_code}: {body}"
                )
            for raw_line in resp.iter_lines(decode_unicode=True):
                if not raw_line:
                    continue
                try:
                    obj = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                msg = obj.get("message") or {}
                yield StreamChunk(
                    content=msg.get("content", "") or "",
                    tool_calls=msg.get("tool_calls"),
                    done=bool(obj.get("done")),
                    raw=obj,
                )
                if obj.get("done"):
                    break

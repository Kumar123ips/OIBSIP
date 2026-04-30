"""Miscellaneous tools: HTTP fetch, finish."""

from __future__ import annotations

from typing import Any

import requests

from tehalka.tools.base import Tool, ToolResult


MAX_BODY = 64 * 1024


class FetchUrlTool(Tool):
    name = "fetch_url"
    description = (
        "HTTP GET a URL and return its (truncated) body. Use this for reading "
        "documentation pages, raw GitHub files, etc."
    )
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "timeout": {"type": "integer", "minimum": 1, "maximum": 60},
        },
        "required": ["url"],
    }

    def run(self, url: str, timeout: int = 20) -> ToolResult:
        if not (url.startswith("http://") or url.startswith("https://")):
            return ToolResult("Only http(s) URLs are supported.", is_error=True)
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": "tehalka/0.1"})
        except requests.RequestException as e:
            return ToolResult(f"Request failed: {e}", is_error=True)
        body = r.text or ""
        if len(body) > MAX_BODY:
            body = body[:MAX_BODY] + f"\n...[truncated {len(body) - MAX_BODY} chars]"
        return ToolResult(
            f"GET {url} -> {r.status_code} {r.reason}\n"
            f"Content-Type: {r.headers.get('Content-Type', '?')}\n"
            f"---\n{body}",
            is_error=r.status_code >= 400,
        )


class FinishTool(Tool):
    name = "finish"
    description = (
        "Signal that the user's request is complete. Provide a short summary "
        "of what was done. Only call this when there is nothing meaningful "
        "left to do."
    )
    parameters = {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
        },
        "required": ["summary"],
    }

    def run(self, summary: str) -> ToolResult:
        return ToolResult(
            summary, metadata={"finish": True}
        )

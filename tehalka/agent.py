"""The agent loop.

Glues together the LLM client, the tool registry, and the session.

For every user turn the agent:
1. Appends the user message to the session.
2. Streams an assistant reply, accumulating ``content`` and ``tool_calls``.
3. If the model asked for tools, executes them, appends ``tool`` messages
   with their output, and loops back to step 2.
4. Stops when the assistant produces a turn with no tool calls (or calls
   ``finish``), or when ``max_tool_iterations`` is exhausted.

The conversation transcript is saved on every turn so a crash never loses
context.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Callable

from tehalka.config import Config
from tehalka.llm import OllamaClient
from tehalka.prompts import system_prompt
from tehalka.session import Session
from tehalka.tools import ToolRegistry


class Agent:
    def __init__(
        self,
        config: Config,
        client: OllamaClient,
        registry: ToolRegistry,
        session: Session,
        on_text: Callable[[str], None] | None = None,
        on_tool_call: Callable[[str, str], None] | None = None,
        on_tool_result: Callable[[str, str, bool], None] | None = None,
    ) -> None:
        self.config = config
        self.client = client
        self.registry = registry
        self.session = session
        self.on_text = on_text or (lambda s: None)
        self.on_tool_call = on_tool_call or (lambda n, s: None)
        self.on_tool_result = on_tool_result or (lambda n, r, e: None)

    # ------------------------------------------------------------------
    # message construction
    # ------------------------------------------------------------------
    def _ensure_system_message(self) -> None:
        if self.session.messages and self.session.messages[0].get("role") == "system":
            return
        self.session.messages.insert(
            0,
            {"role": "system", "content": system_prompt(self.session.cwd)},
        )

    def _llm_messages(self) -> list[dict[str, Any]]:
        # Ollama wants role/content with optional tool_calls / tool_call_id.
        return [dict(m) for m in self.session.messages]

    # ------------------------------------------------------------------
    # tool invocation
    # ------------------------------------------------------------------
    def _execute_tool_call(self, call: dict[str, Any]) -> tuple[str, bool, dict[str, Any]]:
        fn = call.get("function") or {}
        name = fn.get("name") or call.get("name") or ""
        raw_args = fn.get("arguments")
        if isinstance(raw_args, str):
            try:
                args = json.loads(raw_args) if raw_args else {}
            except json.JSONDecodeError:
                args = {}
        elif isinstance(raw_args, dict):
            args = raw_args
        else:
            args = {}

        tool = self.registry.get(name)
        if tool is None:
            self.on_tool_result(name, f"unknown tool: {name}", True)
            return f"unknown tool: {name}", True, {}

        self.on_tool_call(name, tool.summary(args))
        try:
            result = tool.run(**args)
        except TypeError as e:
            self.on_tool_result(name, f"bad arguments: {e}", True)
            return f"bad arguments: {e}", True, {}
        except Exception as e:  # noqa: BLE001 - we want to surface any failure
            self.on_tool_result(name, f"tool crashed: {e}", True)
            return f"tool crashed: {e}", True, {}

        self.on_tool_result(name, result.content, result.is_error)
        return result.content, result.is_error, result.metadata or {}

    # ------------------------------------------------------------------
    # main loop
    # ------------------------------------------------------------------
    def turn(self, user_text: str) -> str:
        """Run one user turn and return the final assistant text."""
        self._ensure_system_message()
        self.session.add_message({"role": "user", "content": user_text})
        self.session.save()

        final_text = ""
        for _ in range(self.config.max_tool_iterations):
            content, tool_calls = self._stream_once()
            assistant_msg: dict[str, Any] = {"role": "assistant", "content": content}
            if tool_calls:
                assistant_msg["tool_calls"] = tool_calls
            self.session.add_message(assistant_msg)

            if not tool_calls:
                final_text = content
                self.session.save()
                break

            stop_loop = False
            for call in tool_calls:
                call_id = call.get("id") or f"call_{uuid.uuid4().hex[:8]}"
                output, is_error, meta = self._execute_tool_call(call)
                self.session.add_message(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "name": (call.get("function") or {}).get("name", ""),
                        "content": output,
                    }
                )
                if meta.get("finish"):
                    final_text = output
                    stop_loop = True
            self.session.save()
            if stop_loop:
                break
        else:
            final_text = (
                "[stopped: hit max tool iterations "
                f"({self.config.max_tool_iterations})]"
            )
            self.session.add_message({"role": "assistant", "content": final_text})
            self.session.save()

        return final_text

    # ------------------------------------------------------------------
    # streaming helper
    # ------------------------------------------------------------------
    def _stream_once(self) -> tuple[str, list[dict[str, Any]]]:
        content_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []

        for chunk in self.client.chat_stream(
            self._llm_messages(),
            tools=self.registry.schemas(),
            temperature=self.config.temperature,
        ):
            if chunk.content:
                content_parts.append(chunk.content)
                self.on_text(chunk.content)
            if chunk.tool_calls:
                # Ollama sends complete tool_call objects per chunk; just collect.
                for tc in chunk.tool_calls:
                    tool_calls.append(tc)

        # De-duplicate tool calls if the gateway repeats them across chunks.
        seen: set[str] = set()
        unique_calls: list[dict[str, Any]] = []
        for tc in tool_calls:
            key = json.dumps(tc, sort_keys=True, default=str)
            if key in seen:
                continue
            seen.add(key)
            unique_calls.append(tc)

        return "".join(content_parts), unique_calls

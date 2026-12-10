"""Deterministic stand-in Model for the integration proof.

This is NOT a language model. It is a scripted Model subclass that returns
canned tool-call decisions so the runtime can be exercised end-to-end with no
network egress and no paid provider.

Its purpose is to prove exactly two things:
  1. A smolagents Model can be substituted by subclassing `generate()`.
  2. Jumi's own model can later drop into the same seam unchanged.

It is a test double. It must never be reported as intelligence.
"""

from __future__ import annotations

import json
from typing import Any

from smolagents import Model
from smolagents.models import (
    ChatMessage,
    ChatMessageToolCall,
    ChatMessageToolCallFunction,
    MessageRole,
)


class ScriptedModel(Model):
    """Returns a pre-scripted sequence of tool calls, then a final answer.

    Parameters
    ----------
    script:
        Ordered list of either
          {"tool": "<name>", "args": {...}}  -> emit a tool call
          {"answer": "<text>"}               -> emit a final answer
    """

    def __init__(self, script: list[dict[str, Any]], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._script = list(script)
        self._i = 0
        # Recorded so the proof can assert what the runtime actually sent.
        self.seen_messages: list[list[dict[str, Any]]] = []

    @property
    def supports_stop_parameter(self) -> bool:
        return False

    def generate(
        self,
        messages: list[ChatMessage],
        stop_sequences: list[str] | None = None,
        response_format: dict[str, str] | None = None,
        tools_to_call_from: list[Any] | None = None,
        **kwargs: Any,
    ) -> ChatMessage:
        # Record the prompt for inspection (this is the "what did the model see" check).
        self.seen_messages.append(
            [
                {"role": str(getattr(m, "role", "?")), "content": str(getattr(m, "content", ""))}
                for m in messages
            ]
        )

        step = self._script[self._i] if self._i < len(self._script) else {"answer": "no more steps"}
        self._i += 1

        # A final answer is ALSO a tool call in smolagents: the built-in
        # `final_answer` tool. Plain assistant text is not treated as an answer.
        if "answer" in step:
            name, args = "final_answer", {"answer": step["answer"]}
        else:
            name, args = step["tool"], step["args"]

        call = ChatMessageToolCall(
            id=f"call_{self._i}",
            type="function",
            function=ChatMessageToolCallFunction(name=name, arguments=args),
        )
        return ChatMessage(
            role=MessageRole.ASSISTANT,
            content=json.dumps({"name": name, "arguments": args}, ensure_ascii=False),
            tool_calls=[call],
        )

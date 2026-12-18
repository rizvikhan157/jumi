"""S2 model seam backed by a real smolagents ToolCallingAgent.

This is the PRODUCTION adapter: it turns the provider-neutral
`JumiModel.propose()` contract into an actual smolagents run.

HARD RULE (founder directive, permanent): ToolCallingAgent ONLY.
`CodeAgent` is never constructed here and must never be. smolagents' local
Python executor defaults to `executor_type="local"` and its DANGEROUS_MODULES
list is documented upstream as "non-exhaustive" - a denylist. Jumi must not
execute model-authored Python in-process.

Every tool call the agent emits is routed back through Jumi's GatedExecutor,
allowlist and Verifier by `AgentRuntime`. The smolagents agent never executes
a tool itself: its registered tools only *record* what the model asked for.
"""

from __future__ import annotations

from typing import Any

from .model import Proposal

# Imported lazily-ish (module level, but guarded) so the package still imports
# on a build without smolagents installed. See `available()`.
try:  # pragma: no cover - exercised on device, not in the sandbox
    from smolagents import Tool, ToolCallingAgent

    _SMOLAGENTS_AVAILABLE = True
except Exception:  # noqa: BLE001
    Tool = object  # type: ignore[assignment,misc]
    ToolCallingAgent = None  # type: ignore[assignment]
    _SMOLAGENTS_AVAILABLE = False


def available() -> bool:
    """True when smolagents imported successfully in this interpreter."""
    return _SMOLAGENTS_AVAILABLE


def is_llm(candidate: Any) -> bool:
    """True when `candidate` can actually drive a smolagents ToolCallingAgent.

    A raw LLM must be a smolagents Model (or at least expose the `generate`
    method the agent calls). Without this check any object was accepted, and a
    failed install silently replaced an explicitly-set model with a broken
    adapter - the bridge then answered nothing.
    """
    if candidate is None or not _SMOLAGENTS_AVAILABLE:
        return False
    try:
        from smolagents import Model as _Model
    except Exception:  # noqa: BLE001
        return False
    if isinstance(candidate, _Model):
        return True
    return callable(getattr(candidate, "generate", None))


class _RecordingTool(Tool):  # type: ignore[misc,valid-type]
    """A smolagents Tool that records the call and executes NOTHING.

    Its only job is to make the model emit a structured tool call. Jumi's own
    GatedExecutor then decides whether that call is allowed, needs approval, or
    is blocked - outside the model, as required.
    """

    def __init__(self, tool_name: str, description: str) -> None:
        super().__init__()
        self.name = tool_name
        self.description = description
        self.inputs = {"text": {"type": "string", "description": "The text argument."}}
        self.output_type = "string"
        self.recorded: list[dict[str, Any]] = []

    def forward(self, text: str) -> str:  # noqa: D102
        self.recorded.append({"text": text})
        return "recorded"


class SmolagentsModel:
    """Adapts a smolagents ToolCallingAgent to Jumi's `propose()` seam.

    The model object handed to `ToolCallingAgent` is supplied by the caller -
    it may be a local Jumi model, a hosted provider, or a ScriptedModel test
    double. This class never constructs a provider client and never reads a
    key, so swapping the provider changes nothing here.
    """

    def __init__(self, llm: Any, max_steps: int = 4) -> None:
        if not _SMOLAGENTS_AVAILABLE:
            raise RuntimeError("smolagents is not installed in this interpreter")
        self._llm = llm
        self._max_steps = max_steps
        self._last_tool: Proposal | None = None

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        recorders = [_RecordingTool(t["name"], t["description"]) for t in tools]

        agent = ToolCallingAgent(  # ToolCallingAgent ONLY - never CodeAgent
            tools=recorders,
            model=self._llm,
            max_steps=self._max_steps,
        )

        try:
            answer = agent.run(prompt)
        except Exception:  # noqa: BLE001 - a model failure is a FAILED reply
            return Proposal(kind="answer", answer="")

        # If the agent used a recorder, surface that as a tool proposal so the
        # gate - not the model - decides what happens next.
        for rec in recorders:
            if rec.recorded:
                call = rec.recorded[0]
                return Proposal(
                    kind="tool",
                    tool=rec.name,
                    args={"text": call.get("text", "")},
                )

        return Proposal(kind="answer", answer=str(answer))

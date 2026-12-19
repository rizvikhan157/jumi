"""Engine abstraction + fail-closed output validation (cloud-8 Item 5).

Original Jumi code. Real existing engines only: the unconfigured
default (honest empty answer) and an adapter over the existing
OnDeviceLLM slot. ScriptedModel is labelled test-only and is never
registered as a production engine by default.

Constrained decoding: the Android build sets LLAMA_LLGUIDANCE=OFF
(see app/build.gradle.kts), so constrained_decoding_status()
reports disabled fail-closed. No fake second engine, no llguidance
claim. Validation rejects malformed proposals before they can be
mistaken for executed work.
"""

from __future__ import annotations

from typing import Any

from .model import Proposal
from .providers import UnconfiguredProvider

MAX_ANSWER_CHARS = 4000


def constrained_decoding_status() -> dict[str, Any]:
    return {
        "enabled": False,
        "status": "disabled_fail_closed",
        "reason": "llguidance_not_wired_in_android_build",
        "build_flag": "LLAMA_LLGUIDANCE=OFF",
    }


def runtime_compatibility_status() -> dict[str, Any]:
    """Evidence-gated Android runtime decisions; never imply integration.

    No candidate below has a complete Android load + license + runtime-test
    proof in this build. Existing engine_abstraction engines remain the only
    engines; this is a status report, not a second engine or loader.
    """
    return {
        "cedar_policy": {"status": "rejected_pending_android_proof", "integrated": False},
        "google_tink": {"status": "rejected_pending_android_proof", "integrated": False},
        "gpu_runtime": {"status": "rejected_no_phone_runtime_proof", "integrated": False},
        "npu_runtime": {"status": "rejected_no_phone_runtime_proof", "integrated": False},
        "speculative_decoding": {"status": "not_wired", "integrated": False},
        "llguidance": constrained_decoding_status(),
        "engine_registry": "existing_engine_abstraction_only",
    }


def validate_proposal_output(proposal: Any, described_tools: Any = None) -> list[str]:
    """Return a list of error strings; empty means valid. Fail-closed."""
    errors: list[str] = []
    kind = getattr(proposal, "kind", None)
    if kind not in ("tool", "answer"):
        return ["invalid_kind"]
    if kind == "tool":
        tool = getattr(proposal, "tool", "")
        if not isinstance(tool, str) or not tool.strip():
            errors.append("tool_name_missing")
        elif described_tools is not None:
            try:
                if tool not in set(described_tools):
                    errors.append("tool_not_described")
            except TypeError:
                errors.append("described_tools_invalid")
        args = getattr(proposal, "args", None)
        if args is None:
            args = {}
        if not isinstance(args, dict):
            errors.append("args_not_a_dict")
    else:
        answer = getattr(proposal, "answer", "")
        if answer is None:
            answer = ""
        if not isinstance(answer, str):
            errors.append("answer_not_string")
        elif len(answer) > MAX_ANSWER_CHARS:
            errors.append("answer_too_long")
        elif "\x00" in answer:
            errors.append("answer_contains_nul")
        elif any(ord(c) in range(32) and c not in ("\n", "\t", "\r") for c in answer):
            errors.append("answer_control_chars")
    return errors


class OnDeviceEngineAdapter:
    """Adapter over the existing OnDeviceLLM slot. Honest when unloaded."""

    name = "on_device_llm"
    is_test_only = False

    def __init__(self, engine: Any) -> None:
        self._engine = engine

    def propose(self, prompt: str, tools: Any) -> Proposal:
        fn = getattr(self._engine, "propose", None)
        if not callable(fn):
            return Proposal(kind="answer", answer="")
        return fn(prompt, tools)

    def status(self) -> dict[str, Any]:
        fn = getattr(self._engine, "status", None)
        base = fn() if callable(fn) else {}
        if not isinstance(base, dict):
            base = {}
        return {"engine": self.name, "test_only": False, "loaded": bool(base.get("loaded")), "detail": base}


class UnconfiguredEngine:
    name = "unconfigured"
    is_test_only = False

    def propose(self, prompt: str, tools: Any) -> Proposal:
        return Proposal(kind="answer", answer="")

    def status(self) -> dict[str, Any]:
        return {"engine": self.name, "test_only": False, "loaded": False, "detail": {}}


class ValidatingEngine:
    """Wraps an engine; invalid output becomes an honest empty answer
    with the reason recorded, never a fabricated tool call."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.name = getattr(inner, "name", "wrapped")
        self.is_test_only = bool(getattr(inner, "is_test_only", False))
        self.last_errors: list[str] = []

    def propose(self, prompt: str, tools: Any) -> Proposal:
        described = None
        if isinstance(tools, (list, tuple)):
            described = []
            for t in tools:
                if isinstance(t, dict) and isinstance(t.get("name"), str):
                    described.append(t["name"])
        try:
            proposal = self._inner.propose(prompt, tools)
        except Exception:
            self.last_errors = ["engine_exception"]
            return Proposal(kind="answer", answer="")
        errors = validate_proposal_output(proposal, described)
        self.last_errors = list(errors)
        if errors:
            return Proposal(kind="answer", answer="")
        return proposal

    def status(self) -> dict[str, Any]:
        fn = getattr(self._inner, "status", None)
        detail = fn() if callable(fn) else {}
        return {"engine": self.name, "test_only": self.is_test_only,
                "loaded": bool(detail.get("loaded")) if isinstance(detail, dict) else False,
                "detail": detail, "last_errors": list(self.last_errors)}


class EngineRegistry:
    """Default registry holding only real engines. No fake engines."""

    def __init__(self, on_device: Any = None) -> None:
        self._engines: dict[str, Any] = {"unconfigured": ValidatingEngine(UnconfiguredEngine())}
        if on_device is not None:
            # Accept either an OnDeviceLLM instance or an adapter-ready engine.
            adapter = on_device if hasattr(on_device, "propose") and getattr(on_device, "name", None) == "on_device_llm" else OnDeviceEngineAdapter(on_device)
            self._engines["on_device_llm"] = ValidatingEngine(adapter)
        self._active = "on_device_llm" if "on_device_llm" in self._engines else "unconfigured"

    def names(self) -> list[str]:
        return sorted(self._engines)

    def get(self, name: str) -> Any:
        return self._engines.get(name)

    def active(self) -> Any:
        return self._engines[self._active]

    def set_active(self, name: str) -> bool:
        if name not in self._engines:
            return False
        self._active = name
        return True

    def statuses(self) -> list[dict[str, Any]]:
        out = []
        for name in self.names():
            eng = self._engines[name]
            fn = getattr(eng, "status", None)
            out.append(fn() if callable(fn) else {"engine": name})
        return out


def default_engine_registry(on_device: Any = None) -> EngineRegistry:
    return EngineRegistry(on_device=on_device)

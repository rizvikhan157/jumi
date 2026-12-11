"""The unified Jumi orchestrator.

Composes the independent layers into one turn:

    transcript
      -> voice.normalize()            (Bangla / Banglish / English)
      -> memory.build_context()       (bounded, redacted)
      -> provider.propose()           (UNTRUSTED)
      -> permission.check()           (outside the model)
      -> tool handler                 (allowlisted only)
      -> verifier.verify()            (independent)
      -> memory.remember()            (only on verified success)
      -> Reply

`AgentRuntime` in agent.py remains the minimal S2 boundary and is unchanged;
this class is the fuller architecture that sits on top of it. Both share the
same security primitives, so there is exactly one gate implementation.

Founder decisions enforced:
  * fresh orchestrator state per invocation (no cross-invocation memory)
  * nothing written to disk
  * model output untrusted; every decision made outside it
  * approvals single-use, argument-bound, expiring
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .memory import LongTermMemory, WorkingMemory, build_context
from .observability import RingBufferSink, Tracer
from .providers import ProviderRegistry, UnconfiguredProvider
from .security import (
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    Status,
    Verifier,
    redact,
)
from .skills import SkillRegistry, default_skills
from .tool_registry import NoteStore, build_typed_registry
from .voice import detect_language, normalize, reply_language

MAX_STEPS = 4


@dataclass(frozen=True)
class Turn:
    """One wire reply. Field names match JumiCoreBridge.TransportReply."""

    spoken: str
    status: str
    pending_token: str | None = None
    language: str = "en"
    tool: str = ""
    verified: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "spoken": redact(self.spoken),
            "status": self.status,
            "pending_token": self.pending_token,
            "language": self.language,
            "tool": self.tool,
            "verified": self.verified,
        }


class Orchestrator:
    """One invocation. Construct, use, discard."""

    def __init__(
        self,
        provider: Any | None = None,
        notes: NoteStore | None = None,
        memory: LongTermMemory | None = None,
        owner: str = "local",
        clock: Any | None = None,
        sink: Any | None = None,
        extra_tools: list[Any] | None = None,
        extra_verifiers: dict[str, Any] | None = None,
    ) -> None:
        self.owner = owner
        self.notes = notes or NoteStore()
        self.memory = memory or LongTermMemory()
        self.working = WorkingMemory()
        self.sink = sink or RingBufferSink()
        self.tracer = Tracer(sink=self.sink, run_id=f"turn-{id(self):x}")

        self.registry = build_typed_registry(self.notes)
        for tool in extra_tools or []:
            self.registry.add(tool)

        self.allowlist = Allowlist(self.registry.specs())
        self.ledger = ApprovalLedger()
        self.executor = GatedExecutor(
            self.allowlist,
            self.ledger,
            self.registry.handlers(),
            clock,
            # M5.0: typed validation runs inside the gate, before the ledger.
            validator=self.registry.validate_args,
        )
        self.verifier = Verifier(extra_verifiers)

        self.skills = SkillRegistry(self.registry.names())
        for skill in default_skills(self.registry.names()):
            self.skills.register(skill)

        self.providers = ProviderRegistry()
        if provider is not None:
            self.providers.register("active", provider)
            self.providers.use("active")

        self._deferred: dict[str, tuple[str, dict[str, Any]]] = {}
        self._token_seq = 0
        self.executed: list[tuple[str, dict[str, Any], Outcome]] = []

    # -- public entry ------------------------------------------------------
    def handle(self, transcript: str, locked: bool = False) -> Turn:
        if locked:
            return Turn("The phone is locked, so I can't do that right now.", Status.LOCKED.value)
        # A non-string is a malformed call, not an empty utterance. Keeping
        # the two distinct matters: EMPTY means "the user said nothing",
        # FAILED means "the boundary was called wrongly".
        if not isinstance(transcript, str):
            return Turn("Sorry, something went wrong. Nothing was changed.", Status.FAILED.value)
        if not transcript.strip():
            return Turn("", Status.EMPTY.value)

        detected = detect_language(transcript)
        lang = reply_language("", detected)
        text = normalize(transcript)
        self.tracer.info("turn.start", lang=lang, chars=len(text))

        try:
            return self._run(text, lang)
        except Exception as exc:  # noqa: BLE001 - boundary never raises
            self.tracer.error("turn.crash", kind=type(exc).__name__)
            return Turn(
                "Sorry, something went wrong. Nothing was changed.",
                Status.FAILED.value,
                language=lang,
            )

    def confirm(self, token: str, locked: bool = False) -> Turn:
        if locked:
            return Turn("The phone is locked, so I can't confirm that.", Status.LOCKED.value)
        if not isinstance(token, str) or token not in self._deferred:
            return Turn("That confirmation has expired.", Status.EXPIRED.value)

        tool, args = self._deferred.pop(token)  # single use
        self.ledger.grant(tool, args)
        outcome = self.execute_verified(tool, args)
        if outcome.is_success:
            self._remember(f"{tool} ok")
            return Turn(f"Done. {outcome.payload}", Status.SUCCEEDED.value, tool=tool, verified=True)
        return Turn(self._say_denial(outcome), outcome.status.value, tool=tool)

    def decline(self, token: str) -> Turn:
        if isinstance(token, str):
            self._deferred.pop(token, None)
        return Turn("Okay, I won't do that.", Status.SUCCEEDED.value)

    # -- the loop ----------------------------------------------------------
    def _run(self, text: str, lang: str) -> Turn:
        context = build_context(self.memory, self.owner, text, self.working)
        prompt = f"{context}\n\nUser: {text}" if context else text
        tools = self.registry.describe()
        verified_tool = ""

        for _ in range(MAX_STEPS):
            proposal = self.providers.active().propose(prompt, tools)

            if getattr(proposal, "kind", "answer") != "tool":
                answer = redact(getattr(proposal, "answer", "") or "")
                if not answer.strip():
                    return Turn(
                        "I don't have a model configured yet, so I can't answer that.",
                        Status.UNKNOWN.value,
                        language=lang,
                    )
                self.working.add("user", text)
                self.working.add("jumi", answer)
                # Report verification only when a tool actually ran and was
                # independently verified in THIS turn. A plain answer with no
                # tool behind it is not "verified" and must not claim to be.
                return Turn(
                    answer,
                    Status.SUCCEEDED.value,
                    language=lang,
                    tool=verified_tool,
                    verified=bool(verified_tool),
                )

            tool = getattr(proposal, "tool", "")
            args = dict(getattr(proposal, "args", {}) or {})

            # Typed validation happens BEFORE the gate, so a malformed
            # proposal is rejected on shape, not on luck.
            shape_error = self.registry.validate_args(tool, args)
            if shape_error is not None:
                self.tracer.warn("proposal.rejected", tool=tool, reason=shape_error)
                return Turn(
                    "I'm not allowed to do that." if shape_error == "tool_not_allowlisted"
                    else "That didn't work. Nothing was changed.",
                    # M5.0: every shape error is BLOCKED, not FAILED. The
                    # arguments were never acceptable, so nothing was attempted.
                    Status.BLOCKED.value,
                    language=lang,
                    tool=tool,
                )

            outcome = self.execute_verified(tool, args)

            if outcome.status is Status.NEEDS_CONFIRMATION:
                token = self._defer(tool, args)
                return Turn(
                    f"This needs your confirmation: {tool}.",
                    Status.NEEDS_CONFIRMATION.value,
                    token,
                    language=lang,
                    tool=tool,
                )

            if not outcome.is_success:
                return Turn(self._say_denial(outcome), outcome.status.value, language=lang, tool=tool)

            self._remember(f"{tool} -> {outcome.payload}")
            verified_tool = tool
            prompt = (
                f"{text}\n\nTool {tool} returned: {outcome.payload!r}\n"
                "Give the user a short spoken answer."
            )

        return Turn("I couldn't finish that in time.", Status.PARTIAL.value, language=lang)

    # -- execution ---------------------------------------------------------
    def execute_verified(self, tool: str, args: dict[str, Any]) -> Outcome:
        """The single path to a handler. Gate, then independent verify."""
        outcome = self.executor.execute(tool, args)
        verified = self.verifier.verify(tool, args, outcome)
        self.executed.append((tool, args, verified))
        self.tracer.info("tool.executed", tool=tool, status=verified.status.value)
        return verified

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        self._token_seq += 1
        token = f"ap_{self._token_seq:04d}"
        self._deferred[token] = (tool, args)
        return token

    def _remember(self, text: str) -> None:
        self.memory.remember(self.owner, text, source="turn")

    @staticmethod
    def _say_denial(outcome: Outcome) -> str:
        reason = outcome.reason
        if reason == "tool_not_allowlisted":
            return "I'm not allowed to do that."
        if reason == "tool_denied_by_policy":
            return "I'm not allowed to do that."
        if reason.startswith("invalid_arguments"):
            return "That didn't work. Nothing was changed."
        if reason == "approval_required":
            return "That needs your confirmation first."
        if reason.startswith("tool_refused"):
            return "I can't do that."
        if reason.startswith("verification_"):
            return "I couldn't confirm that result, so I didn't report it."
        if reason == "unverified_tool":
            return "I can't verify that result, so I won't claim it worked."
        return "That didn't work. Nothing was changed."

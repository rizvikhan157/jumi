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
  * fresh working state per invocation (slice 2: the durable memory/vault
    backends are host-supplied objects shared across invocations - see
    `android_bridge.configure_storage`. Without a host-supplied backend
    the default is still the RAM-only `LongTermMemory`, so "nothing to
    disk" remains the no-config behaviour, stated honestly.)
  * model output untrusted; every decision made outside it
  * approvals single-use, argument-bound, expiring
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .execution import (
    DeferredApprovals,
    VerifiedExecutor,
    confirm_outcome,
    denial_wording,
)
from .emotion import detect_emotion
from .memory import LongTermMemory, WorkingMemory, build_context
from .micro_agents import route as route_micro_agent
from .shadow_mode import ShadowMode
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
        memory: Any | None = None,
        owner: str = "local",
        clock: Any | None = None,
        sink: Any | None = None,
        extra_tools: list[Any] | None = None,
        extra_verifiers: dict[str, Any] | None = None,
        vault: Any | None = None,
        shadow: Any | None = None,
    ) -> None:
        self.owner = owner
        self.notes = notes or NoteStore()
        # Any MemoryStore backend fits: RAM LongTermMemory by default, or
        # the host-supplied SqliteLongTermMemory when persistence is on.
        self.memory = memory or LongTermMemory()
        # Beast layers (slice 2 wiring): vault recall is read-only context,
        # shadow counts only agent/emotion labels - never raw transcripts.
        self.vault = vault
        self.shadow = shadow or ShadowMode()
        self.last_emotion = "neutral"
        self.last_agent = "chat"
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
            # Typed validation runs inside the gate, before the ledger, so a
            # malformed risky call is BLOCKED and never spends a grant.
            validator=self.registry.validate_args,
        )
        self.verifier = Verifier(extra_verifiers)
        # M5.1: same shared core as AgentRuntime. One approval path, one
        # verification path, one set of denial sentences.
        self._core = VerifiedExecutor(self.executor, self.verifier)
        self._approvals = DeferredApprovals()

        self.skills = SkillRegistry(self.registry.names())
        for skill in default_skills(self.registry.names()):
            self.skills.register(skill)

        self.providers = ProviderRegistry()
        if provider is not None:
            self.providers.register("active", provider)
            self.providers.use("active")

        self._deferred: dict[str, tuple[str, dict[str, Any]]] = {}
        self._token_seq = 0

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

        outcome = confirm_outcome(self._approvals, self._core, self.ledger, token)
        if outcome is None:
            return Turn("That confirmation has expired.", Status.EXPIRED.value)

        tool = self._core.executed[-1][0] if self._core.executed else ""
        args = dict(self._core.executed[-1][1]) if self._core.executed else {}
        if outcome.is_success:
            self._remember(f"{tool} ok")
            self._vault_put(tool, args)
            return Turn(f"Done. {outcome.payload}", Status.SUCCEEDED.value, tool=tool, verified=True)
        return Turn(denial_wording(outcome), outcome.status.value, tool=tool)

    def decline(self, token: str) -> Turn:
        self._approvals.discard(token)
        return Turn("Okay, I won't do that.", Status.SUCCEEDED.value)

    # -- the loop ----------------------------------------------------------
    def _run(self, text: str, lang: str) -> Turn:
        # Beast routing signals, computed outside the model. The micro-agent
        # label only selects observability/shadow counters in this slice -
        # execution still goes through the one gate below, whichever agent
        # the text resembles. Emotion is surfaced on the orchestrator and
        # the tracer; it never widens a permission.
        self.last_emotion = detect_emotion(text)
        self.last_agent = route_micro_agent(text)
        self.shadow.observe_task(self.last_agent)
        self.shadow.observe_routine(f"agent:{self.last_agent}")
        self.shadow.observe_routine(f"emotion:{self.last_emotion}")
        self.tracer.info("turn.context", agent=self.last_agent, emotion=self.last_emotion)
        context = build_context(self.memory, self.owner, text, self.working)
        # Routing/emotion are read-only context for the model. They are
        # computed outside it and can never widen a permission: the gate
        # below sees exactly the same allowlist either way.
        hint = f"Routing: agent={self.last_agent}, emotion={self.last_emotion}"
        context = f"{context}\n\n{hint}" if context else hint
        if self.vault is not None:
            try:
                vault_text = self.vault.recall_for_prompt(text, limit=3)
            except Exception:  # noqa: BLE001 - a vault fault degrades context, never the turn
                vault_text = ""
            if vault_text:
                block = f"Known notes:\n{vault_text}"
                context = f"{context}\n\n{block}" if context else block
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
                # Every shape error is a BLOCKED call, not a FAILED one. The
                # arguments were never acceptable, so nothing was attempted and
                # nothing could have failed. Only the wording differs: an
                # unknown tool is a permission answer, a malformed one is a
                # "that didn't work" answer.
                return Turn(
                    "I'm not allowed to do that." if shape_error == "tool_not_allowlisted"
                    else "That didn't work. Nothing was changed.",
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
            self._vault_put(tool, args)
            verified_tool = tool
            prompt = (
                f"{text}\n\nTool {tool} returned: {outcome.payload!r}\n"
                "Give the user a short spoken answer."
            )

        return Turn("I couldn't finish that in time.", Status.PARTIAL.value, language=lang)

    # -- execution ---------------------------------------------------------
    @property
    def executed(self) -> list[tuple[str, dict[str, Any], Outcome]]:
        """The shared core's record of every call this turn made."""
        return self._core.executed

    def execute_verified(self, tool: str, args: dict[str, Any]) -> Outcome:
        """The single path to a handler. Gate, then independent verify."""
        verified = self._core.run(tool, args)
        self.tracer.info("tool.executed", tool=tool, status=verified.status.value)
        return verified

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        return self._approvals.mint(tool, args)

    def _remember(self, text: str) -> None:
        self.memory.remember(self.owner, text, source="turn")

    def _vault_put(self, tool: str, args: dict[str, Any]) -> None:
        """Slice 3: a VERIFIED note is also kept in the local vault.

        Only `send_note` (the one side-effecting shipped tool) writes, only
        after the gate + verifier passed, and the vault redacts on put like
        every other store. A vault fault degrades to the note store alone;
        it can never fail or widen the turn.
        """
        if self.vault is None or tool != "send_note":
            return
        text = str(args.get("text", "")).strip()
        if not text:
            return
        title = " ".join(text.split()[:4]) or "note"
        try:
            self.vault.put("notes", title, text)
        except Exception:  # noqa: BLE001 - vault is best-effort context, never a gate
            pass

    @staticmethod
    def _say_denial(outcome: Outcome) -> str:
        return denial_wording(outcome)

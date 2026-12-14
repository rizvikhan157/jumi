"""The unified Jumi orchestrator.

Composes the independent layers into one turn:

    transcript
      -> voice.normalize()            (Bangla / Banglish / English)
      -> memory.build_context()       (bounded, redacted)
      -> router.decide()              (slice 51: tier label every turn,
                                       permission_gate_required preserved)
      -> provider.propose()           (UNTRUSTED)
      -> skill_manifest gate          (slice 51: claimed tools only,
                                       most-restrictive wins, fail-closed)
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
  * slice 51: scoped memory sits beside the legacy pool (personal mirrors
    it; project/shared/temporary live only in the scoped store), and a
    shared_project route may only CHECK an already-started local flow -
    it never starts, approves, creates or syncs anything by itself
  * slice 52: those three books may be host-supplied shared objects (or
    restored from a host-chosen SQLite snapshot via `shared_books.py`),
    so shared-project state survives fresh Orchestrator instances;
    without a host supply they stay per-invocation RAM
  * slice 53: the bridge exposes start/check/approve/create/grant/
    sync/revoke/status as host-invoked functions over the installed
    durable books (never from transcript text); approve now resolves
    its flow id exactly like the other verbs (explicit > instance >
    latest active, explicit blank/wrong stays fail-closed)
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
from .memory import (
    LongTermMemory,
    MemoryScope,
    ScopedMemoryStore,
    WorkingMemory,
    build_context,
)
from .micro_agents import route as route_micro_agent
from .network import NetworkPermissionLedger
from .network_flow import SharedProjectFlow
from .policy import CONFIRM, DENY, ToolPolicyTable
from .router import JumiRouter, RouteDecision, RouteIntent
from .shadow_mode import ShadowMode
from .skill_manifest import SkillDecision, SkillManifestGate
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
        router: Any | None = None,
        scoped_memory: Any | None = None,
        network_ledger: Any | None = None,
        shared_project_flow: Any | None = None,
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
        # Slice 51 wiring (all default-constructed; host-supplied books are
        # honoured verbatim - a supplied flow must wrap the supplied ledger
        # and scoped store, since those are the objects this orchestrator
        # exposes and checks against):
        #   router          - tier label decided on every turn, labels only
        #   scoped_memory   - Personal/Project/Shared/Temporary store (RAM)
        #   network_ledger  - slice-48 default-deny permission book (RAM)
        #   shared_project_flow - slice-49 flow over the two books above
        self.router = router or JumiRouter()
        self.last_route: RouteDecision | None = None
        self.last_skill_decision: SkillDecision | None = None
        self.last_skill_decisions: tuple[SkillDecision, ...] = ()
        # Slice 52: `is not None`, not truthiness - a host-supplied book
        # is honoured verbatim even when empty. With no host supply the
        # defaults below stay per-invocation RAM, exactly as slice 51.
        self.scoped_memory = (
            scoped_memory if scoped_memory is not None
            else ScopedMemoryStore(clock=clock)
        )
        self.network_ledger = (
            network_ledger if network_ledger is not None
            else NetworkPermissionLedger(clock=clock)
        )
        self.shared_project_flow = (
            shared_project_flow if shared_project_flow is not None
            else SharedProjectFlow(
                self.network_ledger, self.scoped_memory, clock=clock
            )
        )
        self._active_flow_id = ""
        self.last_shared_check: dict[str, Any] = {
            "flow_id": "",
            "checked": False,
            "state": "",
            "grant_present": False,
        }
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
        # Slice 51: the slice-50 manifest gate wraps THIS registry object,
        # so register/enable/disable mutations after construction are the
        # ones the gate judges. It checks; the GatedExecutor below still
        # executes, verifies and can only be narrowed by the gate.
        self.skill_gate = SkillManifestGate(self.skills, clock=clock)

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

        peeked = self._approvals.peek(token)
        if peeked is not None:
            denied = self._worst_skill_decision(peeked[0])
            if denied is not None and denied.decision == DENY:
                # Manifest shrank (disabled/over-privileged) after the
                # proposal was deferred: the confirmation cannot widen
                # it back. Discard the token; nothing runs.
                self._approvals.discard(token)
                self.tracer.warn(
                    "skill.gate_denied", tool=peeked[0], reason=denied.reason_code
                )
                return Turn(
                    "I'm not allowed to do that.",
                    Status.BLOCKED.value,
                    tool=peeked[0],
                )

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
        # Slice 51: the router labels every turn. Labels only - the same
        # existing slot, permission_gate_required always True, and no
        # route can widen the gate below.
        self.last_route = self.router.decide(text)
        self.tracer.info(
            "turn.route",
            intent=self.last_route.intent.value,
            tier=self.last_route.tier_label,
        )
        if self.last_route.intent is RouteIntent.SHARED_PROJECT:
            # Check-only engagement: if the host already started a local
            # flow on this invocation, record whether an explicit grant
            # exists. A route never starts/approves/creates/syncs, and
            # never invents a peer or project from transcript text.
            self.last_shared_check = self._check_active_shared_project()
        context = build_context(self.memory, self.owner, text, self.working)
        # Routing/emotion are read-only context for the model. They are
        # computed outside it and can never widen a permission: the gate
        # below sees exactly the same allowlist either way.
        hint = f"Routing: agent={self.last_agent}, emotion={self.last_emotion}"
        context = f"{context}\n\n{hint}" if context else hint
        # Slice 51: project/shared/temporary scoped entries join the
        # context by scope (owner-visible only). Personal entries are
        # already in the legacy context above - mirrored, never doubled.
        scoped_block = self._scoped_context_block()
        if scoped_block:
            context = f"{context}\n\n{scoped_block}"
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

    # -- skill manifest gate (slice 51 wiring) -----------------------------
    def _skill_decisions(self, tool: str) -> tuple[SkillDecision, ...]:
        """One gate decision per registered skill claiming `tool`.

        Claim matching is canonical-aware, so a skill written in either
        tool vocabulary (`create_note` / `note_create`) claims the call.
        Disabled skills still claim: the gate must be able to deny them
        as `skill_disabled`, not silently abstain.
        """
        if not isinstance(tool, str) or not tool:
            return ()
        canonical = ToolPolicyTable.canonical(tool)
        claimants = [
            skill
            for skill in self.skills.all()
            if canonical
            in {ToolPolicyTable.canonical(name) for name in skill.tools}
        ]
        return tuple(self.skill_gate.decide(skill.name, tool) for skill in claimants)

    def _worst_skill_decision(self, tool: str) -> SkillDecision | None:
        """Most-restrictive gate result for `tool`, or None if unclaimed.

        None means no registered skill claims this tool: it is not a
        skill execution, so the allowlist/risky/policy gate downstream
        stays the sole authority (this preserves platform adapters and
        the always-refusing `forbidden_action`, exactly as shipped).
        Any claimed tool, by contrast, must pass its manifest(s):
        deny beats confirm beats allow, and the gate can only narrow.
        """
        decisions = self._skill_decisions(tool)
        self.last_skill_decisions = decisions
        if not decisions:
            self.last_skill_decision = None
            return None
        rank = {"allow": 0, "confirm": 1, "deny": 2}
        worst = max(decisions, key=lambda d: rank.get(d.decision, 2))
        self.last_skill_decision = worst
        return worst

    def execute_verified(self, tool: str, args: dict[str, Any]) -> Outcome:
        """The single path to a handler. Gate, then independent verify.

        Slice 51: claimed tools are manifest-checked FIRST. A gate deny
        returns BLOCKED without approaching a handler (unknown skill,
        disabled skill, unlisted/unmapped tool, missing or
        over-privileged manifest, sensitive permission, policy deny);
        a gate confirm returns NEEDS_CONFIRMATION without spending any
        ledger grant, so `_run` defers it and `confirm()` re-checks the
        manifest before the grant is minted. Allow (or unclaimed) falls
        through to the unchanged GatedExecutor + Verifier.
        """
        worst = self._worst_skill_decision(tool)
        if worst is not None and worst.decision == DENY:
            self.tracer.warn("skill.gate_denied", tool=tool, reason=worst.reason_code)
            return Outcome(Status.BLOCKED, f"skill_manifest_denied:{worst.reason_code}")
        if worst is not None and worst.decision == CONFIRM:
            self.tracer.info("skill.gate_confirm", tool=tool, reason=worst.reason_code)
            return Outcome(Status.NEEDS_CONFIRMATION, "approval_required")
        verified = self._core.run(tool, args)
        self.tracer.info("tool.executed", tool=tool, status=verified.status.value)
        return verified

    # -- scoped memory (slice 51 wiring) -----------------------------------
    def remember_scoped(
        self,
        text: str,
        scope: Any = MemoryScope.PERSONAL,
        *,
        project_id: str = "",
        shared_with: Any = (),
        participants: Any = (),
        ttl_seconds: Any = None,
    ) -> int:
        """Remember under one scope. Returns the entry id, or -1 fail-closed.

        Personal entries also mirror into the legacy owner-scoped store
        (the persistence/context authority when the host supplies
        SQLite). Project/shared/temporary entries live ONLY in the
        scoped store - never in the one legacy pool - and recall is
        visibility-checked on every read.
        """
        entry_id = self.scoped_memory.remember(
            self.owner,
            text,
            scope,
            project_id=project_id,
            shared_with=shared_with,
            participants=participants,
            ttl_seconds=ttl_seconds,
            source="turn",
        )
        if entry_id != -1 and (
            scope is MemoryScope.PERSONAL
            or (isinstance(scope, str) and scope.strip().lower() == "personal")
        ):
            try:
                self.memory.remember(self.owner, text, source="turn")
            except Exception:  # noqa: BLE001 - mirror only, scoped entry stands
                pass
        return entry_id

    def recall_scoped(
        self,
        requester: Any = None,
        query: str = "",
        *,
        scope: Any = None,
        project_id: Any = None,
        limit: int = 20,
    ) -> Any:
        """Visibility-checked scoped recall (defaults to this owner)."""
        who = self.owner if requester is None else requester
        return self.scoped_memory.recall(
            who, query, scope=scope, project_id=project_id, limit=limit
        )

    def _scoped_context_block(self) -> str:
        """Owner-visible project/shared/temporary entries, bounded.

        A scoped-store fault degrades to the legacy context alone; it
        can never fail or widen the turn. Personal entries are excluded
        here because the legacy context already carries them.
        """
        try:
            rows: list[Any] = []
            for scope in (
                MemoryScope.PROJECT,
                MemoryScope.SHARED,
                MemoryScope.TEMPORARY,
            ):
                rows.extend(
                    self.scoped_memory.recall(self.owner, "", scope=scope, limit=5)
                )
        except Exception:  # noqa: BLE001 - context degrades, turn stands
            return ""
        if not rows:
            return ""
        rows.sort(key=lambda r: r.seq, reverse=True)
        lines = [f"- {row.text}" for row in rows[:5]]
        return "Scoped memory:\n" + "\n".join(lines)

    # -- shared projects: local books only, no transport (slice 51) -------
    def start_shared_project(
        self, project_id: str, peer_jumi: str, *, ttl_seconds: Any = None
    ) -> str:
        """Invite a peer into a local shared-project flow. Owner only.

        Creates the pending ledger project + INVITED flow. Grants
        nothing: the peer must still pass the permission check and
        approve, and sync still needs an explicit write grant.
        """
        flow_id = self.shared_project_flow.start(
            project_id, self.owner, peer_jumi, ttl_seconds=ttl_seconds
        )
        if flow_id:
            self._active_flow_id = flow_id
        return flow_id

    def _resolve_flow_id(self, flow_id: Any = None) -> str:
        """Explicit id wins; else this instance's; else the host flow's
        latest active run (slice 52 cross-invocation resume).

        An explicit non-string or blank id stays fail-closed ("") - the
        fallback only fills the DEFAULT (None) case, so a fresh
        invocation sharing the host's flow book resumes the host's
        latest non-terminal run instead of losing it, while an
        explicitly wrong id still matches nothing.
        """
        if flow_id is not None:
            return flow_id.strip() if isinstance(flow_id, str) else ""
        if self._active_flow_id:
            return self._active_flow_id
        latest = getattr(self.shared_project_flow, "latest_active_flow_id", None)
        if callable(latest):
            try:
                found = latest()
            except Exception:  # noqa: BLE001 - book fault degrades to no flow
                found = ""
            if isinstance(found, str) and found.strip():
                self._active_flow_id = found.strip()
                return self._active_flow_id
        return ""

    def _check_active_shared_project(self) -> dict[str, Any]:
        flow_id = self._resolve_flow_id()
        if not flow_id:
            return {
                "flow_id": "",
                "checked": False,
                "state": "",
                "grant_present": False,
            }
        checked = self.shared_project_flow.check_permission(flow_id)
        run = self.shared_project_flow.get_run(flow_id)
        return {
            "flow_id": flow_id,
            "checked": bool(checked),
            "state": run.state.value if run is not None else "",
            "grant_present": bool(run.grant_present) if run is not None else False,
        }

    def check_shared_project(self, flow_id: Any = None) -> bool:
        """Record whether an explicit grant exists. Grants nothing."""
        return self.shared_project_flow.check_permission(
            self._resolve_flow_id(flow_id)
        )

    def approve_shared_project(
        self, flow_id: Any = None, by: Any = None
    ) -> bool:
        """Peer-side approval on the local book. Grants nothing either.

        Slice 53: the flow id resolves exactly like the other verbs
        (explicit > this instance's > the shared flow's latest
        active run); an explicitly blank/wrong id stays fail-closed.
        """
        return self.shared_project_flow.approve(
            self._resolve_flow_id(flow_id), by
        )

    def create_shared_space(
        self, flow_id: Any = None, by: Any = None
    ) -> bool:
        """Owner-only space creation after peer approval (flow-enforced)."""
        return self.shared_project_flow.create_shared_space(
            self._resolve_flow_id(flow_id), self.owner if by is None else by
        )

    def sync_shared_project(
        self, text: str, flow_id: Any = None, by: Any = None
    ) -> int:
        """Sync one PROJECT entry. Needs can_collaborate(write); else -1."""
        return self.shared_project_flow.sync(
            self._resolve_flow_id(flow_id), self.owner if by is None else by, text
        )

    def revoke_shared_project(self, flow_id: Any = None, by: Any = None) -> bool:
        """Owner-only revoke on the local books (flow-enforced)."""
        return self.shared_project_flow.revoke(
            self._resolve_flow_id(flow_id), self.owner if by is None else by
        )

    def forget_shared_project_entry(
        self, entry_id: Any, flow_id: Any = None, by: Any = None
    ) -> bool:
        """Slice 56: flow owner forgets one peer sync entry (local books).

        Delegates to the flow, which re-checks flow ownership and
        peer-sync registration; the default actor is this
        orchestrator's owner. Returns False fail-closed for
        unknown, foreign or wrong-actor cases.
        """
        forget = getattr(self.shared_project_flow, "forget_peer_entry", None)
        if not callable(forget):
            return False
        return bool(
            forget(
                self._resolve_flow_id(flow_id),
                entry_id,
                self.owner if by is None else by,
            )
        )

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        return self._approvals.mint(tool, args)

    def _remember(self, text: str) -> None:
        self.memory.remember(self.owner, text, source="turn")
        # Slice 51: mirror verified personal facts into the scoped store.
        # Mirror only - the legacy store above stays authoritative for
        # persistence, and a scoped-store fault never fails the turn.
        try:
            self.scoped_memory.remember(
                self.owner, text, MemoryScope.PERSONAL, source="turn"
            )
        except Exception:  # noqa: BLE001 - mirror degrades silently
            pass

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

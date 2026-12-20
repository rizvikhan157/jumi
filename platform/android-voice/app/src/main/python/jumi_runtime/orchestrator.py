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
  * slice 58: optional host-supplied pairing book adds manual
    signed-envelope transport (pairing handshake + application
    envelopes delegated to PairingBook/flow receive_*); with no
    pairing book the transport entry points fail closed and
    `handle()` stays check-only over local books
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from . import agent_rules as _agent_rules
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
from .network import NetworkPermissionLedger, ResourceKind
from .network_flow import SharedProjectFlow
from .permission_gateway import PermissionGateway
from .pairing import (
    ENVELOPE_KINDS,
    PAIR_ACCEPT,
    PAIR_CONFIRM,
    PAIR_INVITE,
)
from .peer_e2e import PeerE2EBook
from .policy import CONFIRM, DENY, ToolPolicyTable
from .plugins import PluginManager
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
from .tools import validate_https_url
from .tone import casual_line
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
        pairing_book: Any | None = None,
        peer_e2e_book: PeerE2EBook | None = None,
        permission_gateway: Any = None,
        local_note_writer: Any = None,
        browser_opener: Any = None,
        local_photo_reader: Any = None,
        search_provider: Any = None,
        seo_auditor: Any = None,
        personal_rule_store: Any = None,
        plugin_store_path: Any = None,
        hardware_bridge: Any = None,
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
        self.last_rule_results: list = []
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
        # Slice 58: host-supplied pairing book (identity/sequence/
        # replay for signed envelopes). None keeps the pre-58
        # behaviour: transport entry points fail closed with
        # `no_pairing_book` and local books stay the whole story.
        self.pairing_book = pairing_book
        # Slice 69: optional host-supplied peer E2E book (X25519 +
        # AES-256-GCM over the existing cryptography closure). When
        # present (and the peer key is pinned), sync bodies travel
        # as encrypted packets; when absent, the shipped slice-58
        # plaintext sync body is unchanged (documented downgrade -
        # a flow with no E2E book must never be labelled encrypted).
        # An E2E packet arriving at a book-less receiver fails
        # closed (`e2e_unavailable`) instead of landing as text.
        self.peer_e2e_book = peer_e2e_book
        # Slice 62: enforced gateway checked at execution time.
        # Slice 63: ALWAYS-ON object by default - a supplied gateway
        # wins, else one attached to the host books is adopted, else a
        # fresh default-deny gateway for this owner over this
        # orchestrator's ledger is created. The ONLY opt-out is the
        # explicit sentinel `permission_gateway=False`, recorded on
        # `permission_gateway_opt_out` - never a silent None.
        # Slice 63 Patch D (legacy ledger-only flows must not break):
        # only a SUPPLIED or ADOPTED gateway with `attach_to_books`
        # not False is attached into the scoped store + flow books.
        # An auto-created gateway keeps judging tool execution and
        # confirm() rechecks (owner-local path) but never re-decides
        # the books: slices 51-60 flows, which grant through the
        # slice-48 ledger alone, keep their shipped behaviour. The
        # bridge's mirror-mode gateway (attach_to_books=False) gets
        # the same treatment when supplied here.
        self.permission_gateway_opt_out = permission_gateway is False
        self.permission_gateway = (
            None if self.permission_gateway_opt_out else permission_gateway
        )
        self.permission_gateway_source = (
            "opt_out" if self.permission_gateway_opt_out
            else ("supplied" if self.permission_gateway is not None else "none")
        )
        if self.permission_gateway is None and not self.permission_gateway_opt_out:
            for _book in (self.scoped_memory, self.shared_project_flow):
                _candidate = getattr(_book, "permission_gateway", None)
                if _candidate is not None:
                    self.permission_gateway = _candidate
                    self.permission_gateway_source = "adopted"
                    break
        if self.permission_gateway is None and not self.permission_gateway_opt_out:
            self.permission_gateway = PermissionGateway(
                owner_id=owner, ledger=self.network_ledger, clock=clock
            )
            self.permission_gateway_source = "auto"
            try:
                self.permission_gateway.attach_to_books = False
            except Exception:  # noqa: BLE001 - foreign shape only
                pass
        if (
            self.permission_gateway is not None
            and self.permission_gateway_source in ("supplied", "adopted")
            and getattr(self.permission_gateway, "attach_to_books", True)
        ):
            for _book in (self.scoped_memory, self.shared_project_flow):
                _setter = getattr(_book, "set_permission_gateway", None)
                if callable(_setter):
                    try:
                        _setter(self.permission_gateway)
                    except Exception:  # noqa: BLE001 - attach is best-effort shape only
                        pass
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

        self.local_note_writer = local_note_writer
        self.browser_opener = browser_opener
        self.local_photo_reader = local_photo_reader
        self.search_provider = search_provider
        self.seo_auditor = seo_auditor
        self.personal_rule_store = personal_rule_store
        self.plugin_store_path = plugin_store_path
        self.hardware_bridge = hardware_bridge
        self.registry = build_typed_registry(
            self.notes,
            local_note_writer=local_note_writer,
            browser_opener=browser_opener,
            local_photo_reader=local_photo_reader,
            search_provider=search_provider,
            seo_auditor=seo_auditor,
            personal_rule_store=personal_rule_store,
            hardware_bridge=hardware_bridge,
        )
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
        # Slice 105: host-backed shipped tools (confined notes, https
        # opener) get evidence-backed registry verifiers; a caller-supplied
        # checker for the same tool still wins.
        merged_verifiers = dict(self.registry.verifiers())
        merged_verifiers.update(extra_verifiers or {})
        self.verifier = Verifier(merged_verifiers)
        # M5.1: same shared core as AgentRuntime. One approval path, one
        # verification path, one set of denial sentences.
        self._core = VerifiedExecutor(self.executor, self.verifier)
        self._approvals = DeferredApprovals()
        # Slice 68: receipt for the last verified tool success in this
        # invocation only. Cleared at every _run/confirm entry so a
        # plain chat answer never shows a stale receipt.
        self._last_receipt: dict[str, Any] = {}

        self.skills = SkillRegistry(self.registry.names())
        for skill in default_skills(self.registry.names()):
            self.skills.register(skill)
        # Slice 51: the slice-50 manifest gate wraps THIS registry object,
        # so register/enable/disable mutations after construction are the
        # ones the gate judges. It checks; the GatedExecutor below still
        # executes, verifies and can only be narrowed by the gate.
        self.skill_gate = SkillManifestGate(self.skills, clock=clock)
        # Owner item #4: declarative plugin library over the same
        # skill registry the gate judges. Persisted plugins reload
        # here; execution still goes only through execute_verified.
        self.plugins = PluginManager(
            self.skills,
            self.registry.names(),
            store_path=plugin_store_path,
            runner=self,
        )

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
        self._last_receipt = {}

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

        if peeked is not None and getattr(self, "permission_gateway", None) is not None:
            # Slice 62: a confirmation is not a grant. Recheck the
            # gateway at wake time - a grant revoked after the proposal
            # was deferred blocks the execution here.
            _peeked_args = peeked[1] if len(peeked) > 1 else {}
            gateway_decision = self._gateway_tool_decision(
                peeked[0], _peeked_args, confirmed=True
            )
            if gateway_decision is not None and not gateway_decision.allowed:
                reason = (
                    getattr(gateway_decision, "reason_code", "") or "gateway_denied"
                )
                self._approvals.discard(token)
                self.tracer.warn(
                    "permission.gateway_denied", tool=peeked[0], reason=reason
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
            self._record_receipt(tool, args)
            return Turn(f"Done. {outcome.payload}", Status.SUCCEEDED.value, tool=tool, verified=True)
        return Turn(denial_wording(outcome), outcome.status.value, tool=tool)

    def decline(self, token: str) -> Turn:
        self._approvals.discard(token)
        return Turn(casual_line("declined"), Status.SUCCEEDED.value)

    # -- the loop ----------------------------------------------------------
    def _run(self, text: str, lang: str) -> Turn:
        self._last_receipt = {}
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
        context = build_context(
            self.memory, self.owner, text, self.working,
            gateway=getattr(self, "permission_gateway", None),
        )
        # Routing/emotion are read-only context for the model. They are
        # computed outside it and can never widen a permission: the gate
        # below sees exactly the same allowlist either way.
        hint = f"Routing: agent={self.last_agent}, emotion={self.last_emotion}"
        context = f"{context}\n\n{hint}" if context else hint
        # Slice 51 + 91: scoped entries join by scope (owner-visible
        # only). Personal learned entries live ONLY in the scoped
        # store (never legacy-mirrored), so slice 91 admits personal
        # rows here deduplicated against the legacy texts actually
        # rendered above - mirrored personal facts still appear
        # exactly once via legacy, learned personal facts appear.
        scoped_block = self._scoped_context_block(text)
        if scoped_block:
            context = f"{context}\n\n{scoped_block}"
        if self.vault is not None:
            # Slice 62: vault recall reaches the model only when the
            # gateway allows shared-memory reads for this subject.
            vault_allowed = True
            _gateway = getattr(self, "permission_gateway", None)
            if _gateway is not None:
                try:
                    vault_allowed = bool(
                        _gateway.check_memory(self.owner, "shared", "read").allowed
                    )
                except Exception:  # noqa: BLE001 - gateway fault fails closed
                    vault_allowed = False
            try:
                vault_text = (
                    self.vault.recall_for_prompt(text, limit=3) if vault_allowed else ""
                )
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
                        casual_line("no_model"),
                        Status.UNKNOWN.value,
                        language=lang,
                    )
                self.working.add("user", text)
                self.working.add("jumi", answer)
                try:
                    self.last_rule_results = [r.as_dict() for r in _agent_rules.check_answer(answer, verified_tool=verified_tool)]
                except Exception:
                    pass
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

        return Turn(casual_line("partial"), Status.PARTIAL.value, language=lang)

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

    def _gateway_tool_decision(
        self, tool: Any, args: Any = None, confirmed: bool = False
    ) -> Any:
        """Slice 62 gateway verdict for one claimed tool, or None to skip.

        Only tools that touch gated resources are mapped; everything
        else returns None and the shipped skill/policy gates alone
        decide it. A gateway fault fails closed as a denial.
        """
        gateway = getattr(self, "permission_gateway", None)
        if gateway is None:
            return None
        name = tool.strip().lower() if isinstance(tool, str) else ""
        safe_args: dict[str, Any] = args if isinstance(args, dict) else {}

        def _arg_path() -> str:
            for key in ("path", "filename", "file", "resource_id", "calendar_id", "id"):
                value = safe_args.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            return ""

        def _arg_host() -> str:
            # Hostname only - the full URL (query/fragment) never
            # enters a gateway scope, receipt or audit surface.
            # Slice 105: reuse the browser tool's own https validator;
            # invalid links fail closed to "".
            raw = safe_args.get("url")
            if not isinstance(raw, str) or not raw.strip():
                return ""
            try:
                return validate_https_url(raw)[:200]
            except Exception:  # noqa: BLE001 - malformed URL fails closed
                return ""

        def _arg_search_host() -> str:
            # Slice 108: configured provider hostname only; an
            # unconfigured/foreign provider shape fails closed to "".
            host_fn = getattr(
                getattr(self, "search_provider", None), "host", None)
            if not callable(host_fn):
                return ""
            try:
                value = host_fn()
            except Exception:  # noqa: BLE001 - provider fault fails closed
                return ""
            return value[:200] if isinstance(value, str) else ""

        kwargs: dict[str, Any] = {}
        if name in ("send_note", "create_note", "note_create"):
            resource, capability = "memory", "write"
            kwargs = {"memory_scope": "shared"}
        elif name in (
            "read_note", "note_read", "list_notes", "note_list",
            "search_notes", "note_search",
        ):
            resource, capability = "memory", "read"
            kwargs = {"memory_scope": "shared"}
        elif name in ("file_read", "read_file"):
            resource, capability = "file", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name == "local_file_note_write":
            resource, capability = "file", "write"
            kwargs = {"resource_id": _arg_path()}
        elif name == "local_file_note_read":
            resource, capability = "file", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name == "local_file_note_list":
            resource, capability = "folder", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name == "local_file_note_search":
            # Query text is not a resource identifier and must not enter
            # gateway receipts/audit metadata. The confined host resolves
            # only its existing notes directory.
            resource, capability = "file", "read"
            kwargs = {"resource_id": ""}
        elif name == "local_photo_search":
            resource, capability = "folder", "read"
            kwargs = {"resource_id": ""}
        elif name == "local_photo_info":
            # Slice 106: confined photo metadata rides the same
            # file/read gateway resource as confined notes; the
            # broad media library has no gateway resource at all.
            resource, capability = "file", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name == "local_photo_list":
            resource, capability = "folder", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name == "browser_open_url":
            resource, capability = "browser", "execute"
            kwargs = {"resource_id": _arg_host()}
        elif name == "browser_search_web":
            # Slice 108: same gated browser/execute resource; the
            # scope id is the configured provider hostname only,
            # never the query or the full template/URL.
            resource, capability = "browser", "execute"
            kwargs = {"resource_id": _arg_search_host()}
        elif name in ("file_list", "list_files"):
            resource, capability = "folder", "read"
            kwargs = {"resource_id": _arg_path()}
        elif name.startswith("calendar"):
            capability = (
                "write"
                if any(word in name for word in ("create", "update", "delete", "write"))
                else "read"
            )
            resource = "calendar"
            kwargs = {"resource_id": _arg_path()}
        else:
            return None
        kind = "local" if self.owner == getattr(gateway, "owner_id", None) else "peer"
        try:
            return gateway.check(
                self.owner, kind, resource, capability,
                confirmed=confirmed, **kwargs,
            )
        except Exception:  # noqa: BLE001 - gateway fault fails closed
            import types as _types

            return _types.SimpleNamespace(allowed=False, reason_code="gateway_error")

    # -- slice 68: tool scope, approval detail, session allow, receipt ---
    def _tool_scope(self, tool: Any, args: Any = None) -> dict[str, Any] | None:
        """Gateway scope for one tool call, mirroring the shipped
        _gateway_tool_decision mapping exactly (that method is left
        untouched). None means unmapped: no session button, no
        permission detail beyond the tool name."""
        name = tool.strip().lower() if isinstance(tool, str) else ""
        safe_args: dict[str, Any] = args if isinstance(args, dict) else {}

        def _arg_path() -> str:
            for key in ("path", "filename", "file", "resource_id", "calendar_id", "id"):
                value = safe_args.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            return ""

        def _arg_host() -> str:
            # Slice 105: reuse the browser tool's own https validator;
            # invalid links fail closed to "".
            raw = safe_args.get("url")
            if not isinstance(raw, str) or not raw.strip():
                return ""
            try:
                return validate_https_url(raw)[:200]
            except Exception:  # noqa: BLE001 - malformed URL fails closed
                return ""

        def _arg_search_host() -> str:
            # Slice 108: configured provider hostname only; an
            # unconfigured/foreign provider shape fails closed to "".
            host_fn = getattr(
                getattr(self, "search_provider", None), "host", None)
            if not callable(host_fn):
                return ""
            try:
                value = host_fn()
            except Exception:  # noqa: BLE001 - provider fault fails closed
                return ""
            return value[:200] if isinstance(value, str) else ""

        project_id = safe_args.get("project_id") if isinstance(safe_args.get("project_id"), str) else ""
        scope: dict[str, Any] = {
            "tool": name,
            "resource": "",
            "capability": "",
            "resource_id": "",
            "memory_scope": "",
            "memory_destination": "",
            "project_id": project_id.strip(),
        }
        if name in ("send_note", "create_note", "note_create"):
            scope["resource"], scope["capability"] = "memory", "write"
            scope["memory_scope"] = "shared"
            scope["memory_destination"] = "Shared"
        elif name in ("read_note", "note_read", "list_notes", "note_list",
                      "search_notes", "note_search"):
            scope["resource"], scope["capability"] = "memory", "read"
            scope["memory_scope"] = "shared"
            scope["memory_destination"] = "Shared"
        elif name in ("file_read", "read_file"):
            scope["resource"], scope["capability"] = "file", "read"
            scope["resource_id"] = _arg_path()
        elif name == "local_file_note_write":
            scope["resource"], scope["capability"] = "file", "write"
            scope["resource_id"] = _arg_path()
        elif name == "local_file_note_read":
            scope["resource"], scope["capability"] = "file", "read"
            scope["resource_id"] = _arg_path()
        elif name == "local_file_note_list":
            scope["resource"], scope["capability"] = "folder", "read"
            scope["resource_id"] = _arg_path()
        elif name == "local_file_note_search":
            scope["resource"], scope["capability"] = "file", "read"
        elif name == "local_photo_search":
            scope["resource"], scope["capability"] = "folder", "read"
        elif name == "local_photo_info":
            scope["resource"], scope["capability"] = "file", "read"
            scope["resource_id"] = _arg_path()
        elif name == "local_photo_list":
            scope["resource"], scope["capability"] = "folder", "read"
            scope["resource_id"] = _arg_path()
        elif name == "browser_open_url":
            scope["resource"], scope["capability"] = "browser", "execute"
            scope["resource_id"] = _arg_host()
        elif name == "browser_search_web":
            scope["resource"], scope["capability"] = "browser", "execute"
            scope["resource_id"] = _arg_search_host()
        elif name in ("file_list", "list_files"):
            scope["resource"], scope["capability"] = "folder", "read"
            scope["resource_id"] = _arg_path()
        elif name.startswith("calendar"):
            scope["capability"] = (
                "write"
                if any(word in name for word in ("create", "update", "delete", "write"))
                else "read"
            )
            scope["resource"] = "calendar"
            scope["resource_id"] = _arg_path()
        else:
            return None
        return scope

    # Slice 68 owner refinement (Wabi-like split, in Jumi terms):
    # routine, reversible on-device reads already inside an exact
    # granted scope proceed without a fresh prompt (receipt/audit
    # still recorded); every consequential step prompts once.
    _ROUTINE_BLOCKED_TOKENS = (
        "delete", "share", "sync", "send", "write", "create", "update",
        "credential", "password", "secret", "pay", "payment", "external",
        "network", "upload", "purge", "remove", "drop", "execute",
    )

    def _is_routine_read_scope(self, tool: Any, scope: Any) -> bool:
        if not scope or scope.get("capability") != "read":
            return False
        name = tool.strip().lower() if isinstance(tool, str) else ""
        return not any(tok in name for tok in self._ROUTINE_BLOCKED_TOKENS)

    @staticmethod
    def _scope_key(scope: Any) -> tuple[str, str, str, str, str] | None:
        if not scope:
            return None
        return (
            str(scope.get("resource", "")), str(scope.get("capability", "")),
            str(scope.get("resource_id", "")), str(scope.get("memory_scope", "")),
            str(scope.get("project_id", "")),
        )

    def _group_count_for(self, token: Any, scope: Any) -> int:
        key = self._scope_key(scope)
        if key is None:
            return 1 if isinstance(token, str) and token else 0
        pending = getattr(self._approvals, "pending", None)
        if not callable(pending):
            return 1
        count = 0
        for _tok, p_tool, p_args in pending():
            if self._scope_key(self._tool_scope(p_tool, p_args)) == key:
                count += 1
        return count if count else 1

    def _has_session_allow(self, tool: Any, args: Any = None) -> bool:
        gateway = getattr(self, "permission_gateway", None)
        if gateway is None or not hasattr(gateway, "has_active_session_allow"):
            return False
        scope = self._tool_scope(tool, args)
        if scope is None or not self._is_routine_read_scope(tool, scope):
            return False
        try:
            return bool(gateway.has_active_session_allow(
                resource=scope["resource"],
                capability=scope["capability"],
                resource_id=scope["resource_id"],
                memory_scope=scope["memory_scope"],
                project_id=scope["project_id"],
            ))
        except Exception:  # noqa: BLE001 - fault fails closed
            return False

    def _record_receipt(self, tool: Any, args: Any = None) -> None:
        name = tool.strip().lower() if isinstance(tool, str) else ""
        scope = self._tool_scope(name, args) or {}
        shared = "Nothing"
        if "share" in name or "sync" in name:
            shared = "Approved shared destination"
        self._last_receipt = {
            "ok": True,
            "completed_locally": True,
            "tool": name,
            "resource": scope.get("resource", ""),
            "resource_id": scope.get("resource_id", ""),
            "capability": scope.get("capability", ""),
            "memory_scope": scope.get("memory_scope", ""),
            "memory_destination": scope.get("memory_destination", ""),
            "project_id": scope.get("project_id", ""),
            "shared_externally": shared,
        }

    def last_receipt(self) -> dict[str, Any]:
        return dict(self._last_receipt)

    def approval_detail(self, token: Any) -> dict[str, Any]:
        """Peek (non-consuming) detail for one pending approval token.
        Only fields the stored proposal actually supplies; purpose is
        "" unless the proposal args carry one. Content-free ids only."""
        base: dict[str, Any] = {
            "ok": False, "reason": "expired", "token": "",
            "tool": "", "action_title": "", "resource": "",
            "resource_id": "", "capability": "", "memory_scope": "",
            "memory_destination": "", "project_id": "", "purpose": "",
            "duration": "Once", "has_mapping": False, "session_allowed": False,
            "group_count": 0, "routine_read": False, "requires_prompt": True,
        }
        peeked = self._approvals.peek(token) if isinstance(token, str) else None
        if peeked is None:
            return base
        tool, args = peeked
        safe_args: dict[str, Any] = args if isinstance(args, dict) else {}
        scope = self._tool_scope(tool, safe_args)
        purpose = safe_args.get("purpose")
        routine = self._is_routine_read_scope(tool, scope)
        session_ok = self._has_session_allow(tool, safe_args) if scope else False
        base.update({
            "ok": True,
            "reason": "ok",
            "token": token,
            "tool": tool,
            "action_title": tool,
            "purpose": purpose.strip() if isinstance(purpose, str) else "",
            "group_count": self._group_count_for(token, scope),
            "routine_read": routine,
            "requires_prompt": not (routine and session_ok),
        })
        if scope is not None:
            base.update({
                "resource": scope["resource"],
                "resource_id": scope["resource_id"],
                "capability": scope["capability"],
                "memory_scope": scope["memory_scope"],
                "memory_destination": scope["memory_destination"],
                "project_id": scope["project_id"],
                "has_mapping": True,
                "session_allowed": session_ok,
            })
        return base

    def grant_session_allow_for_token(self, token: Any) -> dict[str, Any]:
        """Create the owner-local session allow for a peeked token's
        exact mapped scope. Peek only - the token itself is NOT
        consumed here; the caller then confirms it unchanged."""
        empty = {"ok": False, "reason": "no_mapping", "grant_id": ""}
        gateway = getattr(self, "permission_gateway", None)
        if gateway is None or not hasattr(gateway, "grant_session_allow"):
            return {**empty, "reason": "no_gateway"}
        peeked = self._approvals.peek(token) if isinstance(token, str) else None
        if peeked is None:
            return {**empty, "reason": "expired"}
        scope = self._tool_scope(peeked[0], peeked[1])
        if scope is None:
            return empty
        if not self._is_routine_read_scope(peeked[0], scope):
            return {"ok": False, "reason": "consequential_prompt_required",
                    "grant_id": ""}
        try:
            grant_id = gateway.grant_session_allow(
                resource=scope["resource"],
                capability=scope["capability"],
                resource_id=scope["resource_id"],
                memory_scope=scope["memory_scope"],
                project_id=scope["project_id"],
            )
        except Exception:  # noqa: BLE001 - fault fails closed
            grant_id = ""
        gid = grant_id if isinstance(grant_id, str) else ""
        return {"ok": bool(gid), "reason": "ok" if gid else "grant_denied",
                "grant_id": gid}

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
        # Cloud-8 Item 1: enforced agent rules, fail-closed, before any
        # handler. Narrow hard blocks only (schema described when a
        # described set is known to the registry, instruction-override
        # data, empty required write args). Metadata only in tracer.
        try:
            _described = None
            _reg = getattr(self, "registry", None)
            _names_fn = getattr(_reg, "names", None)
            if callable(_names_fn):
                _described = _names_fn()
            _rule = _agent_rules.check_tool_call(tool, args, _described)
        except Exception:
            _rule = _agent_rules.RuleResult("read_schema_first", False, True, "rule_schema_not_described")
        self.last_rule_results = [_rule.as_dict()]
        if _rule.blocked:
            self.tracer.warn("rule.blocked", tool=tool, reason=_rule.reason)
            return Outcome(Status.BLOCKED, _rule.reason)
        worst = self._worst_skill_decision(tool)
        if worst is not None and worst.decision == DENY:
            self.tracer.warn("skill.gate_denied", tool=tool, reason=worst.reason_code)
            return Outcome(Status.BLOCKED, f"skill_manifest_denied:{worst.reason_code}")
        if worst is not None and worst.decision == CONFIRM:
            # Slice 68: an active owner-local session allow for this
            # exact mapped scope skips only the confirmation prompt.
            # DENY above is never widened; unmapped tools never match.
            if not self._has_session_allow(tool, args):
                self.tracer.info("skill.gate_confirm", tool=tool, reason=worst.reason_code)
                return Outcome(Status.NEEDS_CONFIRMATION, "approval_required")
        # Slice 62: after the skill gates, the permission gateway is
        # checked at execution time. Denied (default for peer subjects
        # with no live grant) never reaches a handler.
        gateway_decision = self._gateway_tool_decision(tool, args, confirmed=False)
        if gateway_decision is not None and not gateway_decision.allowed:
            reason = (
                getattr(gateway_decision, "reason_code", "") or "gateway_denied"
            )
            self.tracer.warn(
                "permission.gateway_denied", tool=tool, reason=reason
            )
            return Outcome(Status.BLOCKED, f"permission_gateway_denied:{reason}")
        verified = self._core.run(tool, args)
        self.tracer.info("tool.executed", tool=tool, status=verified.status.value)
        if verified.is_success:
            self._record_receipt(tool, args)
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
        rows = self.scoped_memory.recall(
            who, query, scope=scope, project_id=project_id, limit=limit
        )
        # Slice 62: a foreign store without its own gateway attachment
        # still gets the orchestrator-level gateway filter (grouped by
        # scope/project so one verdict covers each group).
        gateway = getattr(self, "permission_gateway", None)
        # Slice 63 Patch D: the orchestrator-level filter applies only
        # to supplied/adopted enforcing gateways. An auto-created or
        # bridge mirror-mode gateway must not re-filter legacy
        # ledger-only peer project recall.
        if (
            gateway is not None
            and getattr(self, "permission_gateway_source", "none")
            in ("supplied", "adopted")
            and getattr(gateway, "attach_to_books", True)
            and getattr(self.scoped_memory, "_permission_gateway", None) is None
        ):
            verdicts: dict[tuple[str, str], bool] = {}
            kept: list[Any] = []
            for row in rows:
                scope_value = (
                    row.scope.value if hasattr(row.scope, "value") else str(row.scope)
                )
                key = (scope_value, row.project_id)
                if key not in verdicts:
                    try:
                        verdicts[key] = bool(
                            gateway.check_memory(
                                who, scope_value, "read",
                                project_id=row.project_id,
                            ).allowed
                        )
                    except Exception:  # noqa: BLE001 - gateway fault fails closed
                        verdicts[key] = False
                if verdicts[key]:
                    kept.append(row)
            rows = kept
        return rows

    def _scoped_context_block(self, query: str = "") -> str:
        """Owner-visible scoped entries, bounded (slice 91: personal).

        Project/shared/temporary rows join by scope as since slice
        51. Personal rows join too, under the same two guards
        build_context applies above: they render only when the
        gateway allows a personal read (denied or faulting gateway
        = excluded, fail closed), and they are deduplicated
        against the legacy texts this turn actually rendered
        (same owner, same query, same limit=5), so a
        turn-mirrored Personal fact appears exactly once via the
        legacy context while a learned Personal fact - scoped
        store only, never mirrored - appears once here. A
        scoped-store fault degrades to the legacy context alone;
        it can never fail or widen the turn.
        """
        try:
            gateway = getattr(self, "permission_gateway", None)
            personal_allowed = True
            if gateway is not None:
                try:
                    personal_allowed = bool(
                        gateway.check_memory(
                            self.owner, "personal", "read"
                        ).allowed
                    )
                except Exception:  # noqa: BLE001 - gateway fault fails closed
                    personal_allowed = False
            legacy_texts: set[str] = set()
            if personal_allowed:
                try:
                    legacy_texts = {
                        row.text
                        for row in self.memory.recall(self.owner, query, limit=5)
                    }
                except Exception:  # noqa: BLE001 - dedup degrades, turn stands
                    legacy_texts = set()
            rows: list[Any] = []
            for scope in (
                MemoryScope.PERSONAL,
                MemoryScope.PROJECT,
                MemoryScope.SHARED,
                MemoryScope.TEMPORARY,
            ):
                if scope is MemoryScope.PERSONAL and not personal_allowed:
                    continue
                scoped_rows = self.scoped_memory.recall(
                    self.owner, "", scope=scope, limit=5
                )
                if scope is MemoryScope.PERSONAL:
                    scoped_rows = [
                        row for row in scoped_rows
                        if row.text not in legacy_texts
                    ]
                rows.extend(scoped_rows)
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
        self, text: str, flow_id: Any = None, by: Any = None,
        *, confirmed: bool = False,
    ) -> int:
        """Sync one PROJECT entry. Needs can_collaborate(write); else -1."""
        actor = self.owner if by is None else by
        flow_id_resolved = self._resolve_flow_id(flow_id)
        try:
            return self.shared_project_flow.sync(
                flow_id_resolved, actor, text, confirmed=confirmed
            )
        except TypeError:
            # Foreign/older flow without the slice-62 confirmation kwarg.
            return self.shared_project_flow.sync(flow_id_resolved, actor, text)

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

    def forget_and_export_shared_entry(
        self, entry_id: Any, flow_id: Any = None, by: Any = None, *,
        ttl_seconds: Any = 600, now_epoch: Any = None,
    ) -> tuple[str | None, str, dict[str, Any]]:
        """Slice 60: forget locally AND sign the forget envelope, once.

        Peer-side forget symmetry over the slice-58 manual handoff:
        the configured owner (this device's jumi id) forgets ONE
        registered PROJECT sync entry of one flow - their own
        entry as its author, or, as flow owner, one peer-authored
        entry - and gets the signed `forget` envelope for the peer
        in the same call. Every shipped gate is re-checked before
        anything is signed or deleted (actor, registration,
        stored author/scope/project, space-entry exclusion,
        paired pairing); the envelope is made first because the
        maker needs the stored entry, then the local entry is
        deleted through the flow's author/owner forget primitives.
        Any failure before the delete touches nothing locally.
        Returns content-free meta ids only - the envelope text is
        the host handoff payload. Never reached from transcript.
        """
        meta: dict[str, Any] = {
            "pairing_id": "", "kind": "forget", "flow_id": "",
            "entry_id": 0, "grant_id": "",
        }
        if self.pairing_book is None:
            return None, "no_pairing_book", meta
        book = self.pairing_book
        if isinstance(entry_id, bool) or not isinstance(entry_id, int) or entry_id <= 0:
            return None, "entry_id_required", meta
        meta["entry_id"] = entry_id
        actor = self._pairing_clean(self.owner if by is None else by)
        if not actor or actor != self._pairing_clean(self.owner):
            return None, "forget_denied", meta
        resolved = self._resolve_flow_id(flow_id)
        run = self.shared_project_flow.get_run(resolved) if resolved else None
        if run is None:
            return None, "no_local_flow", meta
        meta["flow_id"] = run.flow_id
        participants = {run.owner_jumi, run.peer_jumi}
        if actor not in participants:
            return None, "wrong_actor", meta
        lookup = getattr(self.scoped_memory, "entry_by_id", None)
        entry = lookup(entry_id) if callable(lookup) else None
        if entry is None:
            return None, "unknown_entry", meta
        if entry.scope is not MemoryScope.PROJECT:
            return None, "bad_scope", meta
        if entry.project_id != run.project_id:
            return None, "foreign_entry", meta
        if entry_id == run.space_entry_id:
            return None, "foreign_entry", meta
        registered = ""
        getter = getattr(
            self.shared_project_flow, "registered_entry_owner", None
        )
        if callable(getter):
            try:
                registered = getter(run.flow_id, entry_id) or ""
            except Exception:  # noqa: BLE001 - fails closed
                registered = ""
        if registered != entry.owner:
            return None, "foreign_entry", meta
        is_author = entry.owner == actor
        is_owner_forget = (
            actor == run.owner_jumi and entry.owner == run.peer_jumi
        )
        if not is_author and not is_owner_forget:
            return None, "foreign_entry", meta
        other = run.peer_jumi if actor == run.owner_jumi else run.owner_jumi
        now = self._pairing_now(now_epoch)
        record = book.find_pairing(actor, other, now_epoch=now)
        if record is None or record.state != "paired":
            return None, "pairing_not_paired", meta
        envelope_text, reason, make_meta = self.make_shared_envelope(
            "forget", run.flow_id, entry_id=entry_id,
            ttl_seconds=ttl_seconds, now_epoch=now,
        )
        made = dict(make_meta or {})
        made.setdefault("pairing_id", "")
        if envelope_text is None:
            return None, reason, made
        made["made"] = True
        if is_author:
            forget = getattr(
                self.shared_project_flow, "forget_author_entry", None
            )
            forgotten = (
                bool(forget(run.flow_id, entry_id, actor))
                if callable(forget)
                else False
            )
        else:
            forgotten = self.forget_shared_project_entry(
                entry_id, run.flow_id, actor
            )
        if not forgotten:
            return None, "forget_denied", made
        return envelope_text, "ok", made

    # -- pairing / signed envelopes (slice 58, manual handoff) --------
    # Delegation only: the PairingBook owns identity, sequence and
    # replay; the flow/ledger own every project gate; this layer wires
    # verified envelopes to the flow's receive_* methods. With no
    # pairing book configured every entry point fails closed
    # (`no_pairing_book`). Nothing here is reachable from transcript
    # text: `handle()` stays check-only. Returns are
    # (payload|None, reason, meta) / (ok, reason, meta) with
    # content-free meta ids only - the envelope text itself is the
    # host's handoff payload (QR/file/copied text), shown by the host.

    @staticmethod
    def _pairing_clean(value: Any) -> str:
        return value.strip() if isinstance(value, str) else ""

    def _pairing_now(self, now_epoch: Any) -> float:
        if now_epoch is not None:
            try:
                return float(now_epoch)
            except (TypeError, ValueError):
                pass
        book = self.pairing_book
        clock = getattr(book, "_clock", None)
        if callable(clock):
            try:
                return float(clock())
            except Exception:  # noqa: BLE001 - clock fault degrades below
                pass
        import time as _time

        return float(_time.time())

    @staticmethod
    def _pairing_ttl(ttl_seconds: Any) -> float | None:
        try:
            ttl = float(ttl_seconds)
        except (TypeError, ValueError):
            return None
        if ttl != ttl or ttl in (float("inf"), float("-inf")) or ttl <= 0:
            return None
        return ttl

    def create_pairing_invite(
        self, peer_jumi: Any, ttl_seconds: Any = 600, *,
        pairing_id: Any = None, nonce: Any = None, now_epoch: Any = None,
    ) -> tuple[str | None, str, str]:
        if self.pairing_book is None:
            return None, "no_pairing_book", ""
        book = self.pairing_book
        peer = self._pairing_clean(peer_jumi)
        if not peer or peer == self.owner:
            return None, "peer_required", ""
        ttl = self._pairing_ttl(ttl_seconds)
        if ttl is None:
            return None, "bad_expiry", ""
        now = self._pairing_now(now_epoch)
        pid = self._pairing_clean(pairing_id) or book.fresh_pairing_id()
        nonce_a = self._pairing_clean(nonce) or book.fresh_nonce()
        record, reason = book.begin_invite(
            self.owner, peer, pid, nonce_a, now + ttl, now_epoch=now
        )
        if record is None:
            return None, reason, pid
        envelope = book.make_handshake_envelope(
            record, PAIR_INVITE, {"nonce_a": nonce_a}, now_epoch=now
        )
        return book.envelope_to_text(envelope), "ok", pid

    def accept_pairing_invite(
        self, invite_text: Any, nonce: Any = None, now_epoch: Any = None,
    ) -> tuple[str | None, str, str]:
        if self.pairing_book is None:
            return None, "no_pairing_book", ""
        book = self.pairing_book
        envelope, reason = book.parse_envelope(invite_text)
        if envelope is None:
            return None, reason, ""
        pid = self._pairing_clean(envelope.get("pairing_id"))
        if envelope.get("kind") != PAIR_INVITE:
            return None, "unknown_kind", pid
        if self._pairing_clean(envelope.get("recipient_jumi")) != self.owner:
            return None, "wrong_recipient", pid
        now = self._pairing_now(now_epoch)
        expires = envelope.get("expires_at_epoch")
        if not isinstance(expires, (int, float)) or isinstance(expires, bool) or expires < now:
            return None, "expired", pid
        body = envelope.get("body") or {}
        nonce_a = self._pairing_clean(body.get("nonce_a"))
        if not nonce_a:
            return None, "bad_envelope", pid
        nonce_b = self._pairing_clean(nonce) or book.fresh_nonce()
        record, reason = book.accept_invite(
            self.owner,
            self._pairing_clean(envelope.get("sender_jumi")),
            pid, nonce_a, nonce_b, expires, now_epoch=now,
        )
        if record is None:
            return None, reason, pid
        accept = book.make_handshake_envelope(
            record, PAIR_ACCEPT, {"nonce_b": nonce_b}, now_epoch=now
        )
        return book.envelope_to_text(accept), "ok", pid

    def confirm_pairing(
        self, accept_text: Any, now_epoch: Any = None,
    ) -> tuple[str | None, str, str]:
        if self.pairing_book is None:
            return None, "no_pairing_book", ""
        book = self.pairing_book
        envelope, reason = book.parse_envelope(accept_text)
        if envelope is None:
            return None, reason, ""
        pid = self._pairing_clean(envelope.get("pairing_id"))
        if envelope.get("kind") != PAIR_ACCEPT:
            return None, "unknown_kind", pid
        if self._pairing_clean(envelope.get("recipient_jumi")) != self.owner:
            return None, "wrong_recipient", pid
        now = self._pairing_now(now_epoch)
        expires = envelope.get("expires_at_epoch")
        if not isinstance(expires, (int, float)) or isinstance(expires, bool) or expires < now:
            return None, "expired", pid
        body = envelope.get("body") or {}
        nonce_b = self._pairing_clean(body.get("nonce_b"))
        if not nonce_b:
            return None, "bad_envelope", pid
        record, reason = book.confirm_local(
            pid, nonce_b,
            self._pairing_clean(envelope.get("sender_jumi")),
            now_epoch=now,
        )
        if record is None:
            return None, reason, pid
        confirm_env = book.make_confirm_envelope(record, now_epoch=now)
        return book.envelope_to_text(confirm_env), "ok", pid

    def make_shared_envelope(
        self, kind: Any, flow_id: Any = None, *,
        text: Any = None, entry_id: Any = None, grant_id: Any = None,
        ttl_seconds: Any = 600, now_epoch: Any = None,
    ) -> tuple[str | None, str, dict[str, Any]]:
        """Maker side: one signed application envelope for a local flow.

        Every local gate is re-checked HERE before signing (sender
        role, flow state, the stored entry/grant row), so an envelope
        this device would refuse locally is never put on the wire;
        the receiver then re-checks everything again on its own books.
        `text` is accepted for host symmetry but never trusted: sync
        bodies are read from the stored entry by id.
        """
        meta: dict[str, Any] = {
            "pairing_id": "", "kind": "", "flow_id": "",
            "entry_id": 0, "grant_id": "",
        }
        if self.pairing_book is None:
            return None, "no_pairing_book", meta
        book = self.pairing_book
        clean_kind = self._pairing_clean(kind)
        meta["kind"] = clean_kind
        if (
            clean_kind not in ENVELOPE_KINDS
            or clean_kind in (PAIR_INVITE, PAIR_ACCEPT, PAIR_CONFIRM)
        ):
            return None, "unknown_kind", meta
        resolved = self._resolve_flow_id(flow_id)
        run = self.shared_project_flow.get_run(resolved) if resolved else None
        if run is None:
            return None, "no_local_flow", meta
        meta["flow_id"] = run.flow_id
        participants = {run.owner_jumi, run.peer_jumi}
        if self.owner not in participants:
            return None, "wrong_actor", meta
        other = run.peer_jumi if self.owner == run.owner_jumi else run.owner_jumi
        now = self._pairing_now(now_epoch)
        record = book.find_pairing(self.owner, other, now_epoch=now)
        if record is None or record.state != "paired":
            return None, "pairing_not_paired", meta
        meta["pairing_id"] = record.pairing_id
        state = run.state
        body: dict[str, Any] = {}
        is_owner_side = self.owner == run.owner_jumi
        is_peer_side = self.owner == run.peer_jumi
        if clean_kind == "invite":
            if not is_owner_side:
                return None, "wrong_actor", meta
            if state.value not in ("invited", "permission_checked"):
                return None, "state_denied", meta
        elif clean_kind == "check":
            if state.value in ("declined", "expired", "revoked"):
                return None, "state_denied", meta
        elif clean_kind == "check_result":
            if state.value in ("declined", "expired", "revoked"):
                return None, "state_denied", meta
            body = {"present": bool(run.grant_present)}
        elif clean_kind == "approve":
            if not is_peer_side:
                return None, "wrong_actor", meta
            if state.value not in (
                "permission_checked", "approved",
                "shared_space_created", "synced",
            ):
                return None, "state_denied", meta
        elif clean_kind == "decline":
            if not is_peer_side:
                return None, "wrong_actor", meta
            if state.value not in ("invited", "permission_checked", "declined"):
                return None, "state_denied", meta
        elif clean_kind == "create":
            if not is_owner_side:
                return None, "wrong_actor", meta
            if state.value not in (
                "approved", "shared_space_created", "synced",
            ):
                return None, "state_denied", meta
        elif clean_kind == "grant":
            gid = self._pairing_clean(grant_id)
            meta["grant_id"] = gid
            if not gid:
                return None, "grant_id_required", meta
            getter = getattr(self.network_ledger, "get_grant", None)
            grant = getter(gid) if callable(getter) else None
            if grant is None:
                return None, "unknown_grant", meta
            if grant.kind is not ResourceKind.PROJECT:
                return None, "bad_scope", meta
            if grant.resource_id != run.project_id:
                return None, "foreign_grant", meta
            if grant.grantor != self.owner or grant.grantee != other:
                return None, "foreign_grant", meta
            if grant.revoked:
                return None, "grant_denied", meta
            body = {
                "grant_id": gid, "grantor": grant.grantor,
                "grantee": grant.grantee, "actions": list(grant.actions),
            }
        elif clean_kind == "sync":
            eid = entry_id
            if isinstance(eid, bool) or not isinstance(eid, int) or eid <= 0:
                return None, "entry_id_required", meta
            meta["entry_id"] = eid
            lookup = getattr(self.scoped_memory, "entry_by_id", None)
            entry = lookup(eid) if callable(lookup) else None
            if entry is None:
                return None, "unknown_entry", meta
            if entry.scope is not MemoryScope.PROJECT:
                return None, "bad_scope", meta
            if entry.project_id != run.project_id:
                return None, "foreign_entry", meta
            if entry.owner != self.owner:
                return None, "foreign_entry", meta
            if self.peer_e2e_book is not None:
                # Slice 69: encrypt for the pinned peer key. The AAD
                # binds this exact envelope (flow/pairing/sender/
                # recipient/msg/project), so the msg_id is predicted
                # from the pairing book's next sequence - the same
                # seq `make_envelope` assigns just below.
                peek = getattr(book, "peek_next_seq", None)
                try:
                    seq = int(peek(record)) if callable(peek) else 0
                except Exception:  # noqa: BLE001 - fail closed
                    seq = 0
                if seq <= 0:
                    return None, "e2e_unavailable", meta
                packet, e2e_reason = self.peer_e2e_book.encrypt_text(
                    entry.text,
                    recipient_jumi=other,
                    flow_id=run.flow_id,
                    pairing_id=record.pairing_id,
                    msg_id=f"{record.pairing_id}:{self.owner}:{seq}",
                    project_id=run.project_id,
                )
                if packet is None:
                    return None, e2e_reason or "e2e_unavailable", meta
                body = {
                    "text": json.dumps(
                        packet, sort_keys=True,
                        separators=(",", ":"), ensure_ascii=False,
                    ),
                    "scope": "project",
                    "entry_id": int(entry.id),
                    "e2e": 1,
                }
            else:
                # Slice 90: explicit plaintext marker. A book-less
                # legacy sync is labelled plain on the wire (e2e 0),
                # never encrypted; the configured-book branch above
                # encrypts or returns a failure reason and never
                # falls back to this marker.
                body = {
                    "text": entry.text, "scope": "project",
                    "entry_id": int(entry.id),
                    "e2e": 0,
                }
        elif clean_kind == "revoke":
            if not is_owner_side:
                return None, "wrong_actor", meta
            if state.value in ("declined", "expired"):
                return None, "state_denied", meta
        elif clean_kind == "revoke_grant":
            gid = self._pairing_clean(grant_id)
            meta["grant_id"] = gid
            if not gid:
                return None, "grant_id_required", meta
            getter = getattr(self.network_ledger, "get_grant", None)
            grant = getter(gid) if callable(getter) else None
            if grant is None:
                return None, "unknown_grant", meta
            if grant.grantor != self.owner:
                return None, "wrong_actor", meta
            if not grant.revoked:
                return None, "state_denied", meta
            body = {"grant_id": gid}
        elif clean_kind == "forget":
            eid = entry_id
            if isinstance(eid, bool) or not isinstance(eid, int) or eid <= 0:
                return None, "entry_id_required", meta
            meta["entry_id"] = eid
            lookup = getattr(self.scoped_memory, "entry_by_id", None)
            entry = lookup(eid) if callable(lookup) else None
            body_id = eid
            if entry is None:
                # Absent locally: only the flow owner may reference a
                # peer entry id (the receiver mirrors/re-checks it);
                # anyone else gets the content-free unknown_entry.
                if not is_owner_side:
                    return None, "unknown_entry", meta
            else:
                if entry.scope is not MemoryScope.PROJECT:
                    return None, "bad_scope", meta
                if entry.project_id != run.project_id:
                    return None, "foreign_entry", meta
                if eid == run.space_entry_id:
                    return None, "foreign_entry", meta
                if entry.owner == self.owner:
                    pass  # author-side id is this local id
                elif is_owner_side and entry.owner == run.peer_jumi:
                    # Owner forgetting a peer entry: the body carries
                    # the AUTHOR-side id (slice 60), resolved through
                    # this book's mirror map - never the owner's
                    # local id, which means nothing on the peer book.
                    remote = 0
                    finder = getattr(
                        self.shared_project_flow, "mirror_remote_id", None
                    )
                    if callable(finder):
                        try:
                            remote = int(finder(run.flow_id, eid) or 0)
                        except Exception:  # noqa: BLE001 - fails closed
                            remote = 0
                    if remote <= 0:
                        return None, "unknown_entry", meta
                    body_id = remote
                else:
                    return None, "foreign_entry", meta
            body = {"entry_id": body_id}
        envelope, reason = book.make_envelope(
            record, clean_kind, body,
            project_id=run.project_id, flow_id_hint=run.flow_id,
            ttl_seconds=ttl_seconds, now_epoch=now,
        )
        if envelope is None:
            return None, reason, meta
        return book.envelope_to_text(envelope), "ok", meta

    def import_shared_envelope(
        self, envelope_text: Any, now_epoch: Any = None,
    ) -> tuple[bool, str, dict[str, Any]]:
        """Receiver side: verify one envelope, then route by kind.

        Transport verification (pairing known, peer/recipient,
        expiry, HMAC signature, replay, exact next sequence) runs
        first. A verified application envelope is CONSUMED at the
        transport layer even when the project gate then denies it -
        the sender's sequence moves on, so a denied sync can be
        followed by a grant envelope and a fresh sync. The local run
        is resolved by (project_id, sender/recipient pair), never by
        the sender's flow_id hint, and every receive_* re-checks its
        gate on these books. pair_confirm completes a pending
        pairing; pair_invite/pair_accept are refused here because the
        dedicated handshake methods own them.
        """
        meta: dict[str, Any] = {
            "pairing_id": "", "kind": "", "flow_id": "",
            "entry_id": 0, "grant_id": "", "consumed": False,
        }
        if self.pairing_book is None:
            return False, "no_pairing_book", meta
        book = self.pairing_book
        flow = self.shared_project_flow
        envelope, reason = book.parse_envelope(envelope_text)
        if envelope is None:
            return False, reason, meta
        meta["pairing_id"] = self._pairing_clean(envelope.get("pairing_id"))
        meta["kind"] = self._pairing_clean(envelope.get("kind"))
        kind = meta["kind"]
        now = self._pairing_now(now_epoch)
        if kind == PAIR_CONFIRM:
            _verified, reason, _record = book.verify_envelope(
                envelope, now_epoch=now
            )
            if _verified is None:
                return False, reason, meta
            _record2, reason2 = book.mark_paired_by_confirm(
                meta["pairing_id"], now_epoch=now
            )
            if _record2 is None:
                return False, reason2, meta
            return True, "ok", meta
        if kind in (PAIR_INVITE, PAIR_ACCEPT):
            return False, "unknown_kind", meta
        _verified, reason, _record = book.verify_envelope(
            envelope, now_epoch=now
        )
        if _verified is None:
            return False, reason, meta
        book.consume_envelope(envelope)
        meta["consumed"] = True
        sender = self._pairing_clean(envelope.get("sender_jumi"))
        recipient = self._pairing_clean(envelope.get("recipient_jumi"))
        project_id = self._pairing_clean(envelope.get("project_id"))
        if not project_id:
            return False, "bad_envelope", meta
        finder = getattr(flow, "find_run", None)
        run = finder(project_id, sender, recipient) if callable(finder) else None
        body = envelope.get("body") or {}

        def _call(name, *args, **kwargs):
            method = getattr(flow, name, None)
            if not callable(method):
                return False, "receive_unsupported", ""
            return method(*args, **kwargs)

        if kind == "invite":
            # First contact: no local run exists yet, so the run is
            # created from the verified sender/recipient pair itself
            # (sender is the flow owner by the maker-side guard).
            if run is not None and sender != run.owner_jumi:
                return False, "wrong_actor", meta
            ok, reason, _val = _call(
                "receive_invite", project_id, sender, recipient
            )
            if ok:
                meta["flow_id"] = _val or ""
            return bool(ok), reason, meta
        if run is None:
            return False, "no_local_flow", meta
        meta["flow_id"] = run.flow_id
        if kind == "check":
            ok, reason, _val = _call("receive_check", run.flow_id, sender)
        elif kind == "check_result":
            ok, reason, _val = _call(
                "receive_check_result", run.flow_id, sender,
                body.get("present") is True,
            )
        elif kind == "approve":
            ok, reason, _val = _call("receive_approve", run.flow_id, sender)
        elif kind == "decline":
            ok, reason, _val = _call("receive_decline", run.flow_id, sender)
        elif kind == "create":
            ok, reason, _val = _call("receive_create_space", run.flow_id, sender)
        elif kind == "grant":
            grantor = self._pairing_clean(body.get("grantor"))
            grantee = self._pairing_clean(body.get("grantee"))
            if grantor != sender:
                return False, "foreign_grant", meta
            actions = body.get("actions")
            if not isinstance(actions, (list, tuple)):
                return False, "grant_denied", meta
            ok, reason, _val = _call(
                "receive_grant", run.flow_id, grantor, grantee, actions,
                remote_grant_id=self._pairing_clean(body.get("grant_id")),
            )
            if ok:
                meta["grant_id"] = _val or ""
        elif kind == "sync":
            scope = body.get("scope")
            if scope != "project":
                return False, "bad_scope", meta
            sync_text = body.get("text")
            if not isinstance(sync_text, str):
                return False, "bad_envelope", meta
            e2e_marker = body.get("e2e")
            if type(e2e_marker) is int and e2e_marker == 1:
                # Slice 69: an E2E packet decrypts only here, after
                # transport verification consumed this envelope, and
                # only with a configured book + pinned sender key +
                # live ledger grants. Any failure is the one generic
                # `e2e_decrypt_failed`; ciphertext never lands as a
                # stored entry, and there is no plaintext fallback.
                if self.peer_e2e_book is None:
                    return False, "e2e_unavailable", meta
                try:
                    packet = json.loads(sync_text)
                except (TypeError, ValueError):
                    return False, "e2e_decrypt_failed", meta
                plain, _e2e_reason = self.peer_e2e_book.decrypt_packet(
                    packet,
                    sender_jumi=sender,
                    recipient_jumi=recipient,
                    flow_id=run.flow_id,
                    pairing_id=self._pairing_clean(
                        envelope.get("pairing_id")
                    ),
                    msg_id=self._pairing_clean(envelope.get("msg_id")),
                    project_id=project_id,
                )
                if plain is None:
                    return False, "e2e_decrypt_failed", meta
                sync_text = plain
            elif "e2e" in body and not (
                type(e2e_marker) is int and e2e_marker == 0
            ):
                # Slice 90: only exact int 0 is explicit plaintext and
                # exact int 1 (above) is E2E. Every other present
                # marker (2, "1", 1.0, true/false, null, ...) is a
                # bad envelope - never a silent plaintext downgrade.
                # An absent marker keeps the pre-90 legacy import.
                return False, "bad_envelope", meta
            ok, reason, _val = _call(
                "receive_sync", run.flow_id, sender, sync_text,
                remote_entry_id=body.get("entry_id"), scope=scope,
            )
            if ok:
                meta["entry_id"] = int(_val) if isinstance(_val, int) else 0
        elif kind == "revoke":
            ok, reason, _val = _call("receive_revoke", run.flow_id, sender)
        elif kind == "revoke_grant":
            remote_gid = self._pairing_clean(body.get("grant_id"))
            ok, reason, _val = _call(
                "receive_revoke_grant", run.flow_id, remote_gid, sender
            )
            if ok:
                meta["grant_id"] = remote_gid
        elif kind == "forget":
            ok, reason, _val = _call(
                "receive_forget", run.flow_id, sender, body.get("entry_id")
            )
            if ok:
                meta["entry_id"] = int(_val) if isinstance(_val, int) else 0
        else:
            return False, "unknown_kind", meta
        return bool(ok), reason, meta

    def _defer(self, tool: str, args: dict[str, Any]) -> str:
        return self._approvals.mint(tool, args)

    def defer_call(self, tool: str, args: dict[str, Any]) -> str:
        """Public defer seam for the plugin runner (same mint path)."""
        return self._defer(tool, args)

    def install_plugin(self, spec: Any, source: Any = None) -> dict[str, Any]:
        return self.plugins.install(spec, source=source)

    def run_plugin(self, name: Any, inputs: Any = None) -> dict[str, Any]:
        return self.plugins.run(name, inputs)

    def resume_plugin(self) -> dict[str, Any]:
        return self.plugins.resume()

    def plugins_status(self) -> dict[str, Any]:
        return self.plugins.status()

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

"""Chaquopy entrypoint called from JumiRuntime / ChaquopyVoiceTransport.

Kotlin resolves this module by name (`jumi_runtime.android_bridge`) and invokes
its top-level functions via PyObject.callAttr:

    callAttr("handle", command, locked)   -> dict
    callAttr("confirm", token, locked)    -> dict
    callAttr("decline", token, false)     -> dict

Returned dict keys: `spoken`, `status`, `pending_token` - mapping 1:1 onto
JumiCoreBridge.TransportReply. That three-key contract is FROZEN: the Kotlin
side reads exactly those names, so nothing else may be added to the wire dict.

M5.0: this bridge now drives the UNIFIED runtime (`Orchestrator`), not the
minimal S2 `AgentRuntime`. Before this change the whole M5 architecture -
voice normalisation, memory, skills, provider registry, observability - was
unreachable from Android: the app talked to the older, smaller loop. Both
runtimes share the same security core (`execution.VerifiedExecutor`), so the
gate, approval ledger, typed validator and verifier are identical either way;
what the app gains is the layers composed on top.

SESSION POLICY (slice 2, revised explicitly):
  - every `handle()` call still runs in a FRESH Orchestrator: working
    context and deferred approvals never carry over, and `confirm(token)`
    still returns EXPIRED once the invocation that minted it is gone
  - persistence is now a HOST decision: when the Kotlin side calls
    `configure_storage(memory_path, vault_path, ...)` once at startup with
    app-private files, the durable `SqliteLongTermMemory` /
    `LocalKnowledgeVault` backends are shared across invocations
  - slice 52: the same host decision now covers the slice-48/49 books.
    `configure_storage(..., shared_books_path)` (or `configure_shared_books`)
    supplies shared scoped-memory / network-ledger / shared-flow books -
    host objects, or a host-chosen SQLite snapshot restored at startup and
    re-saved after turns - so shared-project state survives fresh
    Orchestrator instances. The legacy store stays the persistence
    authority; these books sit beside it.
  - slice 53: host-invoked shared-project lifecycle functions
    (`start_shared_project`, `check_shared_project`,
    `approve_shared_project`, `create_shared_space`,
    `grant_shared_project`, `sync_shared_project`,
    `revoke_shared_project`, `shared_project_status`) operate on
    those installed books. They are never reached from transcript
    text: `handle()` stays check-only for shared-project routes and
    invents no peer or project.
  - slice 55: host-invoked single-grant revoke (`revoke_shared_grant`)
    revokes exactly one ledger grant by id over those same books.
    Only the grant's own grantor may revoke it (the ledger decides),
    unknown/foreign/blank ids fail closed, and the flow-level
    `revoke_shared_project` is unchanged.
  - slice 56: host-invoked owner-forget (`forget_shared_project_entry`)
    forgets ONE peer-written PROJECT sync entry of a flow over
    those same books. Only the configured owner may use it, the
    entry must be that flow's registered peer sync entry, and
    owner/personal/shared/temporary or other-project entries are
    untouched. Grants and flow state are unchanged.
  - slice 58: host-invoked pairing/transport functions
    (`create_pairing_invite`, `accept_pairing_invite`,
    `confirm_pairing`, `export_shared_envelope`,
    `import_shared_envelope`) hand signed envelopes to the host for
    manual QR/file/copy handoff over the installed books plus an
    optional host-supplied pairing book. The envelope text is the
    one payload a pairing reply carries; every other field stays
    content-free, the frozen three-key wire dict is unchanged, and
    nothing here is reachable from transcript/handle() text. With
    no pairing book installed they fail closed (`no_pairing_book`).
  - slice 60: host-invoked peer-forget symmetry
    (`forget_and_export_shared_entry`) - as the configured owner
    the device forgets ONE registered PROJECT sync entry locally
    and returns the signed `forget` envelope for the peer in the
    same call (author case or flow-owner case), over the slice-58
    manual handoff. Same gates, no new channel, no network,
    never from transcript text.
  - with no `configure_storage` call the bridge behaves exactly as before:
    RAM-only memory, nothing written to disk. It never enables disk
    writes on its own, and invents no persistence path.

SECURITY INVARIANT (unchanged): the model only proposes. Kotlin supplies a
transcript and a `locked` flag and nothing else - no tool name, no arguments,
no permission decision. Every enforcement decision is made in Python, outside
the model.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path as _Path
from typing import Any

from .knowledge_vault import LocalKnowledgeVault
from .memory import ScopedMemoryStore, SqliteLongTermMemory
from .network import NetworkPermissionLedger
from .network_flow import FlowState, SharedProjectFlow
from .orchestrator import Orchestrator, Turn
from .permission_gateway import PermissionGateway
from .pairing import PairingBook
from .peer_e2e import PeerE2EBook
from .secure_input import SecureInputBox
from .secure_custody import SHIPPED_CUSTODY as _SHIPPED_CUSTODY
from .secure_custody import custody_status as _custody_status
from .secure_custody import register_host_custody_backend as _register_host_custody
from .tools import ConfinedPhotoReader, LocalNoteWriter
from .pairing_link import (
    decode_pairing_link as _decode_pairing_link,
    encode_pairing_link as _encode_pairing_link,
    link_descriptor as _link_descriptor,
    validate_pairing_link as _validate_pairing_link,
)
from .qr_e2e_link import (
    accept_invite_link as _accept_e2e_invite_link,
    invite_descriptor as _e2e_invite_descriptor,
    make_invite_link as _make_e2e_invite_link,
)
from .learning_schedule import SHIPPED_SCHEDULE as _SHIPPED_SCHEDULE
from .learning_schedule import schedule_status as _schedule_status
from .relay_transport import RelayTransport as _RelayTransport
from .relay_transport import validate_relay_config as _validate_relay_config
from .phone_invite import build_share_text as _build_invite_share_text
from .phone_invite import clean_contacts as _clean_contacts
from .phone_invite import invite_capabilities as _invite_capabilities
from .phone_invite import search_contacts as _search_contacts
from .group_projects import GroupBook as _GroupBook
from .search_web import SearchWebProvider as _SearchWebProvider
from .personal_rules import PersonalRulesStore as _PersonalRulesStore
from .hardware_bridge import HttpSsdpTransport as _HttpSsdpTransport
from .hardware_bridge import LocalHardwareBridge as _LocalHardwareBridge
from .seo_audit import SeoAuditor as _SeoAuditor
from .seo_audit import UNVERIFIABLE as _SEO_UNVERIFIABLE
from .agent_roster import AgentRosterService
from .agent_team import AgentTeamService
from .specialist_scope import SpecialistScopeRegistry
from .iteration_budget import IterationBudget
from .specialist_executor import SpecialistExecutor, default_orchestrator
from .manual_import import ManualImportService
from .daily_learning import DailyLearningService
from .security import Status
from .shadow_mode import ShadowMode
from .shared_books import SqliteSharedBookStore, make_shared_books
from .lan_pairing import LanPairingServer, lan_status as _lan_status, send_pairing_invite as _lan_send_invite, send_shared_envelope as _lan_send_envelope
from .tone import casual_line
from .fast_actions import (
    ALLOWLISTED_FAST_ACTIONS as _ALLOWLISTED_FAST_ACTIONS,
    AccessibilityLease as _AccessibilityLease,
    SimpleCommandKillSwitch as _SimpleCommandKillSwitch,
    build_action_preview as _build_action_preview,
    classify_action_risk as _classify_action_risk,
    compact_ui_tree as _compact_ui_tree,
    route_fast_action as _route_fast_action,
    verify_postcondition as _verify_postcondition,
)

# Model seam. Left as None => UnconfiguredProvider, which proposes nothing and
# makes the runtime answer "I don't have a model configured yet". Nothing here
# constructs a provider client or reads an API key.
_MODEL: Any | None = None

# The smolagents ToolCallingAgent adapter, when one has been installed. Kept
# separate from _MODEL so the two are never confused: _MODEL is the raw
# provider seam, _AGENT is the smolagents-backed wrapper around it.
_AGENT: Any | None = None

# The single live runtime for the current invocation. Cleared on every handle()
# so working state and deferred approvals never survive across invocations.
_CURRENT: Orchestrator | None = None

# Host-configured durable backends (slice 2). None until the Kotlin side
# calls configure_storage() at startup - until then memory is RAM-only
# per invocation, exactly the pre-slice-2 behaviour.
_MEMORY: Any | None = None
_VAULT: Any | None = None
_SHADOW: Any | None = None
_OWNER: str = "local"

# Slice 52: host-supplied shared books (scoped memory + network ledger +
# shared-project flow), shared by every fresh Orchestrator. None until
# the host supplies them via configure_storage/configure_shared_books -
# until then those books stay per-invocation RAM inside Orchestrator,
# exactly the slice-51 behaviour. _SHARED_BOOKS_DB is set only when the
# host chose a SQLite snapshot path; it is never invented here.
_SCOPED_MEMORY: Any | None = None
_NETWORK_LEDGER: Any | None = None
_SHARED_FLOW: Any | None = None
# Slice 58: host-supplied pairing book (signed-envelope
# identity/sequence/replay). None until supplied via
# configure_storage/configure_shared_books or restored from
# a v2 snapshot - pairing functions then fail closed.
_PAIRING_BOOK: Any | None = None
# Slice 69: host-supplied peer E2E book (X25519 identity + pinned
# peer public keys). Object-mode only: the SQLite snapshot mode
# rejects it (configure_shared_books) because this slice does not
# persist E2E pins/identity into the shared-books snapshot - a
# host supplies the book object per install and owns its private
# key custody. None keeps the shipped plaintext sync behaviour.
_PEER_E2E_BOOK: Any | None = None
# Slice 139: owner group book over the network ledger +
# pinned peers. Membership is RAM-only in this book (grants
# persist via the ledger snapshot); rebound whenever the
# ledger object changes, dropped with the shared books.
_GROUP_BOOK: Any | None = None
_GROUP_BOOK_LEDGER: Any | None = None
_GROUP_MSG_SEQ: int = 0
# Slice 62: enforced permission gateway over the same books.
# Slice 63: ALWAYS-ON - every successful configure_* installs one by
# default (supplied wins, else adopted from the host books, else a
# fresh default-deny gateway over the candidate ledger; a sqlite
# snapshot without a gateway section gains one on next save). The
# ONLY gateway-less state is the explicit host opt-out
# (`permission_gateway=False`), recorded in _GATEWAY_OPT_OUT and
# reported by permission_gateway_status() - never silent. The frozen
# three-key wire dict is unchanged.
_PERMISSION_GATEWAY: Any | None = None
_GATEWAY_OPT_OUT: bool = False
_SNAPSHOT_ENCRYPTED: bool = False
# Slice 63 Patch D: how the installed gateway was obtained
# ("supplied" | "adopted" | "restored" | "auto" | "auto-lazy" |
# "opt_out" | "") and its in-RAM ledger->gateway mirror table
# ((grantor, grantee, project_id, caps) -> gateway grant id).
_GATEWAY_SOURCE: str = ""
_MIRRORED_GRANTS: dict[tuple, str] = {}
_SHARED_BOOKS_DB: Any | None = None
# Slice 64: running LAN pairing server (stdlib http.server over the
# installed books), or None. Host-invoked start/stop only; the server
# handler delegates straight to accept_pairing_invite /
# import_shared_envelope so every shipped gate still runs.
_LAN_SERVER: Any | None = None
# Slice 70: bounded secure send box. One in-memory pending request,
# created only by a Python-side active step registering a one-shot
# consumer (SecureInputBox.begin); the bridge exposes status /
# submit / cancel only, never a begin surface and never a value.
# Durable secrets are refused there (no Jumi custody exists), so
# this box never stores a password and peer sync never carries
# an entered value. Resetting the session or dropping the shared
# books drops any pending request without calling its consumer,
# and a pending request expires after its TTL (slice 82).
# Slice 104: the box keeps the shipped custody registry object;
# the Android host registers its Kotlin Keystore bridge into it
# at configure time. Without a bridge the registry stays empty
# and durable secrets stay refused.
_SECURE_INPUT_BOX = SecureInputBox(custody=_SHIPPED_CUSTODY)
# Local-notes writer for the gated first file tool. Installed only by
# configure_storage when the host passes its app-private notes dir;
# None means the tool is not registered at all. Cleared with storage.
_LOCAL_NOTE_WRITER: Any = None
# Slice 105: host browser opener for the gated https link tool and the
# owner-configured opaque relay. Both stay absent (tools unregistered,
# relay refused) until the Kotlin host supplies them at configure.
_BROWSER_OPENER: Any = None
# Slice 106: confined photos reader for the gated photo metadata
# tools. Installed only by configure_storage when the host passes
# its app-private photos dir; None means no photo tool exists.
# No MediaStore/library access is requested anywhere.
_LOCAL_PHOTO_READER: Any = None
_RELAY_TRANSPORT = _RelayTransport()
# Slice 108: owner-configured web search provider. Always an object,
# configured only by a validated https template from the owner/host;
# unconfigured it registers no tool and makes no network call.
_SEARCH_PROVIDER = _SearchWebProvider()
_HUB = None
_HUB_ROOT = None
# Owner items #1/#7/#4: SEO auditor, Personal Algorithm rules store
# and the declarative plugin store path. Installed only by
# configure_storage under the same app-private root derived from
# memory_path/shared_books_path; None means those tools are not
# registered at all. Cleared with storage like every other backend.
_SEO_AUDITOR: Any = None
_PERSONAL_RULES: Any = None
_PLUGIN_STORE_PATH: Any = None
_HARDWARE_BRIDGE: Any = None
# Slice 100: pairing ids whose SAS was verified through the secure
# sheet in this session. RAM-only pairing-id metadata (never a code
# or secret); cleared with the box on reset / book drop, and not a
# gate on pairing confirmation (that choice stays with the owner).
_PAIRING_SAS_VERIFIED: set[str] = set()
# Slice 71: bounded manual Import memory. One RAM-only pending
# preview owned by ManualImportService; store/gateway/owner are read
# dynamically through getters so configure/reset/reconfigure always
# apply to the live books. Preview stores nothing; only an explicit
# owner allow-once (manual_import_approve_once) writes, into the
# chosen isolated memory category only. Never reachable from handle() text.
def _manual_import_store() -> Any:
    return _SCOPED_MEMORY


def _manual_import_gateway() -> Any:
    return _PERMISSION_GATEWAY


def _manual_import_owner() -> str:
    return _OWNER or "local"


_MANUAL_IMPORT_SERVICE = ManualImportService(
    _manual_import_store, _manual_import_gateway, _manual_import_owner
)

# Slice 79: bounded multi-agent setup over the slice-75/77 roster
# core. One live service per bridge install; gateway/owner are read
# dynamically through getters so configure/reset/reconfigure always
# apply to the live books. Persistence rides the host snapshot's
# optional agent_roster section (shared_books.py); this service
# still writes no disk/network.
#
# Slice 94 (owner decision: "Explicit wiring Slice 94 banao"): the
# host EXPLICITLY supplies the specialist executor here. The roster
# constructor default stays executor=None = nothing runs (no
# auto-wire inversion); executor_wired is true only because this
# host wiring is real, for the allowlisted gated tasks in
# specialist_executor (voice/memory/chat text tools over
# Orchestrator.execute_verified). File roles reach the confined
# note tools and photo find-photo reaches the confined metadata
# tools (Slice 106); describe-photo/search-web remain unavailable
# per task, and with no installed books the executor
# honestly returns unavailable - never a RAM-default Orchestrator.
def _roster_gateway() -> Any:
    return _PERMISSION_GATEWAY


def _roster_owner() -> str:
    return _OWNER or "local"


def _roster_orchestrator() -> Orchestrator | None:
    """Fresh gated Orchestrator for one specialist execution.

    Books-installed guard mirrors _shared_lifecycle_orchestrator:
    absent books -> None fail-closed, never a RAM default.
    """
    if (
        _SCOPED_MEMORY is None
        or _NETWORK_LEDGER is None
        or _SHARED_FLOW is None
    ):
        return None
    _mirror_ledger_grants()
    return default_orchestrator(
        provider=_MODEL,
        memory=_MEMORY,
        vault=_VAULT,
        shadow=_shared_shadow(),
        owner=_OWNER,
        scoped_memory=_SCOPED_MEMORY,
        network_ledger=_NETWORK_LEDGER,
        shared_project_flow=_SHARED_FLOW,
        pairing_book=_PAIRING_BOOK,
        peer_e2e_book=_PEER_E2E_BOOK,
        permission_gateway=(False if _GATEWAY_OPT_OUT else _PERMISSION_GATEWAY),
        local_note_writer=_LOCAL_NOTE_WRITER,
        browser_opener=_BROWSER_OPENER,
    local_photo_reader=_LOCAL_PHOTO_READER,
        search_provider=_SEARCH_PROVIDER,
        seo_auditor=_SEO_AUDITOR,
        personal_rule_store=_PERSONAL_RULES,
        hardware_bridge=_HARDWARE_BRIDGE,
        plugin_store_path=_PLUGIN_STORE_PATH,
    )


# Slice 99: explicit per-process bound on specialist executions in
# this install (adapted Hermes IterationBudget, MIT). Exhaustion
# refuses further specialist executions until the owner resets via
# agent_roster_reset_iteration_budget or the app restarts. The
# roster constructor default stays None; only this host wiring
# supplies a budget (explicit-wiring rule, Slice 94).
_ROSTER_ITERATION_BUDGET_MAX = 64


# Slice 110: one module-level least-privilege scope book, shared by
# every roster instance this bridge builds. Without it the roster's
# scope check is skipped ("no opinion") and a specialist could reach
# anything the gateway allowed. The registry is rebuilt together with
# the roster on _drop_shared_books()/reset(), so a dropped session
# never leaves a stale grant behind.
_SCOPE_REGISTRY: SpecialistScopeRegistry = SpecialistScopeRegistry()


def _new_roster_service() -> AgentRosterService:
    return AgentRosterService(
        gateway_getter=_roster_gateway,
        owner_getter=_roster_owner,
        executor=SpecialistExecutor(orchestrator_getter=_roster_orchestrator),
        scope_registry=_SCOPE_REGISTRY,
        iteration_budget=IterationBudget(_ROSTER_ITERATION_BUDGET_MAX),
    )


_AGENT_ROSTER: AgentRosterService = _new_roster_service()

# Slice 122: explicit multi-agent team wiring. The team is built
# lazily, bound to the LIVE roster (which carries the real
# SpecialistExecutor and the shared scope registry), and dropped
# whenever the roster is rebuilt in _drop_shared_books(). No team
# exists until a host-invoked team function is called, and no task
# runs except through the roster's one permission gate.
_AGENT_TEAM: Any = None


def _agent_team() -> AgentTeamService:
    global _AGENT_TEAM
    if _AGENT_TEAM is None:
        # Recovery: sequential-first. The live roster allows one
        # in-flight specialist by default, so a team limit of 2 only
        # made the second dispatch fail with concurrency_limit
        # instead of waiting FIFO. One at a time matches the gate,
        # the phone-fit design and the sequential-specialist order.
        _AGENT_TEAM = AgentTeamService(_AGENT_ROSTER, max_concurrent=1)
    return _AGENT_TEAM

# Slice 81: phone/chat wiring for the slice-74 session-time
# learning core. One live service per bridge install; store,
# gateway and owner are read dynamically through getters so
# configure/reset/reconfigure always apply to the live books.
# Trigger stays session_time only (no WorkManager/AlarmManager,
# no background/daily claim). handle() retains ONE verified
# record per succeeded/partial turn in RAM; previewing it stores
# nothing, and only an explicit owner tap in the details panel
# (daily_learning_confirm / daily_learning_consolidate_last)
# reaches the service execute path, which still gateway-checks
# every write. Project/Shared destinations stay host-validated
# in the service; since Slice 88 the shipped Kotlin learning
# panel offers all four destinations with per-destination
# typed params (Personal sends none of them).
def _learning_store() -> Any:
    return _SCOPED_MEMORY


def _learning_gateway() -> Any:
    return _PERMISSION_GATEWAY


def _learning_owner() -> str:
    return _OWNER or "local"


def _new_daily_learning_service() -> DailyLearningService:
    return DailyLearningService(
        _learning_store, _learning_gateway, _learning_owner
    )


_DAILY_LEARNING: DailyLearningService = _new_daily_learning_service()
_LEARNING_LAST_RECORDS: list[dict[str, Any]] = []


def _record_completed_turn_for_learning(command: Any, spoken: Any) -> None:
    """Retain one verified task_outcome record for a succeeded turn.

    RAM only, capped at the last 20 turns. The record is never
    stored: it becomes learnable only after the owner previews it
    in the details panel and taps Allow once / Allow this session.
    """
    task = " ".join(str(command or "").split())[:180]
    if not task:
        return
    activity_id = "chat-" + hashlib.sha256(
        (task + "\x00" + str(spoken or "")).encode("utf-8")
    ).hexdigest()[:24]
    _LEARNING_LAST_RECORDS.append({
        "activity_id": activity_id,
        "kind": "task_outcome",
        "text": "Completed task: " + task,
        "verified": True,
    })
    if len(_LEARNING_LAST_RECORDS) > 20:
        del _LEARNING_LAST_RECORDS[: len(_LEARNING_LAST_RECORDS) - 20]

# The last Turn, kept for observability and tests. Deliberately NOT part of the
# wire dict: Kotlin's contract is three keys, and widening it would be a
# transport change. This is read-only introspection for the Python side.
_LAST: Turn | None = None


def set_model(model: Any) -> None:
    """Install the model implementation. Called once at startup, or never.

    The object only has to satisfy `propose(prompt, tools) -> Proposal`, which
    is the same contract `providers.CallableProvider` adapts a plain function
    to. A local Jumi-1 model, a hosted provider, or a test double all fit.
    """
    global _MODEL
    _MODEL = model


#: Alias. The unified runtime calls this a provider; the S2 seam called it a
#: model. Both names are accepted so neither caller has to care.
set_provider = set_model


def set_agent(llm: Any) -> bool:
    """Wrap a raw LLM in a smolagents ToolCallingAgent and install it.

    This is the seam that makes the smolagents adapter reachable. Before it,
    `smolagents_model.py` existed but nothing imported it, so the
    ToolCallingAgent was never constructed on any path.

    Returns False (and installs nothing) when smolagents is not importable in
    this interpreter - which is the honest answer on a build without it, and
    the reason the caller must not assume the agent is live.

    HARD RULE: ToolCallingAgent only. `SmolagentsModel` never constructs a
    CodeAgent, and this function cannot change that.
    """
    global _AGENT, _MODEL
    from .smolagents_model import SmolagentsModel, available, is_llm

    if not available():
        return False
    # Slice 110: reject anything that cannot actually drive a
    # ToolCallingAgent. Without this check a non-LLM object was
    # accepted and a failed install silently replaced an explicitly
    # set model with a broken adapter.
    if not is_llm(llm):
        return False
    try:
        agent = SmolagentsModel(llm)
    except Exception:  # noqa: BLE001 - a bad llm must not break startup
        return False
    _AGENT = agent
    _MODEL = agent
    return True


def agent_kind() -> str:
    """'smolagents' when a ToolCallingAgent is installed, else 'none'."""
    return "smolagents" if _AGENT is not None else "none"


def get_model() -> Any | None:
    return _MODEL


def _drop_shared_books() -> None:
    """Drop shared-book globals and close the snapshot store, if any."""
    global _SCOPED_MEMORY, _NETWORK_LEDGER, _SHARED_FLOW, _SHARED_BOOKS_DB
    global _PAIRING_BOOK, _PERMISSION_GATEWAY, _GATEWAY_OPT_OUT
    global _PEER_E2E_BOOK
    global _GROUP_BOOK, _GROUP_BOOK_LEDGER
    global _SNAPSHOT_ENCRYPTED, _GATEWAY_SOURCE
    global _AGENT_ROSTER, _DAILY_LEARNING, _SCOPE_REGISTRY, _AGENT_TEAM
    _MIRRORED_GRANTS.clear()
    _MANUAL_IMPORT_SERVICE.reset()
    # Slice 82: a pending secure request belongs to the books/session
    # being dropped; its consumer closure must never survive them.
    _SECURE_INPUT_BOX.reset()
    _PAIRING_SAS_VERIFIED.clear()
    _SCOPE_REGISTRY = SpecialistScopeRegistry()
    _AGENT_ROSTER = _new_roster_service()
    _AGENT_TEAM = None
    _DAILY_LEARNING = _new_daily_learning_service()
    _LEARNING_LAST_RECORDS.clear()
    db = _SHARED_BOOKS_DB
    _SCOPED_MEMORY = None
    _NETWORK_LEDGER = None
    _SHARED_FLOW = None
    _PAIRING_BOOK = None
    _PEER_E2E_BOOK = None
    _GROUP_BOOK = None
    _GROUP_BOOK_LEDGER = None
    _PERMISSION_GATEWAY = None
    _GATEWAY_OPT_OUT = False
    _SNAPSHOT_ENCRYPTED = False
    _GATEWAY_SOURCE = ""
    _SHARED_BOOKS_DB = None
    if db is not None:
        try:
            db.close()
        except Exception:  # noqa: BLE001
            pass


def persist_shared_books() -> bool:
    """Flush the shared books to the host-chosen SQLite snapshot, if any.

    Returns False when the host supplied no snapshot path (plain shared
    objects or RAM defaults have nothing to flush to) or the flush
    failed. Called best-effort after turns and on close; a host may
    also call it explicitly after driving the books itself.
    """
    if _SHARED_BOOKS_DB is None:
        return False
    if _SCOPED_MEMORY is None or _NETWORK_LEDGER is None or _SHARED_FLOW is None:
        return False
    try:
        return bool(
            _SHARED_BOOKS_DB.save(
                _SCOPED_MEMORY, _NETWORK_LEDGER, _SHARED_FLOW, _PAIRING_BOOK,
                permission_gateway=_PERMISSION_GATEWAY,
                agent_roster=_AGENT_ROSTER,
                peer_e2e_book=_PEER_E2E_BOOK,
            )
        )
    except Exception:  # noqa: BLE001 - persistence fault never fails a turn
        return False


def _aes_gcm_available() -> bool:
    """Slice 64: True only when AESGCM genuinely imports here.

    On the shipped APK the Chaquopy cryptography 42.0.8 wheel (slice 64)
    makes this True; on a host where the wheel is missing/broken (or a
    16KB-page device refuses the wheel's .so) it stays False and
    configure_storage degrades to the honest plain snapshot instead of
    failing storage closed. Direct configure_shared_books callers with
    an explicit key keep the slice-63 fail-closed behaviour.
    """
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _load_or_create_key_file(path: str) -> bytes:
    """Host-held snapshot key: app-private key file, created 0600.

    Accepts a raw 32-byte file, base64 text of 32 bytes, or 64 hex
    chars. A missing file is created with 32 random bytes (base64
    text, mode 0600). Anything else raises ValueError - the caller
    installs nothing. The key never enters chat, the repo, the
    audit log or error text.
    """
    try:
        with open(path, "rb") as handle:
            raw = handle.read().strip()
    except FileNotFoundError:
        key = os.urandom(32)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, base64.b64encode(key) + b"\n")
        finally:
            os.close(fd)
        return key
    if len(raw) == 32:
        return raw
    try:
        decoded = base64.b64decode(raw, validate=True)
    except Exception:  # noqa: BLE001 - try hex next, else fail closed
        decoded = b""
    if len(decoded) == 32:
        return decoded
    try:
        decoded = bytes.fromhex(raw.decode("ascii"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError("bad_encryption_key_file") from exc
    if len(decoded) != 32:
        raise ValueError("bad_encryption_key_file")
    return decoded


def _load_or_create_encryption_key(path: str) -> bytes:
    # Slice 83: shared with the peer-E2E identity key file below;
    # the slice-63 snapshot key keeps its original name/semantics.
    return _load_or_create_key_file(path)


def configure_shared_books(
    scoped_memory: Any = None,
    network_ledger: Any = None,
    shared_project_flow: Any = None,
    pairing_book: Any = None,
    *,
    sqlite_path: Any = None,
    clock: Any = None,
    permission_gateway: Any = None,
    encryption_key: Any = None,
    peer_e2e_book: Any = None,
    peer_e2e_private_key_bytes: Any = None,
    snapshot_bridge: Any = None,
) -> bool:
    """Install shared slice-48/49 books for every future invocation.

    Two host shapes, never both at once:

      * objects: pass the host's own `ScopedMemoryStore` /
        `NetworkPermissionLedger` / `SharedProjectFlow`. Missing pieces
        are built fresh and wrapped correctly; a supplied flow must
        wrap the supplied ledger/store (its own books are adopted when
        only the flow is given). A mismatch installs nothing.
      * `sqlite_path`: a host-chosen file. The stored snapshot is
        restored if present, else fresh books are created and saved.
        A corrupt snapshot installs nothing.

    Atomic: on any failure the previously installed books stay as they
    were and False is returned. On success the previous snapshot store
    (if) is flushed best-effort, then replaced. With no host supply at
    all this returns False and the bridge stays per-invocation RAM.
    """
    global _SCOPED_MEMORY, _NETWORK_LEDGER, _SHARED_FLOW, _SHARED_BOOKS_DB
    global _PAIRING_BOOK, _PERMISSION_GATEWAY, _GATEWAY_OPT_OUT
    global _PEER_E2E_BOOK
    global _SNAPSHOT_ENCRYPTED, _GATEWAY_SOURCE
    global _AGENT_ROSTER
    db: Any = None
    candidate_opt_out = permission_gateway is False
    candidate_source = "opt_out" if candidate_opt_out else "auto"
    try:
        if sqlite_path is not None:
            if (
                scoped_memory is not None
                or network_ledger is not None
                or shared_project_flow is not None
                or pairing_book is not None
                or peer_e2e_book is not None
                or (permission_gateway is not None and not candidate_opt_out)
            ):
                # Slice 69/83: a live E2E book OBJECT is still refused
                # in SQLite mode (its identity is RAM-only state);
                # durable mode instead takes host-held private BYTES
                # (peer_e2e_private_key_bytes) and restores the public
                # pins from the snapshot, so the identity the host
                # asked for is never silently dropped.
                return False
            if peer_e2e_private_key_bytes is not None and (
                not isinstance(peer_e2e_private_key_bytes, (bytes, bytearray))
                or len(peer_e2e_private_key_bytes) != 32
            ):
                return False
            db = SqliteSharedBookStore(
                str(sqlite_path), clock=clock, encryption_key=encryption_key,
                snapshot_bridge=snapshot_bridge,
            )
            loader = getattr(db, "load_with_peer_pins", None)
            if not callable(loader):
                loader = getattr(db, "load_with_roster", None)
            if not callable(loader):
                loader = getattr(db, "load_with_gateway", None)
            if callable(loader):
                loaded = loader()
            else:
                pairing_loader = getattr(db, "load_with_pairing", None)
                loaded = pairing_loader() if callable(pairing_loader) else db.load()
            candidate_peer_e2e = None
            candidate_roster_state = None
            candidate_peer_pins = None
            if loaded is None:
                candidate = make_shared_books(clock=clock)
                candidate_pairing = PairingBook(clock=clock)
                candidate_gateway = (
                    None if candidate_opt_out else PermissionGateway(
                        owner_id=_OWNER, ledger=candidate[1], clock=clock
                    )
                )
                candidate_roster_state = _new_roster_service().export_state()
                db.save(
                    candidate[0], candidate[1], candidate[2], candidate_pairing,
                    permission_gateway=candidate_gateway,
                    agent_roster=_new_roster_service(),
                )
            elif len(loaded) == 7:
                candidate = loaded[:3]
                candidate_pairing = loaded[3]
                candidate_gateway = loaded[4]
                candidate_roster_state = loaded[5]
                candidate_peer_pins = loaded[6]
                candidate_source = "restored"
            elif len(loaded) == 6:
                candidate = loaded[:3]
                candidate_pairing = loaded[3]
                candidate_gateway = loaded[4]
                candidate_roster_state = loaded[5]
                candidate_source = "restored"
            elif len(loaded) == 5:
                candidate = loaded[:3]
                candidate_pairing = loaded[3]
                candidate_gateway = loaded[4]
                candidate_source = "restored"
            elif len(loaded) == 4:
                candidate = loaded[:3]
                candidate_pairing = loaded[3]
                candidate_gateway = None
            else:
                candidate = loaded
                candidate_pairing = PairingBook(clock=clock)
                candidate_gateway = None
            # Slice 83: durable-mode E2E identity from host-held bytes.
            # The book is built over the restored/fresh ledger, then
            # the snapshot public pins are restored into it. A pins
            # section bound to a different identity (or malformed -
            # already rejected at load) fails the WHOLE configure
            # closed: install nothing, keep previous books. The
            # private bytes never enter the snapshot, chat or audit.
            if candidate_peer_pins is not None and (
                peer_e2e_private_key_bytes is None
            ):
                # Slice 83: pins exist in the snapshot but no identity
                # bytes were supplied to restore them under. Installing
                # book-less books would let the next persist silently
                # DROP the pins section, so durable mode fails closed
                # instead (previous books stay untouched).
                try:
                    db.close()
                except Exception:  # noqa: BLE001
                    pass
                return False
            if peer_e2e_private_key_bytes is not None:
                candidate_peer_e2e = PeerE2EBook(
                    _OWNER,
                    private_key_bytes=bytes(peer_e2e_private_key_bytes),
                    ledger=candidate[1],
                    clock=clock,
                )
                if candidate_peer_pins is not None:
                    if not candidate_peer_e2e.restore_pins(candidate_peer_pins):
                        try:
                            db.close()
                        except Exception:  # noqa: BLE001
                            pass
                        return False
        else:
            if (
                scoped_memory is None
                and network_ledger is None
                and shared_project_flow is None
                and pairing_book is None
                and permission_gateway is None
                and peer_e2e_book is None
            ):
                return False
            if shared_project_flow is not None:
                flow_ledger = getattr(shared_project_flow, "_ledger", None)
                flow_memory = getattr(shared_project_flow, "_memory", None)
                if flow_ledger is None or flow_memory is None:
                    return False
                if network_ledger is not None and network_ledger is not flow_ledger:
                    return False
                if scoped_memory is not None and scoped_memory is not flow_memory:
                    return False
                network_ledger = flow_ledger
                scoped_memory = flow_memory
            if scoped_memory is None:
                scoped_memory = ScopedMemoryStore(clock=clock)
            if network_ledger is None:
                network_ledger = NetworkPermissionLedger(clock=clock)
            if shared_project_flow is None:
                shared_project_flow = SharedProjectFlow(
                    network_ledger, scoped_memory, clock=clock
                )
            candidate = (scoped_memory, network_ledger, shared_project_flow)
            if peer_e2e_private_key_bytes is not None:
                # Slice 83: private bytes are the durable (SQLite)
                # shape only; object mode supplies the book itself.
                # Mixing shapes installs nothing (previous books stay).
                return False
            candidate_peer_e2e = peer_e2e_book
            candidate_roster_state = None
            if candidate_peer_e2e is not None and (
                not isinstance(candidate_peer_e2e, PeerE2EBook)
                or candidate_peer_e2e.local_jumi != _OWNER
            ):
                # Slice 69: the E2E identity must be this bridge
                # owner's; a foreign shape installs nothing (the
                # previously installed books stay untouched).
                return False
            candidate_pairing = pairing_book
            candidate_gateway = permission_gateway
            if candidate_gateway is not None and not candidate_opt_out:
                candidate_source = "supplied"
            if candidate_gateway is None and not candidate_opt_out:
                # Adopt a gateway already attached to the host books so
                # snapshots keep carrying it without a second supply.
                for _book in (scoped_memory, network_ledger, shared_project_flow):
                    _candidate = getattr(_book, "permission_gateway", None)
                    if _candidate is not None:
                        candidate_gateway = _candidate
                        candidate_source = "adopted"
                        break
            if candidate_gateway is None and not candidate_opt_out:
                # Slice 63 always-on: no wire shape runs gateway-less
                # by default. Only `permission_gateway=False` opts out.
                candidate_gateway = PermissionGateway(
                    owner_id=_OWNER, ledger=network_ledger, clock=clock
                )
    except Exception:  # noqa: BLE001 - bad books must never break startup
        if db is not None:
            try:
                db.close()
            except Exception:  # noqa: BLE001
                pass
        return False
    if candidate_opt_out:
        # The False sentinel is a configure-time signal only; the
        # installed gateway is None so every surface fails closed
        # with `no_gateway` instead of leaking the sentinel.
        candidate_gateway = None
    if candidate_gateway is None and not candidate_opt_out:
        # Loaded snapshot carried no gateway section (pre-63 plain
        # snapshot): install a fresh default-deny gateway now; the
        # next save migrates the snapshot to carry it.
        candidate_gateway = PermissionGateway(
            owner_id=_OWNER, ledger=candidate[1], clock=clock
        )
        candidate_source = "auto"
    # Slice 63 Patch D: auto-created and snapshot-restored gateways
    # run in mirror mode (attach_to_books=False) - installed and
    # reported always-on, mirroring ledger project grants for the
    # permission UI, but NOT attached into the books, so legacy
    # ledger-only flows keep working. Only a host-supplied or
    # book-adopted gateway attaches (slice-62 enforcement).
    if candidate_gateway is not None and candidate_source in ("auto", "restored"):
        try:
            candidate_gateway.attach_to_books = False
        except Exception:  # noqa: BLE001 - foreign shape only
            pass
    # Slice 62: attach an enforcing gateway to the candidate books
    # (duck-typed setters) before anything is swapped in. A fault in
    # the enforcing attach installs nothing.
    if candidate_gateway is not None:
        try:
            _set_ledger = getattr(candidate_gateway, "set_ledger", None)
            if callable(_set_ledger):
                _set_ledger(candidate[1])
            if candidate_source in ("supplied", "adopted") and getattr(
                candidate_gateway, "attach_to_books", True
            ):
                for _book in (candidate[0], candidate[2]):
                    _setter = getattr(_book, "set_permission_gateway", None)
                    if callable(_setter):
                        _setter(candidate_gateway)
        except Exception:  # noqa: BLE001 - bad gateway must never break startup
            if db is not None:
                try:
                    db.close()
                except Exception:  # noqa: BLE001
                    pass
            return False
    # Success path only: flush + drop the previous snapshot store, swap in.
    persist_shared_books()
    _drop_shared_books()
    _SCOPED_MEMORY, _NETWORK_LEDGER, _SHARED_FLOW = candidate
    _PAIRING_BOOK = candidate_pairing
    _PEER_E2E_BOOK = candidate_peer_e2e
    _PERMISSION_GATEWAY = candidate_gateway
    _GATEWAY_OPT_OUT = candidate_opt_out
    _GATEWAY_SOURCE = candidate_source
    # Slice 79: install the snapshot-restored roster (validated by
    # the snapshot import) or a fresh empty one in _drop above.
    # Object-mode and pre-79 snapshots start empty; nothing is
    # invented. import_state was already validated in shared_books.
    if candidate_roster_state is not None:
        _AGENT_ROSTER.import_state(candidate_roster_state)
    _MIRRORED_GRANTS.clear()
    _is_enc = getattr(db, "is_encrypted", None) if db is not None else None
    _SNAPSHOT_ENCRYPTED = bool(callable(_is_enc) and _is_enc())
    _SHARED_BOOKS_DB = db
    return True


def configure_storage(
    memory_path: Any = None,
    vault_path: Any = None,
    owner: Any = "local",
    cap: Any = 500,
    shared_books_path: Any = None,
    shared_encryption_key_path: Any = None,
    shared_peer_e2e_key_path: Any = None,
    local_notes_dir: Any = None,
    custody_bridge: Any = None,
    browser_opener: Any = None,
    relay_endpoint: Any = "",
    local_photos_dir: Any = None,
    relay_token: Any = "",
    snapshot_bridge: Any = None,
    *,
    search_web_template: Any = "",
    shared_scoped_memory: Any = None,
    shared_network_ledger: Any = None,
    shared_project_flow: Any = None,
    shared_pairing_book: Any = None,
    shared_permission_gateway: Any = None,
    shared_peer_e2e_book: Any = None,
) -> bool:
    """Install durable backends. Called once at startup by the host.

    The Kotlin side passes app-private file paths from `Context.filesDir`
    (positional arg 5, when sent, is the slice-52 shared-books snapshot
    path beside the memory/vault files). Any failure (bad path,
    unwritable dir, corrupt shared snapshot) installs NOTHING and
    returns False: the bridge falls back to the honest RAM-only
    behaviour rather than pretending persistence is on. Re-calling
    replaces the backends and closes the previous ones.
    """
    global _MEMORY, _VAULT, _SHADOW, _OWNER, _CURRENT, _LOCAL_NOTE_WRITER
    global _BROWSER_OPENER, _RELAY_TRANSPORT, _LOCAL_PHOTO_READER
    global _SEARCH_PROVIDER, _HUB, _HUB_ROOT
    global _SEO_AUDITOR, _PERSONAL_RULES, _PLUGIN_STORE_PATH, _HARDWARE_BRIDGE
    close_storage()
    try:
        _HUB = None
        _HUB_ROOT = str(_Path(str(memory_path)).parent) if memory_path else (str(_Path(str(shared_books_path)).parent) if shared_books_path else None)
        resolved_owner = str(owner) if str(owner) else "local"
        if memory_path:
            _MEMORY = SqliteLongTermMemory(str(memory_path), cap=int(cap))
        if vault_path:
            _VAULT = LocalKnowledgeVault(str(vault_path), owner=resolved_owner)
        _OWNER = resolved_owner
        encryption_key = None
        peer_e2e_private_key_bytes = None
        if shared_peer_e2e_key_path and shared_books_path is not None:
            # Slice 83: host-held E2E identity key file (app-private,
            # 0600, created by the bridge exactly like the snapshot
            # encryption key above). The bytes are handed to
            # configure_shared_books' durable mode only; they never
            # enter the snapshot (public pins ride there instead),
            # chat, audit or error text. Requires the SQLite shared
            # books path - ignored (no file created) without it.
            # Slice 84: both Kotlin hosts now pass this path together
            # with the peer-pin panel surface, per the slice-83
            # warning. A configured book with no pinned peer fails
            # syncs closed (peer_key_missing) rather than downgrading
            # to plaintext; the panel shows pin-first status.
            peer_e2e_private_key_bytes = _load_or_create_key_file(
                str(shared_peer_e2e_key_path)
            )
        if shared_encryption_key_path and _aes_gcm_available():
            # Slice 64: probe first - if the cryptography wheel cannot
            # load on this device/build, the host snapshot bridge
            # (Kotlin AndroidKeyStore AES-GCM, snapshot_bridge below)
            # takes over the same envelope when usable; with neither,
            # degrade to plain honestly (snapshot_encrypted=False)
            # rather than failing all storage closed. With the wheel
            # present the key file is loaded/created exactly as
            # slice 63 designed and the bridge stays unused.
            encryption_key = _load_or_create_encryption_key(
                str(shared_encryption_key_path)
            )
        if local_notes_dir:
            _LOCAL_NOTE_WRITER = LocalNoteWriter(str(local_notes_dir))
        _BROWSER_OPENER = browser_opener
        if local_photos_dir:
            # Slice 106: confined photos folder (app-private,
            # separate from jumi-notes), appended after
            # relay_endpoint so every Slice 105 positional index
            # is unchanged. No picker/MediaStore access.
            _LOCAL_PHOTO_READER = ConfinedPhotoReader(str(local_photos_dir))
        try:
            _RELAY_TRANSPORT = _RelayTransport(
                str(relay_endpoint or ""), token=str(relay_token or "")
            )
        except Exception:  # noqa: BLE001 - bad relay endpoint refuses closed
            _RELAY_TRANSPORT = _RelayTransport()
        try:
            # Slice 108: keyword-only, so every Slice 105/106
            # positional index is unchanged. An invalid template
            # leaves the provider unconfigured (fail-closed).
            _SEARCH_PROVIDER = _SearchWebProvider(
                str(search_web_template or ""))
        except Exception:  # noqa: BLE001 - bad template refuses closed
            _SEARCH_PROVIDER = _SearchWebProvider()
        try:
            # Owner items #1/#7/#4: same app-private root the hub uses
            # (derived above from memory_path, else shared_books_path).
            # No new configure_storage parameters: the root already
            # exists for every configured install. Any fault here
            # degrades to "tools unregistered", never breaks storage.
            if _HUB_ROOT:
                _root = _Path(_HUB_ROOT)
                _SEO_AUDITOR = _SeoAuditor()
                _PERSONAL_RULES = _PersonalRulesStore(_root / "personal_rules.json")
                _PLUGIN_STORE_PATH = str(_root / "jumi_plugins.json")
                _HARDWARE_BRIDGE = _LocalHardwareBridge(
                    _root / "hardware_devices.json",
                    transport=_HttpSsdpTransport(),
                )
        except Exception:  # noqa: BLE001 - seo/rules/plugins stay unregistered
            _SEO_AUDITOR = None
            _PERSONAL_RULES = None
            _PLUGIN_STORE_PATH = None
            _HARDWARE_BRIDGE = None
        if custody_bridge is not None:
            # Slice 104: register the Kotlin Keystore/BiometricPrompt
            # bridge. Registration itself fails closed (cleared,
            # empty registry) for a non-Keystore-backed bridge;
            # storage above still succeeds honestly without custody.
            _register_host_custody(custody_bridge)
        _SHADOW = ShadowMode()
        _CURRENT = None
    except Exception:  # noqa: BLE001 - bad storage must never break startup
        close_storage()
        return False
    if (
        shared_books_path is not None
        or shared_scoped_memory is not None
        or shared_network_ledger is not None
        or shared_project_flow is not None
        or shared_pairing_book is not None
        or shared_permission_gateway is not None
        or shared_peer_e2e_book is not None
        or shared_encryption_key_path is not None
        or snapshot_bridge is not None
        or (shared_peer_e2e_key_path is not None and shared_books_path is not None)
    ):
        if not configure_shared_books(
            scoped_memory=shared_scoped_memory,
            network_ledger=shared_network_ledger,
            shared_project_flow=shared_project_flow,
            pairing_book=shared_pairing_book,
            sqlite_path=shared_books_path,
            permission_gateway=shared_permission_gateway,
            encryption_key=encryption_key,
            peer_e2e_book=shared_peer_e2e_book,
            peer_e2e_private_key_bytes=peer_e2e_private_key_bytes,
            snapshot_bridge=snapshot_bridge,
        ):
            close_storage()
            return False
    return True


def close_storage() -> None:
    """Close durable backends and drop them. Approvals die with them.

    Slice 52: shared books are flushed to their host SQLite snapshot
    (best-effort) before being dropped, so a clean close loses nothing
    the host chose to persist. Host-supplied book objects themselves
    are the host's - only the bridge's references are dropped.
    """
    global _MEMORY, _VAULT, _SHADOW, _CURRENT, _LOCAL_NOTE_WRITER
    global _BROWSER_OPENER, _RELAY_TRANSPORT, _LOCAL_PHOTO_READER
    global _SEARCH_PROVIDER, _SEO_AUDITOR, _PERSONAL_RULES, _PLUGIN_STORE_PATH, _HARDWARE_BRIDGE
    _stop_lan_server()
    persist_shared_books()
    for store in (_MEMORY, _VAULT):
        if store is not None:
            try:
                store.close()
            except Exception:  # noqa: BLE001
                pass
    _MEMORY = None
    _VAULT = None
    _SHADOW = None
    _CURRENT = None
    _LOCAL_NOTE_WRITER = None
    _BROWSER_OPENER = None
    _LOCAL_PHOTO_READER = None
    _RELAY_TRANSPORT = _RelayTransport()
    _SEARCH_PROVIDER = _SearchWebProvider()
    _SEO_AUDITOR = None
    _PERSONAL_RULES = None
    _PLUGIN_STORE_PATH = None
    _HARDWARE_BRIDGE = None
    try:
        globals()["_HUB"] = None
    except Exception:  # noqa: BLE001
        pass
    try:
        _SHIPPED_CUSTODY.clear()
    except Exception:  # noqa: BLE001 - close must never raise into host
        pass
    _drop_shared_books()


def storage_status() -> dict[str, Any]:
    """Diagnostics for tests/UI. Never part of the Kotlin wire dict."""
    return {
        "persistent": bool(
            _MEMORY is not None
            and hasattr(_MEMORY, "has_disk_surface")
            and _MEMORY.has_disk_surface()
        ),
        "memory": _MEMORY is not None,
        "vault": _VAULT is not None,
        "shadow": _SHADOW is not None,
        "owner": _OWNER,
        # Slice 52 diagnostics (never on the wire dict): are shared
        # books installed, and is a real host file behind them?
        "shared_books": _SCOPED_MEMORY is not None,
        "shared_persistent": bool(
            _SHARED_BOOKS_DB is not None
            and hasattr(_SHARED_BOOKS_DB, "has_disk_surface")
            and _SHARED_BOOKS_DB.has_disk_surface()
        ),
    }


def runtime_kind() -> str:
    """Which runtime the bridge is driving. Used by tests and diagnostics."""
    return "orchestrator"


def last_turn() -> Turn | None:
    """The most recent Turn, or None. Introspection only - never on the wire."""
    return _LAST


def _reply_dict(turn: Turn) -> dict[str, Any]:
    """Project a Turn onto the frozen three-key wire contract.

    `Turn.as_dict()` carries six fields (language, tool, verified as well).
    Those are useful in-process but are NOT part of the Kotlin contract, so
    they are dropped here rather than silently widening the transport.
    """
    full = turn.as_dict()
    return {
        "spoken": full["spoken"],
        "status": full["status"],
        "pending_token": full["pending_token"],
    }


def _failure() -> dict[str, Any]:
    return {
        "spoken": "Sorry, something went wrong. Nothing was changed.",
        "status": Status.FAILED.value,
        "pending_token": None,
    }


def _shared_shadow() -> ShadowMode:
    """One ShadowMode for the bridge's lifetime (slice 3).

    Every handle() still builds a FRESH Orchestrator (fresh working memory,
    fresh approvals). The shadow counters are the one deliberate exception:
    they are aggregate counts, not conversation state, so they accumulate
    across invocations instead of resetting to zero on every turn.
    """
    global _SHADOW
    if _SHADOW is None:
        _SHADOW = ShadowMode()
    return _SHADOW


def beast_status() -> dict[str, Any]:
    """Slice 3 diagnostics. Introspection only - never on the wire dict."""
    shadow = _SHADOW
    counts = shadow.counts() if shadow is not None and hasattr(shadow, "counts") else {}
    model_status: dict[str, Any] = {}
    if _MODEL is not None and hasattr(_MODEL, "status"):
        try:
            model_status = dict(_MODEL.status())
        except Exception:  # noqa: BLE001 - diagnostics must never break startup
            model_status = {}
    return {
        "agent_kind": agent_kind(),
        "model_configured": _MODEL is not None,
        "model_status": model_status,
        "storage": storage_status(),
        "last_emotion": getattr(_CURRENT, "last_emotion", "neutral") if _CURRENT else "neutral",
        "last_agent": getattr(_CURRENT, "last_agent", "chat") if _CURRENT else "chat",
        # Slice 51 diagnostics (introspection only - the frozen three-key
        # wire dict in _reply_dict is unchanged): the router label and
        # the worst skill-manifest decision of the current/last turn.
        "last_route": (
            _CURRENT.last_route.as_dict()
            if _CURRENT is not None and getattr(_CURRENT, "last_route", None) is not None
            else {}
        ),
        "last_skill_decision": (
            _CURRENT.last_skill_decision.as_dict()
            if _CURRENT is not None
            and getattr(_CURRENT, "last_skill_decision", None) is not None
            else {}
        ),
        "last_shared_check": (
            dict(getattr(_CURRENT, "last_shared_check", {}) or {})
            if _CURRENT is not None
            else {}
        ),
        # Slice 52 diagnostics: shared-book presence + content-free
        # counts only (no entry text, no grant payloads on this surface).
        "shared_books": {
            "shared": _SCOPED_MEMORY is not None,
            "persistent": bool(
                _SHARED_BOOKS_DB is not None
                and hasattr(_SHARED_BOOKS_DB, "has_disk_surface")
                and _SHARED_BOOKS_DB.has_disk_surface()
            ),
            "scoped_entries": (
                int(_SCOPED_MEMORY.count())
                if _SCOPED_MEMORY is not None
                and hasattr(_SCOPED_MEMORY, "count")
                else 0
            ),
            "grants": (
                len(_NETWORK_LEDGER.grants_for(active_only=False))
                if _NETWORK_LEDGER is not None
                and hasattr(_NETWORK_LEDGER, "grants_for")
                else 0
            ),
            "flow_runs": (
                len(getattr(_SHARED_FLOW, "_runs", {}) or {})
                if _SHARED_FLOW is not None
                else 0
            ),
            "latest_active_flow": (
                _SHARED_FLOW.latest_active_flow_id()
                if _SHARED_FLOW is not None
                and hasattr(_SHARED_FLOW, "latest_active_flow_id")
                else ""
            ),
        },
        "shadow": counts,
    }


def ui_home_status() -> dict[str, Any]:
    """Slice 61 home diagnostics. Host-only - never on the wire dict.

    One flat scalar dict (both Kotlin hosts parse it without nested
    maps) built ONLY from live bridge state: the slice-3/51/52
    `beast_status()` counts, the owner-scoped personal memory recall,
    the declared skill permissions, and the shipped tool policy
    table. Nothing is invented: with no turn yet the Today text is
    empty (the UI shows its honest empty state), memory lines list
    only the configured owner's own entries, and the cloud line
    states its basis - this build's manifest carries no INTERNET
    permission, so data cannot leave over a network from here.
    Transcript text never reaches this function.
    """
    status = beast_status()
    shared = status.get("shared_books", {})
    storage = status.get("storage", {})
    model_status = status.get("model_status", {}) or {}
    owner = _OWNER
    memory_entries = 0
    memory_lines: list[str] = []
    if _MEMORY is not None and hasattr(_MEMORY, "count"):
        try:
            memory_entries = int(_MEMORY.count(owner))
        except Exception:  # noqa: BLE001 - diagnostics must never break the UI
            memory_entries = 0
        if hasattr(_MEMORY, "recall"):
            try:
                for entry in _MEMORY.recall(owner, "", 5):
                    memory_lines.append(f"- {entry.text}")
            except Exception:  # noqa: BLE001
                memory_lines = []
    from .policy import CONFIRM as _CONFIRM, ToolPolicyTable
    from .skills import KNOWN_PERMISSIONS, SENSITIVE_PERMISSIONS

    perm_lines: list[str] = []
    for perm in sorted(KNOWN_PERMISSIONS):
        label = "Read Only" if perm.endswith(".read") else "Read & Write"
        perm_lines.append(f"{perm} - {label} - per-call gate, no stored expiry")
    for perm in sorted(SENSITIVE_PERMISSIONS):
        perm_lines.append(f"{perm} - Denied - denied by default, no expiry")
    table = ToolPolicyTable.builtin()
    for tool in ("reminder_create", "send_note"):
        if table.get(tool).decision == _CONFIRM:
            perm_lines.append(f"{tool} - Confirm required - asks before acting")
    last = _LAST
    today_text = ""
    if last is not None:
        tool_name = getattr(last, "tool", "") or ""
        turn_status = getattr(last, "status", "") or ""
        today_text = f"{tool_name}: {turn_status}".strip(": ")
    persistent = bool(storage.get("persistent"))
    your_data_lines = [
        "Stored on device: " + ("yes" if persistent else "this session only"),
        f"Personal memory entries: {memory_entries}",
        f"Shared project entries: {shared.get('scoped_entries', 0)}",
        f"Network grants: {shared.get('grants', 0)}",
        f"Shared projects: {shared.get('flow_runs', 0)}",
        "Cloud Usage: 0% (no INTERNET permission in this build)",
    ]
    return {
        "ok": True,
        "reason": "ok",
        "memory_entries": memory_entries,
        "memory_persistent": persistent,
        "shared_entries": int(shared.get("scoped_entries", 0) or 0),
        "grants": int(shared.get("grants", 0) or 0),
        "flow_runs": int(shared.get("flow_runs", 0) or 0),
        "shared_installed": bool(shared.get("shared")),
        "shared_persistent": bool(shared.get("persistent")),
        "model_configured": bool(status.get("model_configured")),
        "model_loaded": bool(model_status.get("loaded", False)),
        "has_last_turn": last is not None,
        "last_tool": getattr(last, "tool", "") if last is not None else "",
        "last_status": getattr(last, "status", "") if last is not None else "",
        "last_verified": bool(getattr(last, "verified", False)) if last is not None else False,
        "today_text": today_text,
        "permissions_text": "\n".join(perm_lines),
        "memory_text": "\n".join(
            [f"Personal memory entries: {memory_entries}"] + memory_lines
        ),
        "your_data_text": "\n".join(your_data_lines),
    }


def make_native_runner(native: Any) -> Any:
    """Wrap the Kotlin JumiLlamaNative bridge as a `prompt -> str` runner.

    Beast slice 44 (Route A wiring): Kotlin owns the vendored llama.cpp
    JNI bridge; this wrapper is the only Python-side shape it takes. The
    runner can only ever produce answer text - never a tool call - and any
    bridge failure degrades to "" (an honest empty answer), never an
    exception into the runtime.
    """
    def _generate(prompt: Any) -> str:
        try:
            return str(native.generate(str(prompt)) or "")
        except Exception:  # noqa: BLE001 - bridge failure stays an empty answer
            return ""

    return _generate


def install_on_device_slot(
    model_id: Any = "jumi-1", path: Any = "", runner: Any = None,
    platform: Any = "android",
) -> dict[str, Any]:
    """Install the honest on-device LLM slot as the bridge model (slice 3).

    With no runner (the shipped phone state: no weights yet) the slot
    proposes nothing and the runtime answers "no model configured" -
    exactly the Unconfigured behaviour, but now through the beast slot that
    a real Jumi-1 runner later plugs into. A runner is a plain
    `prompt -> str` callable; it can only ever produce an answer proposal,
    never a tool call, so the gate story is unchanged.
    """
    from .on_device_llm import OnDeviceLLM, manifest_from_file

    # Backend mapping (slice 44, recorded): the shipped runner is a CPU
    # ggml backend, so the native path passes platform="android-cpu",
    # which BACKENDS.get() resolves to "CPU" (a valid manifest backend).
    # BACKENDS itself is unchanged - "android" still labels "NNAPI" for
    # the generic manifest defaults other callers/tests rely on.
    plat = str(platform or "android")
    slot = OnDeviceLLM(
        manifest_from_file(str(model_id or "jumi-1"), str(path or ""), platform=plat),
        runner=runner,
        platform=plat,
    )
    set_model(slot)
    return slot.status()



# -- slice 53: host-invoked shared-project lifecycle -----------------------
# Host-only surface, callable from Kotlin by name via callAttr exactly
# like handle()/confirm() - but NEVER reached from transcript text.
# handle() stays check-only for shared-project routes and invents no
# peer/project from user speech; these functions take explicit,
# host-supplied ids/actors and operate on the INSTALLED durable
# shared books (slice 52). With no books installed every call fails
# closed (`no_shared_books`) instead of inventing per-call RAM books
# the host could never find again. Every return is content-free
# (ids, flow state and booleans only - never synced entry text or
# other private data), and every mutation is flushed through
# `persist_shared_books()` so a host-chosen snapshot carries it
# across bridge invocations. The frozen three-key wire dict for
# handle()/confirm()/decline() is unchanged; these dicts are a
# separate host surface and never ride on it.

def _bind_gateway_owner() -> None:
    """Slice 63 Patch D owner bind (lazy ensure).

    The bridge gateway is created with the then-configured `_OWNER`;
    hosts may configure the owner afterwards via direct assignment
    (the shipped Kotlin host reconfigures storage, but the bridge
    must not depend on call order). Rebind only an EMPTY gateway -
    a gateway already carrying grants/restored state keeps its
    recorded owner, so snapshot integrity is never rewritten.
    """
    gateway = _PERMISSION_GATEWAY
    if gateway is None or _GATEWAY_OPT_OUT:
        return
    try:
        if getattr(gateway, "owner_id", "") != _OWNER and not gateway.counts().get("grants", 0):
            gateway.owner_id = _OWNER
    except Exception:  # noqa: BLE001 - bind is best-effort, checks stay fail-closed
        pass


def _ensure_bridge_gateway() -> Any | None:
    """Slice 63 Patch D lazy ensure: one always-on gateway per books install.

    No-op when a gateway is installed or the host opted out. Creates
    a mirror-mode gateway (attach_to_books=False) over the installed
    ledger only when books are present, so gateway-less configurations
    installed by direct global assignment still gain one - while a
    bare bridge with no books keeps reporting installed=False.
    """
    global _PERMISSION_GATEWAY, _GATEWAY_SOURCE
    if _GATEWAY_OPT_OUT:
        return None
    if _PERMISSION_GATEWAY is not None:
        _bind_gateway_owner()
        return _PERMISSION_GATEWAY
    if _NETWORK_LEDGER is None:
        return None
    gateway = PermissionGateway(owner_id=_OWNER, ledger=_NETWORK_LEDGER)
    try:
        gateway.attach_to_books = False
    except Exception:  # noqa: BLE001 - foreign shape only
        pass
    _PERMISSION_GATEWAY = gateway
    _GATEWAY_SOURCE = "auto-lazy"
    return gateway


def _mirror_ledger_grants() -> None:
    """Slice 63 Patch D grant mirror: ledger project grants -> gateway rows.

    For every active ledger PROJECT grant whose grantor is the
    gateway owner, ensure a matching memory/project gateway grant
    (subject = grantee; capabilities = ledger actions, with read
    added alongside write - project sync visibility in the shipped
    books is participant-based, and a write collaborator must be
    able to read the entries it syncs). Tracked mirrors whose ledger
    grant has gone inactive are revoked here (prune). Grants made by
    the peer to the owner need no mirror: the owner is the gateway
    principal (owner_local). Mirror mode never attaches the gateway
    to the books; the ledger remains the sync/recall authority and
    the gateway rows drive the permission UI + revoke cascade.
    Content-free: ids/enums only, faults degrade to no mirror.
    """
    gateway = _ensure_bridge_gateway()
    if gateway is None or _NETWORK_LEDGER is None:
        return
    _bind_gateway_owner()
    owner = getattr(gateway, "owner_id", "")
    try:
        rows = _NETWORK_LEDGER.grants_for(kind="project", active_only=True)
    except Exception:  # noqa: BLE001
        return
    active_keys: set[tuple] = set()
    for row in rows or []:
        grantor = getattr(row, "grantor", "")
        grantee = getattr(row, "grantee", "")
        project_id = getattr(row, "resource_id", "")
        if grantor != owner or not grantee or grantee == grantor or not project_id:
            continue
        caps: list[str] = []
        for action in getattr(row, "actions", ()) or ():
            text = action.strip().lower() if isinstance(action, str) else ""
            if text in ("read", "write", "execute", "share", "delete") and text not in caps:
                caps.append(text)
        if "write" in caps and "read" not in caps:
            caps.insert(0, "read")
        if not caps:
            continue
        key = (grantor, grantee, project_id, tuple(caps))
        active_keys.add(key)
        existing_id = _MIRRORED_GRANTS.get(key, "")
        try:
            existing = gateway.get_grant(existing_id) if existing_id else None
        except Exception:  # noqa: BLE001
            existing = None
        if existing is not None and not getattr(existing, "revoked", False):
            continue
        try:
            gid = gateway.grant(
                owner, grantee, "peer", "memory", "",
                capabilities=tuple(caps), duration="persistent",
                memory_scope="project", project_id=project_id,
            )
        except Exception:  # noqa: BLE001
            gid = ""
        if gid:
            _MIRRORED_GRANTS[key] = gid
    for key, gid in list(_MIRRORED_GRANTS.items()):
        if key in active_keys:
            continue
        try:
            gateway.revoke(gid, owner)
        except Exception:  # noqa: BLE001
            pass
        del _MIRRORED_GRANTS[key]


def _shared_lifecycle_orchestrator() -> Orchestrator | None:
    """Fresh Orchestrator over the installed books, or None fail-closed.

    A fresh instance per call mirrors handle(): working state and
    approvals never carry over, while the shared books themselves
    (and the flow's latest-active resolution) do.
    """
    if (
        _SCOPED_MEMORY is None
        or _NETWORK_LEDGER is None
        or _SHARED_FLOW is None
    ):
        return None
    # Slice 63 Patch D: lazy-ensure + mirror ledger grants into the
    # gateway before the lifecycle verb runs (never attaches it).
    _mirror_ledger_grants()
    return Orchestrator(
        provider=_MODEL,
        memory=_MEMORY,
        vault=_VAULT,
        shadow=_shared_shadow(),
        owner=_OWNER,
        scoped_memory=_SCOPED_MEMORY,
        network_ledger=_NETWORK_LEDGER,
        shared_project_flow=_SHARED_FLOW,
        pairing_book=_PAIRING_BOOK,
        peer_e2e_book=_PEER_E2E_BOOK,
        permission_gateway=(False if _GATEWAY_OPT_OUT else _PERMISSION_GATEWAY),
        local_note_writer=_LOCAL_NOTE_WRITER,
        browser_opener=_BROWSER_OPENER,
    local_photo_reader=_LOCAL_PHOTO_READER,
        search_provider=_SEARCH_PROVIDER,
        seo_auditor=_SEO_AUDITOR,
        personal_rule_store=_PERSONAL_RULES,
        hardware_bridge=_HARDWARE_BRIDGE,
        plugin_store_path=_PLUGIN_STORE_PATH,
    )


def _live_grant_present(orch: Orchestrator, run: Any) -> bool:
    """Live content-free grant presence for a flow's project.

    Computed from the ledger (not the run's check-time snapshot), so
    a grant made after the permission check shows up here - while a
    revoked grant does not.
    """
    if run.state in (
        FlowState.REVOKED,
        FlowState.DECLINED,
        FlowState.EXPIRED,
    ):
        # A terminal flow never presents a live grant, even when a
        # peer-made grant row survives in the ledger (owner revoke
        # only revokes the owner's own grants - slice 48).
        return False
    try:
        grants = orch.network_ledger.grants_for(
            kind="project", resource_id=run.project_id, active_only=True
        )
    except Exception:  # noqa: BLE001 - diagnostics degrade to False
        return False
    people = {run.owner_jumi, run.peer_jumi}
    return any(
        grant.grantor in people
        and grant.grantee in people
        and grant.grantor != grant.grantee
        for grant in grants
    )


def _shared_result(
    ok: bool,
    reason: str,
    orch: Orchestrator | None = None,
    flow_id: str = "",
    *,
    entry_id: Any = None,
    grant_id: Any = None,
) -> dict[str, Any]:
    """One content-free lifecycle result. Ids/state/booleans only."""
    result: dict[str, Any] = {
        "ok": bool(ok),
        "reason": reason,
        "flow_id": flow_id or "",
        "project_id": "",
        "state": "",
        "grant_present": False,
    }
    if entry_id is not None:
        result["entry_id"] = int(entry_id)
    if grant_id is not None:
        result["grant_id"] = grant_id or ""
    if orch is not None and flow_id:
        try:
            run = orch.shared_project_flow.get_run(flow_id)
        except Exception:  # noqa: BLE001
            run = None
        if run is not None:
            result["project_id"] = run.project_id
            result["state"] = run.state.value
            result["grant_present"] = _live_grant_present(orch, run)
    return result


def _shared_no_books() -> dict[str, Any]:
    return _shared_result(False, "no_shared_books")


def _shared_resolve(orch: Orchestrator, flow_id: Any) -> str:
    """Orchestrator resolution: explicit > instance > latest active.

    An explicitly blank or wrong id stays fail-closed ("") - the
    latest-active fallback fills only the None default.
    """
    try:
        return orch._resolve_flow_id(flow_id)
    except Exception:  # noqa: BLE001
        return ""


def start_shared_project(
    project_id: Any, peer_jumi: Any, ttl_seconds: Any = None
) -> dict[str, Any]:
    """Host-invoked invite: create the pending project + INVITED flow.

    Grants nothing. The peer/project ids are host-supplied
    parameters, never parsed from transcript text.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        flow_id = orch.start_shared_project(
            project_id, peer_jumi, ttl_seconds=ttl_seconds
        )
        persist_shared_books()
        if not flow_id:
            return _shared_result(False, "start_denied", orch)
        return _shared_result(True, "ok", orch, flow_id)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _shared_result(False, "failed", orch)


def check_shared_project(flow_id: Any = None) -> dict[str, Any]:
    """Host-invoked permission check. Records grant presence, grants nothing."""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(False, "no_active_flow", orch)
        if orch.shared_project_flow.get_run(resolved) is None:
            return _shared_result(False, "no_active_flow", orch, resolved)
        checked = orch.check_shared_project(resolved)
        persist_shared_books()
        if not checked:
            return _shared_result(False, "check_denied", orch, resolved)
        return _shared_result(True, "ok", orch, resolved)
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch)


def approve_shared_project(
    flow_id: Any = None, by: Any = None
) -> dict[str, Any]:
    """Host-invoked peer approval (explicit `by`). Grants nothing either."""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not isinstance(by, str) or not by.strip():
            return _shared_result(False, "actor_required", orch, resolved)
        if not resolved:
            return _shared_result(False, "no_active_flow", orch)
        if orch.shared_project_flow.get_run(resolved) is None:
            return _shared_result(False, "no_active_flow", orch, resolved)
        approved = orch.approve_shared_project(resolved, by)
        persist_shared_books()
        if not approved:
            return _shared_result(False, "approve_denied", orch, resolved)
        return _shared_result(True, "ok", orch, resolved)
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch)


def create_shared_space(
    flow_id: Any = None, by: Any = None
) -> dict[str, Any]:
    """Host-invoked shared-space creation. Owner only (flow-enforced)."""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(False, "no_active_flow", orch)
        if orch.shared_project_flow.get_run(resolved) is None:
            return _shared_result(False, "no_active_flow", orch, resolved)
        created = orch.create_shared_space(
            resolved, _OWNER if by is None else by
        )
        persist_shared_books()
        if not created:
            return _shared_result(False, "create_denied", orch, resolved)
        return _shared_result(True, "ok", orch, resolved)
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch)


def grant_shared_project(
    flow_id: Any = None,
    grantor: Any = None,
    grantee: Any = None,
    actions: Any = ("write",),
    ttl_seconds: Any = None,
) -> dict[str, Any]:
    """Host-invoked explicit project grant between the flow's participants.

    Defaults: grantor = the configured owner, grantee = the flow's
    peer. Either may be named explicitly by the host, but both must
    be participants of this flow and distinct - anything else fails
    closed and creates nothing. This is the ONLY way sync's
    `can_collaborate(write)` gate opens; check/approve never grant.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_result(False, "no_shared_books", grant_id="")
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(
                False, "no_active_flow", orch, grant_id=""
            )
        run = orch.shared_project_flow.get_run(resolved)
        if run is None:
            return _shared_result(
                False, "no_active_flow", orch, resolved, grant_id=""
            )
        from_jumi = _OWNER if grantor is None else grantor
        to_jumi = run.peer_jumi if grantee is None else grantee
        people = {run.owner_jumi, run.peer_jumi}
        if (
            not isinstance(from_jumi, str)
            or not isinstance(to_jumi, str)
            or from_jumi.strip() not in people
            or to_jumi.strip() not in people
            or from_jumi.strip() == to_jumi.strip()
        ):
            return _shared_result(
                False, "grant_denied", orch, resolved, grant_id=""
            )
        grant_id = orch.network_ledger.grant(
            from_jumi.strip(),
            to_jumi.strip(),
            "project",
            run.project_id,
            actions,
            ttl_seconds=ttl_seconds,
        )
        _mirror_ledger_grants()
        persist_shared_books()
        if not grant_id:
            return _shared_result(
                False, "grant_denied", orch, resolved, grant_id=""
            )
        return _shared_result(
            True, "ok", orch, resolved, grant_id=grant_id
        )
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch, grant_id="")


def sync_shared_project(
    text: Any, flow_id: Any = None, by: Any = None
) -> dict[str, Any]:
    """Host-invoked sync of one PROJECT entry. Needs a write grant.

    The entry text is host-supplied and is never echoed back: the
    result carries only the entry id (-1 when denied), the flow
    state and live grant presence.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_result(
            False, "no_shared_books", entry_id=-1
        )
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(
                False, "no_active_flow", orch, entry_id=-1
            )
        if orch.shared_project_flow.get_run(resolved) is None:
            return _shared_result(
                False, "no_active_flow", orch, resolved, entry_id=-1
            )
        entry_id = orch.sync_shared_project(
            text, resolved, _OWNER if by is None else by
        )
        # Persist even on denial: a denied sync appends a content-free
        # audit record, and lazy expiry may have mutated the books.
        persist_shared_books()
        if not isinstance(entry_id, int) or entry_id <= 0:
            return _shared_result(
                False, "sync_denied", orch, resolved, entry_id=-1
            )
        return _shared_result(
            True, "ok", orch, resolved, entry_id=entry_id
        )
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch, entry_id=-1)


def revoke_shared_project(
    flow_id: Any = None, by: Any = None
) -> dict[str, Any]:
    """Host-invoked owner revoke. Closes future collaboration."""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(False, "no_active_flow", orch)
        if orch.shared_project_flow.get_run(resolved) is None:
            return _shared_result(False, "no_active_flow", orch, resolved)
        revoked = orch.revoke_shared_project(
            resolved, _OWNER if by is None else by
        )
        _mirror_ledger_grants()
        persist_shared_books()
        if not revoked:
            return _shared_result(False, "revoke_denied", orch, resolved)
        return _shared_result(True, "ok", orch, resolved)
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch)


def revoke_shared_grant(
    grant_id: Any = None, by: Any = None, flow_id: Any = None
) -> dict[str, Any]:
    """Host-invoked revoke of ONE ledger grant by its grant id.

    Slice 55: this is the single-grant surface slice 54 left out.
    The grant must be a project grant of the resolved (or
    grant-matched) flow, with both grantor and grantee as that
    flow's participants, and only the grantor themselves may
    revoke it - the ledger's own `revoke(grant_id, by)` decides,
    the bridge invents no broader authority (the default `by`
    is the configured owner, exactly like the other verbs, so a
    peer-made grant needs the peer named explicitly). Unknown,
    blank, already-revoked, wrong-actor and foreign/wrong-project
    ids all fail closed and change nothing; a successful revoke
    closes `can_collaborate(write)` for that grant's path while
    leaving every other grant and the flow state untouched.
    Flow-level `revoke_shared_project` semantics are unchanged.
    The return is content-free (ids/state/booleans only, plus the
    host-supplied grant id - never synced entry text), and a
    successful mutation is flushed via `persist_shared_books()`.
    Never reached from transcript/handle() text.
    """
    gid = grant_id.strip() if isinstance(grant_id, str) else ""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_result(False, "no_shared_books", grant_id=gid)
    try:
        if not gid:
            return _shared_result(
                False, "grant_id_required", orch, grant_id=""
            )
        actor_raw = _OWNER if by is None else by
        actor = actor_raw.strip() if isinstance(actor_raw, str) else ""
        if not actor:
            return _shared_result(
                False, "actor_required", orch, grant_id=gid
            )
        grant = None
        for candidate in orch.network_ledger.grants_for(active_only=False):
            if candidate.grant_id == gid:
                grant = candidate
                break
        if grant is None:
            return _shared_result(
                False, "unknown_grant", orch, grant_id=gid
            )
        grant_kind = getattr(grant.kind, "value", str(grant.kind))
        run = None
        resolved = ""
        if flow_id is not None:
            resolved = _shared_resolve(orch, flow_id)
            if not resolved:
                return _shared_result(
                    False, "no_active_flow", orch, grant_id=gid
                )
            run = orch.shared_project_flow.get_run(resolved)
            if run is None:
                return _shared_result(
                    False, "no_active_flow", orch, resolved, grant_id=gid
                )
        else:
            # No flow named: the grant itself must belong to a
            # shared-project flow in the installed books (project
            # ids are unique in the ledger, so at most one matches).
            if grant_kind == "project":
                try:
                    exported = orch.shared_project_flow.export_state()
                    exported_runs = (
                        exported.get("runs", [])
                        if isinstance(exported, dict)
                        else []
                    )
                except Exception:  # noqa: BLE001
                    exported_runs = []
                for entry in exported_runs:
                    if (
                        isinstance(entry, dict)
                        and entry.get("project_id") == grant.resource_id
                    ):
                        found = orch.shared_project_flow.get_run(
                            str(entry.get("flow_id", ""))
                        )
                        if found is not None:
                            run = found
                            resolved = found.flow_id
            if run is None:
                return _shared_result(
                    False, "foreign_grant", orch, grant_id=gid
                )
        if grant_kind != "project" or grant.resource_id != run.project_id:
            return _shared_result(
                False, "foreign_grant", orch, resolved, grant_id=gid
            )
        people = {run.owner_jumi, run.peer_jumi}
        if (
            grant.grantor not in people
            or grant.grantee not in people
            or grant.grantor == grant.grantee
        ):
            return _shared_result(
                False, "foreign_grant", orch, resolved, grant_id=gid
            )
        if grant.revoked or actor != grant.grantor:
            return _shared_result(
                False, "revoke_denied", orch, resolved, grant_id=gid
            )
        revoked = orch.network_ledger.revoke(gid, actor)
        if not revoked:
            return _shared_result(
                False, "revoke_denied", orch, resolved, grant_id=gid
            )
        _mirror_ledger_grants()
        persist_shared_books()
        return _shared_result(True, "ok", orch, resolved, grant_id=gid)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _shared_result(False, "failed", orch, grant_id=gid)


def forget_shared_project_entry(
    entry_id: Any = None, by: Any = None, flow_id: Any = None
) -> dict[str, Any]:
    """Host-invoked owner-only forget of ONE peer sync entry.

    Slice 56: clears the slice-49 residual where a peer-written
    PROJECT entry stayed in the local scoped store after revoke.
    Audit basis: `ScopedMemoryStore.forget` deletes an entry only
    for its recorded author, and the flow registers every sync
    entry with its author in its entry book - so this surface
    gates *who may ask* (the configured owner, who must also be
    the flow's owner) and *which entry* (that flow's registered
    peer PROJECT sync entry, re-checked against the stored
    entry's author/scope/project), then deletes through that
    existing primitive via the flow's `forget_peer_entry`. It
    invents no broader store authority: owner-authored entries
    (including the shared-space entry), personal/shared/
    temporary entries, other projects' entries and unregistered
    ids all fail closed, and the peer themselves cannot use this
    surface (their own forget stays the store-level primitive).
    The return is content-free (ids/state/booleans only, plus the
    host-supplied entry id - never entry text), and a successful
    forget is flushed via `persist_shared_books()`. Ledger
    grants, flow state and flow-level revoke are unchanged.
    Never reached from transcript/handle() text.
    """
    eid = (
        entry_id
        if isinstance(entry_id, int) and not isinstance(entry_id, bool)
        else -1
    )
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_result(False, "no_shared_books", entry_id=eid)
    try:
        if eid <= 0:
            return _shared_result(False, "entry_id_required", orch, entry_id=-1)
        actor_raw = _OWNER if by is None else by
        actor = actor_raw.strip() if isinstance(actor_raw, str) else ""
        if not actor:
            return _shared_result(False, "actor_required", orch, entry_id=eid)
        owners_by_flow = {}
        try:
            exported = orch.shared_project_flow.export_state()
            if isinstance(exported, dict) and isinstance(exported.get("entry_owners"), dict):
                owners_by_flow = exported["entry_owners"]
        except Exception:  # noqa: BLE001
            owners_by_flow = {}
        resolved = ""
        run = None
        if flow_id is not None:
            resolved = _shared_resolve(orch, flow_id)
            if not resolved:
                return _shared_result(False, "no_active_flow", orch, entry_id=eid)
            run = orch.shared_project_flow.get_run(resolved)
            if run is None:
                return _shared_result(False, "no_active_flow", orch, resolved, entry_id=eid)
        else:
            for fid, owners in owners_by_flow.items():
                if isinstance(owners, dict) and str(eid) in owners:
                    candidate = orch.shared_project_flow.get_run(str(fid))
                    if candidate is not None:
                        resolved = candidate.flow_id
                        run = candidate
                        break
            if run is None:
                resolved = _shared_resolve(orch, None)
                if resolved:
                    run = orch.shared_project_flow.get_run(resolved)
                if run is None:
                    return _shared_result(False, "no_active_flow", orch, entry_id=eid)
        configured = _OWNER.strip() if isinstance(_OWNER, str) else ""
        if actor != configured or actor != run.owner_jumi:
            return _shared_result(False, "forget_denied", orch, resolved, entry_id=eid)
        lookup = getattr(orch.scoped_memory, "entry_by_id", None)
        entry = lookup(eid) if callable(lookup) else None
        if entry is None:
            return _shared_result(False, "unknown_entry", orch, resolved, entry_id=eid)
        registered = owners_by_flow.get(resolved, {})
        registered_owner = registered.get(str(eid)) if isinstance(registered, dict) else None
        scope_value = getattr(entry.scope, "value", entry.scope)
        if (
            scope_value != "project"
            or getattr(entry, "project_id", "") != run.project_id
            or getattr(entry, "owner", "") != run.peer_jumi
            or registered_owner != run.peer_jumi
        ):
            return _shared_result(False, "foreign_entry", orch, resolved, entry_id=eid)
        forgotten = orch.forget_shared_project_entry(eid, resolved, actor)
        if not forgotten:
            return _shared_result(False, "forget_denied", orch, resolved, entry_id=eid)
        persist_shared_books()
        return _shared_result(True, "ok", orch, resolved, entry_id=eid)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _shared_result(False, "failed", orch, entry_id=eid)


def shared_project_status(flow_id: Any = None) -> dict[str, Any]:
    """Content-free status read for one flow (or the latest active)."""
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _shared_no_books()
    try:
        resolved = _shared_resolve(orch, flow_id)
        if not resolved:
            return _shared_result(False, "no_active_flow", orch)
        run = orch.shared_project_flow.get_run(resolved)
        if run is None:
            return _shared_result(False, "no_active_flow", orch, resolved)
        return _shared_result(True, "ok", orch, resolved)
    except Exception:  # noqa: BLE001
        return _shared_result(False, "failed", orch)


_TIMELINE_CAP = 40
_TIMELINE_SAFE = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-.:"
)


def _timeline_id(value: Any) -> str:
    """One audit id rendered safe: known id characters only, capped.

    Audit rows are already content-free, but the timeline re-whitelists
    every field it prints so a future audit field can never smuggle
    entry text (or a pairing fingerprint) onto the screen by accident.
    """
    if value is None:
        return ""
    text = str(value)
    cleaned = "".join(ch for ch in text if ch in _TIMELINE_SAFE)
    return cleaned[:80]


def _timeline_line(parts: list[tuple[str, Any]]) -> str:
    rendered = []
    for label, value in parts:
        safe = _timeline_id(value)
        if safe:
            rendered.append(f"{label}={safe}")
    return " ".join(rendered)


def shared_activity_timeline(flow_id: Any = None) -> dict[str, Any]:
    """Metadata-only Jumi Network activity timeline (slice 65).

    Merges the existing content-free audit books - network ledger,
    shared-project flow, pairing book, and project/shared-scope
    memory - into one capped, newest-first text block for the
    Shared Projects screen. Only whitelisted id/state fields are
    rendered (never entry text, envelope payloads, secrets or the
    pairing fingerprint), personal-scope memory events are excluded,
    and an explicit flow id that does not resolve fails closed with
    no timeline at all. With no books installed the honest
    no_shared_books reply rides along, timeline empty.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        result = _shared_no_books()
        result["timeline_text"] = ""
        return result
    try:
        resolved = ""
        wanted_project = ""
        if flow_id is not None and str(flow_id).strip():
            resolved = _shared_resolve(orch, flow_id)
            if not resolved:
                result = _shared_result(False, "no_active_flow", orch)
                result["timeline_text"] = ""
                return result
            run = orch.shared_project_flow.get_run(resolved)
            if run is None:
                # Explicit wrong-device/wrong-flow id: fail closed,
                # never fall back to another project's timeline.
                result = _shared_result(False, "no_active_flow", orch, resolved)
                result["timeline_text"] = ""
                return result
            wanted_project = _timeline_id(run.project_id)

        def _wanted(event_flow: Any, event_project: Any) -> bool:
            if not resolved:
                return True
            if _timeline_id(event_flow) == _timeline_id(resolved):
                return True
            return bool(
                wanted_project
                and _timeline_id(event_project) == wanted_project
            )

        rows: list[tuple[float, int, int, str]] = []
        order = 0

        def _push(at: Any, seq: Any, line: str) -> None:
            nonlocal order
            if not line:
                return
            try:
                stamp = float(at)
            except Exception:  # noqa: BLE001 - unknown time sorts first
                stamp = 0.0
            try:
                seq_no = int(seq)
            except Exception:  # noqa: BLE001
                seq_no = 0
            rows.append((stamp, order, seq_no, line))
            order += 1

        for event in orch.network_ledger.audit_events():
            # Ledger grant rows carry the project in resource_id
            # (resource_kind="project") with project_id empty; count
            # that as the project so grant/revoke rows reach the
            # flow timeline instead of being filtered out.
            event_project = getattr(event, "project_id", "") or (
                getattr(event, "resource_id", "")
                if getattr(event, "resource_kind", "") == "project"
                else ""
            )
            if not _wanted("", event_project):
                continue
            head = _timeline_id(getattr(event, "kind", ""))
            if not head:
                continue
            line = _timeline_line([
                ("actor", getattr(event, "actor", "")),
                ("grantee", getattr(event, "grantee", "")),
                ("resource", getattr(event, "resource_id", "")),
                ("grant", getattr(event, "grant_id", "")),
                ("project", getattr(event, "project_id", "")),
            ])
            _push(getattr(event, "at", 0.0), getattr(event, "seq", 0),
                  f"#{_timeline_id(getattr(event, 'seq', ''))} {head} {line}".strip())

        for event in orch.shared_project_flow.audit_events():
            if not _wanted(event.get("flow_id", ""), event.get("project_id", "")):
                continue
            head = _timeline_id(event.get("kind", ""))
            if not head:
                continue
            line = _timeline_line([
                ("state", event.get("state", "")),
                ("actor", event.get("actor", "")),
                ("project", event.get("project_id", "")),
                ("flow", event.get("flow_id", "")),
            ])
            _push(event.get("at", 0.0), event.get("seq", 0),
                  f"#{_timeline_id(event.get('seq', ''))} {head} {line}".strip())

        if orch.pairing_book is not None and not resolved:
            for event in orch.pairing_book.audit_events():
                head = _timeline_id(event.get("kind", ""))
                if not head:
                    continue
                # The pairing fingerprint is deliberately NOT rendered.
                line = _timeline_line([
                    ("state", event.get("state", "")),
                    ("actor", event.get("actor", "")),
                    ("peer", event.get("peer_jumi", "")),
                    ("pairing", event.get("pairing_id", "")),
                ])
                _push(event.get("at", 0.0), event.get("seq", 0),
                      f"#{_timeline_id(event.get('seq', ''))} {head} {line}".strip())

        for event in orch.scoped_memory.audit_events():
            if event.get("scope", "") not in ("project", "shared"):
                continue
            if not _wanted("", event.get("project_id", "")):
                continue
            head = _timeline_id(event.get("kind", ""))
            if not head:
                continue
            line = _timeline_line([
                ("scope", event.get("scope", "")),
                ("project", event.get("project_id", "")),
                ("owner", event.get("owner", "")),
                ("entry", event.get("entry_id", "")),
            ])
            _push(event.get("at", 0.0), 0, f"{head} {line}".strip())

        rows.sort(key=lambda row: (row[0], row[1]))
        recent = rows[-_TIMELINE_CAP:]
        text = "\n".join(row[3] for row in reversed(recent))
        result = _shared_result(True, "ok", orch, resolved)
        result["timeline_text"] = text
        return result
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        result = _shared_result(False, "failed", orch, resolved)
        result["timeline_text"] = ""
        return result


def _pairing_result(
    ok: bool,
    reason: str,
    orch: Orchestrator | None = None,
    flow_id: str = "",
    *,
    pairing_id: Any = "",
    kind: Any = "",
    envelope: Any = None,
    entry_id: Any = None,
    grant_id: Any = None,
    consumed: Any = None,
) -> dict[str, Any]:
    """One content-free pairing/transport result (slice 58).

    Same base keys as `_shared_result`, plus the pairing ids/kind
    and - only when an envelope was made or handed in - the
    envelope text itself, which is the host's handoff payload, not
    a leak: QR/file/copy is how it travels. No entry text, grant
    payload or secret ever rides this dict.
    """
    result = _shared_result(
        ok, reason, orch, flow_id, entry_id=entry_id, grant_id=grant_id
    )
    result["pairing_id"] = pairing_id or ""
    result["kind"] = kind or ""
    result["envelope"] = envelope
    if consumed is not None:
        result["consumed"] = bool(consumed)
    return result


def _peer_e2e_no_book() -> dict[str, Any]:
    return {
        "ok": False,
        "reason": "no_peer_e2e_book",
        "configured": False,
        "available": False,
        "transport_mode": "plain_legacy",
        "local_fingerprint": "",
        "peers": [],
    }


def peer_e2e_status() -> dict[str, Any]:
    """Slice 69: content-free E2E status (fingerprints only).

    Never returns a private key, a session key, entry text or a
    packet. With no book installed this is the honest
    `no_peer_e2e_book` - syncs then stay on the shipped plaintext
    body and must not be described as encrypted.
    """
    if _PEER_E2E_BOOK is None:
        return _peer_e2e_no_book()
    try:
        status = _PEER_E2E_BOOK.status_dict()
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _peer_e2e_no_book()
    # Slice 90: transport_mode rides only on this status shape. The
    # slice-84 panel flat shape and _shared_result stay unchanged
    # (exact-shape neighbours); per-envelope honesty for syncs is
    # the body e2e marker itself (1 encrypted / 0 explicit plain).
    return {
        "ok": True,
        "reason": "ok",
        **status,
        "transport_mode": (
            "e2e_configured" if status.get("available") else "unavailable"
        ),
    }


def register_peer_e2e_key(peer_jumi: Any, public_key_b64: Any) -> dict[str, Any]:
    """Slice 69: pin a peer's X25519 PUBLIC key. Host-invoked only.

    A changed key for an already-pinned peer is rejected
    (`peer_key_changed`) until `revoke_peer_e2e_key` runs first.
    Returns status only - the public key itself is not echoed.
    """
    if _PEER_E2E_BOOK is None:
        return _peer_e2e_no_book()
    try:
        ok, reason = _PEER_E2E_BOOK.register_peer(peer_jumi, public_key_b64)
    except Exception:  # noqa: BLE001
        return {
            **_peer_e2e_no_book(), "configured": True, "ok": False,
            "reason": "failed", "transport_mode": "unavailable",
        }
    result = peer_e2e_status()
    result["ok"] = bool(ok)
    result["reason"] = reason
    if ok:
        # Slice 83: a newly pinned PUBLIC key is durable state -
        # flush best-effort so the pin survives process restart
        # (no-op without a snapshot store; never fails the call).
        persist_shared_books()
    return result


def revoke_peer_e2e_key(peer_jumi: Any) -> dict[str, Any]:
    """Slice 69: drop a pinned peer key (and its session-key cache)."""
    if _PEER_E2E_BOOK is None:
        return _peer_e2e_no_book()
    try:
        removed = bool(_PEER_E2E_BOOK.revoke_peer(peer_jumi))
    except Exception:  # noqa: BLE001
        removed = False
    result = peer_e2e_status()
    result["ok"] = removed
    result["reason"] = "ok" if removed else "peer_key_not_found"
    if removed:
        # Slice 83: revocation must be durable too (see register).
        persist_shared_books()
    return result


def _peer_e2e_panel_flat() -> dict[str, Any]:
    """Slice 84: flat scalar panel shape for the Kotlin hosts.

    Carries only shareable PUBLIC material: this Jumi's own public
    key (the one thing that may leave the phone for pinning), its
    fingerprint, and pinned peer id+fingerprint lines. Never a
    private key, never a peer public key, never packet/content.
    """
    if _PEER_E2E_BOOK is None:
        return {
            "ok": False,
            "reason": "no_peer_e2e_book",
            "configured": False,
            "available": False,
            "local_jumi": "",
            "local_fingerprint": "",
            "public_key_b64": "",
            "peer_count": 0,
            "peers_text": "",
            "touch_target_dp": 48,
        }
    try:
        status = _PEER_E2E_BOOK.status_dict()
        peers = status.get("peers") or []
        peers_text = "\n".join(
            "%s %s" % (entry.get("peer_jumi", ""), entry.get("fingerprint", ""))
            for entry in peers
            if isinstance(entry, dict)
        )
        return {
            "ok": True,
            "reason": "ok",
            "configured": True,
            "available": bool(status.get("available")),
            "local_jumi": str(getattr(_PEER_E2E_BOOK, "local_jumi", "") or ""),
            "local_fingerprint": str(status.get("local_fingerprint") or ""),
            "public_key_b64": str(_PEER_E2E_BOOK.public_key_b64() or ""),
            "peer_count": len(peers),
            "peers_text": peers_text,
            "touch_target_dp": 48,
        }
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {
            "ok": False,
            "reason": "no_peer_e2e_book",
            "configured": False,
            "available": False,
            "local_jumi": "",
            "local_fingerprint": "",
            "public_key_b64": "",
            "peer_count": 0,
            "peers_text": "",
            "touch_target_dp": 48,
        }


def peer_e2e_panel_status() -> dict[str, Any]:
    """Slice 84: Network panel status (flat, host-invoked only)."""
    return _peer_e2e_panel_flat()


def peer_e2e_pin_key(peer_jumi: Any, public_key_b64: Any) -> dict[str, Any]:
    """Slice 84: pin a peer PUBLIC key from the panel, flat reply.

    Delegates to the slice-69/83 register path (changed keys are
    rejected until revoked; a successful pin flushes durable).
    The peer public key is never echoed back.
    """
    result = register_peer_e2e_key(peer_jumi, public_key_b64)
    flat = _peer_e2e_panel_flat()
    flat["ok"] = bool(result.get("ok"))
    flat["reason"] = str(result.get("reason") or "failed")
    return flat


def peer_e2e_revoke_peer_key(peer_jumi: Any) -> dict[str, Any]:
    """Slice 84: revoke a pinned peer from the panel, flat reply."""
    result = revoke_peer_e2e_key(peer_jumi)
    flat = _peer_e2e_panel_flat()
    flat["ok"] = bool(result.get("ok"))
    flat["reason"] = str(result.get("reason") or "failed")
    return flat


def _peer_e2e_qr_flat(link: Any = None, reason: str = "failed",
                      peer_jumi: str = "", peer_fingerprint: str = "",
                      reply_link: Any = None,
                      ok: bool = False) -> dict[str, Any]:
    """Slice 135: flat QR-invite reply = panel shape + QR fields.

    Carries only shareable PUBLIC material: this Jumi's own invite
    link (public key inside), the pinned peer's id/fingerprint and,
    on accept, the acceptor's own reply invite link. Never a
    private key, never packet/content. The link itself is public
    material and is honestly labelled link_encrypted=False; E2E
    confidentiality starts with the packets after both pins land.
    """
    flat = _peer_e2e_panel_flat()
    desc = _e2e_invite_descriptor(link or reply_link)
    flat["ok"] = bool(ok)
    flat["reason"] = str(reason or "failed")
    flat["qr_link"] = str(link or "")
    flat["reply_link"] = str(reply_link or "")
    flat["peer_jumi"] = str(peer_jumi or "")
    flat["peer_fingerprint"] = str(peer_fingerprint or "")
    flat["link_kind"] = str(desc.get("kind") or "")
    flat["link_encrypted"] = bool(desc.get("link_encrypted"))
    flat["e2e_invite"] = int(desc.get("e2e_invite") or 0)
    return flat


def peer_e2e_qr_invite_make() -> dict[str, Any]:
    """Slice 135: make this Jumi's QR E2E invite link (host-invoked).

    The link carries only this Jumi's PUBLIC key/id/fingerprint, so
    the other phone can scan it and pin without hand-typing. With
    no E2E book installed this fails closed (no link, no fallback).
    """
    if _PEER_E2E_BOOK is None:
        return _peer_e2e_qr_flat(reason="no_peer_e2e_book")
    try:
        link, reason = _make_e2e_invite_link(_PEER_E2E_BOOK)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _peer_e2e_qr_flat(reason="failed")
    return _peer_e2e_qr_flat(
        link=link, reason=reason, ok=link is not None)


def peer_e2e_qr_invite_accept(link: Any) -> dict[str, Any]:
    """Slice 135: pin the peer in a scanned/pasted QR invite link.

    Delegates to the shipped register_peer rules (first pin wins;
    a changed key is rejected until revoked). On success the reply
    carries this Jumi's own invite link in ``reply_link`` for the
    first phone to pin back, and the new pin is flushed durable
    exactly like the typed pin path. Accepting creates no grant
    and enables no sync by itself. Never raises into Kotlin.
    """
    if _PEER_E2E_BOOK is None:
        return _peer_e2e_qr_flat(reason="no_peer_e2e_book")
    try:
        reply_link, reason, peer_jumi, peer_fp = _accept_e2e_invite_link(
            _PEER_E2E_BOOK, link)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _peer_e2e_qr_flat(reason="failed")
    ok = reason == "ok"
    pinned = bool(ok or str(reason).startswith("pinned_reply_failed:"))
    if pinned:
        # Slice 83: a newly pinned PUBLIC key is durable state -
        # flush best-effort (same as register_peer_e2e_key).
        try:
            persist_shared_books()
        except Exception:  # noqa: BLE001 - flush never fails the call
            pass
    return _peer_e2e_qr_flat(
        reply_link=reply_link, reason=reason, peer_jumi=peer_jumi,
        peer_fingerprint=peer_fp, ok=ok)



def create_pairing_invite(
    peer_jumi: Any = None, ttl_seconds: Any = None,
    pairing_id: Any = None, nonce: Any = None,
) -> dict[str, Any]:
    """Host-invoked pairing invite (slice 58). Manual handoff only.

    The returned `envelope` is the unsigned pair_invite text the
    host shows (QR/file/copy). The pending record + nonce are
    flushed to the host snapshot before returning, so a reopened
    book can still complete the handshake. Fail-closed with no
    books / no pairing book. Never reached from transcript text.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books")
    try:
        text, reason, pid = orch.create_pairing_invite(
            peer_jumi,
            600 if ttl_seconds is None else ttl_seconds,
            pairing_id=pairing_id, nonce=nonce,
        )
        if text is None:
            return _pairing_result(False, reason, orch, pairing_id=pid)
        persist_shared_books()
        return _pairing_result(
            True, "ok", orch, pairing_id=pid, kind="pair_invite",
            envelope=text,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _pairing_result(False, "failed", orch)


def accept_pairing_invite(
    envelope_text: Any = None, nonce: Any = None
) -> dict[str, Any]:
    """Host-invoked pairing accept: hand in a pair_invite envelope.

    Derives this side's pairing secret and returns the unsigned
    pair_accept envelope for handoff back. Wrong-recipient,
    expired or malformed invites fail closed before any record is
    kept. The derived secret is flushed with the snapshot and
    never returned or audited in clear.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books")
    try:
        text, reason, pid = orch.accept_pairing_invite(
            envelope_text, nonce=nonce
        )
        if text is None:
            return _pairing_result(False, reason, orch, pairing_id=pid)
        persist_shared_books()
        return _pairing_result(
            True, "ok", orch, pairing_id=pid, kind="pair_accept",
            envelope=text,
        )
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", orch)


def confirm_pairing(envelope_text: Any = None) -> dict[str, Any]:
    """Host-invoked pairing confirm: hand in a pair_accept envelope.

    Marks this side paired and returns the signed pair_confirm
    envelope for handoff to the responder, whose import completes
    their side. Fail-closed on wrong-kind/wrong-recipient/expired
    input or an unknown pairing.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books")
    try:
        text, reason, pid = orch.confirm_pairing(envelope_text)
        if text is None:
            return _pairing_result(False, reason, orch, pairing_id=pid)
        persist_shared_books()
        return _pairing_result(
            True, "ok", orch, pairing_id=pid, kind="pair_confirm",
            envelope=text,
        )
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", orch)


def export_shared_envelope(
    kind: Any = None, flow_id: Any = None, text: Any = None,
    entry_id: Any = None, grant_id: Any = None, ttl_seconds: Any = None,
) -> dict[str, Any]:
    """Host-invoked maker: sign one application envelope for handoff.

    Local gates run before signing (see
    `Orchestrator.make_shared_envelope`); a successful make consumes
    a per-sender sequence number, so the books are flushed before
    returning. The returned `envelope` is the handoff payload.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books")
    eid = (
        entry_id
        if isinstance(entry_id, int) and not isinstance(entry_id, bool)
        else None
    )
    try:
        envelope_text, reason, meta = orch.make_shared_envelope(
            kind, flow_id, text=text, entry_id=eid, grant_id=grant_id,
            ttl_seconds=600 if ttl_seconds is None else ttl_seconds,
        )
        base = dict(meta or {})
        if envelope_text is None:
            return _pairing_result(
                False, reason, orch, base.get("flow_id", ""),
                pairing_id=base.get("pairing_id", ""),
                kind=base.get("kind", ""),
                entry_id=base.get("entry_id"), grant_id=base.get("grant_id"),
            )
        persist_shared_books()
        return _pairing_result(
            True, "ok", orch, base.get("flow_id", ""),
            pairing_id=base.get("pairing_id", ""), kind=base.get("kind", ""),
            envelope=envelope_text,
            entry_id=base.get("entry_id"), grant_id=base.get("grant_id"),
        )
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", orch)


def import_shared_envelope(envelope_text: Any = None) -> dict[str, Any]:
    """Host-invoked receiver: verify one handed-in envelope and route it.

    Transport verification runs first; a verified envelope is
    consumed even when the project gate denies it, and the books
    are flushed whenever anything was consumed or applied, so
    sequence/replay state survives a reopen. Returns ids/state
    only - never the imported text.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books")
    try:
        ok, reason, meta = orch.import_shared_envelope(envelope_text)
        base = dict(meta or {})
        if ok or base.get("consumed"):
            persist_shared_books()
        return _pairing_result(
            bool(ok), reason, orch, base.get("flow_id", ""),
            pairing_id=base.get("pairing_id", ""), kind=base.get("kind", ""),
            entry_id=base.get("entry_id"), grant_id=base.get("grant_id"),
            consumed=base.get("consumed", False),
        )
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", orch)



def _stop_lan_server() -> None:
    """Stop the slice-64 LAN server if running. Never raises."""
    global _LAN_SERVER
    server = _LAN_SERVER
    _LAN_SERVER = None
    if server is not None:
        try:
            server.stop()
        except Exception:  # noqa: BLE001
            pass


def _lan_result(resp: Any, orch: Any = None) -> dict[str, Any]:
    """Content-free LAN reply from a lan_pairing client/server dict."""
    base = _pairing_result(False, "failed", orch)
    if not isinstance(resp, dict):
        return base
    result = _pairing_result(
        bool(resp.get("ok")), str(resp.get("reason") or ("ok" if resp.get("ok") else "failed")), orch,
        str(resp.get("flow_id") or ""),
        pairing_id=resp.get("pairing_id", ""),
        kind=resp.get("kind", ""),
        envelope=resp.get("envelope"),
        entry_id=resp.get("entry_id"), grant_id=resp.get("grant_id"),
        consumed=resp.get("consumed") if "consumed" in resp else None,
    )
    if resp.get("project_id") is not None:
        result["project_id"] = resp.get("project_id") or ""
    if resp.get("state") is not None:
        result["state"] = resp.get("state") or ""
    if "grant_present" in resp:
        result["grant_present"] = bool(resp.get("grant_present"))
    return result


def start_lan_pairing(host: Any = None, port: Any = None) -> dict[str, Any]:
    """Host-invoked: start LAN pairing server over installed books.

    Binds (host or 0.0.0.0, port or 0=ephemeral). Handlers are the
    bridge accept/import functions themselves, so PairingBook +
    gateway/ledger gates and persist-after-mutation all apply
    unchanged. Returns envelope=url for the peer to use.
    """
    global _LAN_SERVER
    if _LAN_SERVER is not None:
        return _lan_start_state("already_running")
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books", kind="lan")
    bind_host = str(host) if host else "0.0.0.0"
    try:
        bind_port = 0 if port is None else int(port)
        if isinstance(port, bool) or bind_port < 0 or bind_port > 65535:
            raise ValueError("bad_port")
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "bad_port", orch, kind="lan")
    try:
        server = LanPairingServer(bind_host, bind_port, accept_pairing_invite, import_shared_envelope)
        server.start()
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "bind_failed", orch, kind="lan")
    _LAN_SERVER = server
    return _lan_start_state("running", orch=orch)


def _lan_start_state(state: str, orch: Any = None) -> dict[str, Any]:
    result = _pairing_result(state == "running", "ok" if state == "running" else state,
                             orch, kind="lan",
                             envelope=getattr(_LAN_SERVER, "url", None))
    result["state"] = state
    return result


def stop_lan_pairing() -> dict[str, Any]:
    if _LAN_SERVER is None:
        result = _pairing_result(False, "not_running", kind="lan")
        result["state"] = "not_running"
        return result
    _stop_lan_server()
    result = _pairing_result(True, "ok", kind="lan")
    result["state"] = "stopped"
    return result


def lan_pairing_status() -> dict[str, Any]:
    if _LAN_SERVER is None:
        result = _pairing_result(False, "not_running", kind="lan")
        result["state"] = "not_running"
        return result
    result = _pairing_result(True, "ok", kind="lan", envelope=_LAN_SERVER.url)
    result["state"] = "running"
    return result


def send_lan_pairing_invite(base_url: Any = None, envelope_text: Any = None) -> dict[str, Any]:
    """Host-invoked client: POST a pair_invite envelope over LAN."""
    if not isinstance(envelope_text, str) or not envelope_text.strip():
        return _pairing_result(False, "empty_envelope", kind="lan")
    try:
        _status, resp = _lan_send_invite(base_url, envelope_text)
    except Exception:  # noqa: BLE001 - client never raises into Kotlin
        return _pairing_result(False, "failed", kind="lan")
    return _lan_result(resp)


def send_lan_envelope(base_url: Any = None, envelope_text: Any = None) -> dict[str, Any]:
    """Host-invoked client: POST any signed envelope over LAN."""
    if not isinstance(envelope_text, str) or not envelope_text.strip():
        return _pairing_result(False, "empty_envelope", kind="lan")
    try:
        _status, resp = _lan_send_envelope(base_url, envelope_text)
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", kind="lan")
    return _lan_result(resp)


def lan_pairing_peer_status(base_url: Any = None) -> dict[str, Any]:
    try:
        _status, resp = _lan_status(base_url)
    except Exception:  # noqa: BLE001
        return _pairing_result(False, "failed", kind="lan")
    return _lan_result(resp)


def forget_and_export_shared_entry(
    entry_id: Any = None, by: Any = None, flow_id: Any = None,
    ttl_seconds: Any = None,
) -> dict[str, Any]:
    """Host-invoked peer-forget symmetry (slice 60).

    As the configured owner this device forgets ONE registered
    PROJECT sync entry locally and returns the signed `forget`
    envelope for the peer in the same call - either its own
    entry as author, or one peer-authored entry as flow owner -
    over the slice-58 manual handoff. Never from transcript
    text and never a new channel. All gates (actor,
    registration, stored author/scope/project, space-entry
    exclusion, paired pairing) live in the orchestrator's
    combined operation: the envelope is signed first (the maker
    needs the stored entry), then the local entry is deleted,
    so every denial before the delete touches nothing locally.
    A signed-but-not-deleted outcome still persists the pairing
    sequence it consumed. The successful reply carries the
    envelope as the one handoff payload plus content-free ids.
    """
    orch = _shared_lifecycle_orchestrator()
    if orch is None:
        return _pairing_result(False, "no_shared_books", kind="forget")
    eid = entry_id
    if isinstance(eid, bool) or not isinstance(eid, int) or eid <= 0:
        return _pairing_result(
            False, "entry_id_required", orch, kind="forget", entry_id=-1
        )
    actor = _OWNER if by is None else by
    if not isinstance(actor, str) or not actor.strip():
        return _pairing_result(
            False, "actor_required", orch, kind="forget", entry_id=eid
        )
    try:
        env_text, reason, meta = orch.forget_and_export_shared_entry(
            eid, flow_id, actor,
            ttl_seconds=600 if ttl_seconds is None else ttl_seconds,
        )
        base = dict(meta or {})
        if env_text is None:
            if base.get("made"):
                persist_shared_books()
            return _pairing_result(
                False, reason, orch, base.get("flow_id", ""),
                pairing_id=base.get("pairing_id", ""), kind="forget",
                entry_id=base.get("entry_id", eid),
                grant_id=base.get("grant_id", ""),
            )
        persist_shared_books()
        return _pairing_result(
            True, "ok", orch, base.get("flow_id", ""),
            pairing_id=base.get("pairing_id", ""), kind="forget",
            envelope=env_text,
            entry_id=base.get("entry_id", eid),
            grant_id=base.get("grant_id", ""),
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _pairing_result(
            False, "failed", orch, kind="forget", entry_id=eid
        )


def handle(command: Any, locked: Any = False) -> dict[str, Any]:
    """Fresh invocation. No history carry-over, by design."""
    global _CURRENT, _LAST
    try:
        if not isinstance(command, str):
            return {
                "spoken": "",
                "status": Status.FAILED.value,
                "pending_token": None,
            }
        # Deterministic stop / kill-switch (OpenDive pattern-only): runs before
        # hub or orchestrator so "stop everything" always trips the kill switch
        # and releases any active accessibility lease immediately.
        if _FAST_KILL_SWITCH.is_stop_command(command):
            _FAST_KILL_SWITCH.trigger("instant_stop_triggered")
            _ACCESSIBILITY_LEASE.release()
            _record_fast_action(
                "stop_all", "blocked" if bool(locked) else "succeeded", "instant_stop"
            )
            if bool(locked):
                return {
                    "spoken": "Device locked. Fast actions stopped and nothing else was changed.",
                    "status": "blocked",
                    "pending_token": None,
                }
            return {
                "spoken": "Stopped. Fast actions are paused until reset.",
                "status": Status.SUCCEEDED.value,
                "pending_token": None,
            }
        # Host wiring: deterministic JumiHub intents run through the hub
        # (same permission/audit gates). Anything else falls through to
        # the unchanged Orchestrator path below.
        try:
            _hub_reply = _hub_voice_reply(command, bool(locked))
        except Exception:  # noqa: BLE001 - hub fault never blocks the turn
            _hub_reply = None
        if _hub_reply is not None:
            return _hub_reply
        # Fast local tool-first route (Eta pattern-only, zero copied code):
        # allowlisted local actions & deterministic stop/kill-switch run
        # behind the permission/lock gate with no model round-trip. Unknown
        # or screen-requiring commands return None and fall through cleanly.
        try:
            _fast_reply = _fast_action_reply(command, bool(locked))
        except Exception:  # noqa: BLE001 - fast-route fault fails closed
            _fast_reply = None
        if _fast_reply is not None:
            return _fast_reply
        # Any previous runtime is dropped before a new one is created.
        # The backends are shared host configuration (like the model);
        # the working state and approvals inside the Orchestrator are not.
        # Slice 52: host-supplied shared books (None = per-invocation
        # RAM defaults inside Orchestrator, exactly as shipped before).
        # Working state and approvals still never carry over.
        # Slice 63 Patch D: lazy-ensure the always-on gateway (only
        # when books are installed); mirror mode never attaches it.
        _ensure_bridge_gateway()
        _CURRENT = Orchestrator(
            provider=_MODEL,
            memory=_MEMORY,
            vault=_VAULT,
            shadow=_shared_shadow(),
            owner=_OWNER,
            scoped_memory=_SCOPED_MEMORY,
            network_ledger=_NETWORK_LEDGER,
            shared_project_flow=_SHARED_FLOW,
            pairing_book=_PAIRING_BOOK,
            peer_e2e_book=_PEER_E2E_BOOK,
            permission_gateway=(False if _GATEWAY_OPT_OUT else _PERMISSION_GATEWAY),
            local_note_writer=_LOCAL_NOTE_WRITER,
            browser_opener=_BROWSER_OPENER,
        local_photo_reader=_LOCAL_PHOTO_READER,
            search_provider=_SEARCH_PROVIDER,
        seo_auditor=_SEO_AUDITOR,
        personal_rule_store=_PERSONAL_RULES,
        hardware_bridge=_HARDWARE_BRIDGE,
        plugin_store_path=_PLUGIN_STORE_PATH,
        )
        turn = _CURRENT.handle(command, bool(locked))
        _LAST = turn
        reply = _reply_dict(turn)
        # Slice 79: when the live roster routes this chat turn to an
        # enabled specialist, label the spoken reply with that
        # specialist. Main Jumi's gated path already produced the
        # turn; the label adds no execution and no new wire key.
        # Only succeeded/partial turns are labelled - pending,
        # blocked, refused and failed turns stay exactly as shipped.
        try:
            if reply.get("status") in (
                Status.SUCCEEDED.value, Status.PARTIAL.value,
            ) and str(reply.get("spoken") or "").strip():
                routed = _AGENT_ROSTER.route(command)
                if routed.get("routed"):
                    agent = _AGENT_ROSTER.get_agent(routed.get("agent_id", ""))
                    if agent is not None:
                        reply["spoken"] = (
                            f"{agent['name']} ({agent['role']} specialist "
                            f"via main Jumi): {reply['spoken']}"
                        )
        except Exception:  # noqa: BLE001 - a label fault never fails a turn
            pass
        # Slice 81: a succeeded/partial turn retains one verified
        # completion record in RAM for the owner's learning
        # preview. Nothing is previewed or stored automatically;
        # pending/blocked/refused/failed turns teach nothing.
        try:
            if reply.get("status") in (
                Status.SUCCEEDED.value, Status.PARTIAL.value,
            ) and str(reply.get("spoken") or "").strip():
                _record_completed_turn_for_learning(
                    command, reply.get("spoken", ""))
        except Exception:  # noqa: BLE001 - learning retention never fails a turn
            pass
        # Best-effort snapshot flush: a persistence fault degrades to
        # process-local sharing, never to a failed turn.
        persist_shared_books()
        return reply
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        _CURRENT = None
        _LAST = None
        return _failure()


def confirm(token: Any, locked: Any = False) -> dict[str, Any]:
    global _LAST
    try:
        if _CURRENT is None:
            return {
                "spoken": "That confirmation has expired.",
                "status": Status.EXPIRED.value,
                "pending_token": None,
            }
        turn = _CURRENT.confirm(str(token), bool(locked))
        _LAST = turn
        persist_shared_books()
        return _reply_dict(turn)
    except Exception:  # noqa: BLE001
        return _failure()


def decline(token: Any) -> dict[str, Any]:
    global _LAST
    try:
        if _CURRENT is None:
            return {
                "spoken": casual_line("declined"),
                "status": Status.SUCCEEDED.value,
                "pending_token": None,
            }
        turn = _CURRENT.decline(str(token))
        _LAST = turn
        return _reply_dict(turn)
    except Exception:  # noqa: BLE001
        return _failure()


def reset() -> None:
    """Drop the live runtime. Called on session teardown and in tests.

    The installed model/agent and any configured storage are deliberately
    NOT cleared: like the model, they are startup configuration, not
    per-invocation state. `set_model(None)` / `close_storage()` clear them.
    """
    global _CURRENT, _LAST, _DAILY_LEARNING, _AGENT_ROSTER, _SCOPE_REGISTRY
    _CURRENT = None
    _LAST = None
    _SECURE_INPUT_BOX.reset()
    _PAIRING_SAS_VERIFIED.clear()
    _ACCESSIBILITY_LEASE.release()
    _FAST_KILL_SWITCH.reset()
    _MANUAL_IMPORT_SERVICE.reset()
    # Slice 110: a reset session gets a fresh scope book, and the live
    # roster is re-pointed at it. The roster's own agent list is kept
    # (reset is session teardown, not a storage close), so a restored
    # roster never loses its specialists - only stale grants die.
    _SCOPE_REGISTRY = SpecialistScopeRegistry()
    _AGENT_ROSTER._scope_registry = _SCOPE_REGISTRY
    _DAILY_LEARNING = _new_daily_learning_service()
    _LEARNING_LAST_RECORDS.clear()


# -- slice 62/63: host-invoked permission-gateway surfaces -----------------
# Flat scalar dicts, content-free, never reachable from
# transcript/handle() text; the frozen three-key wire dict is
# unchanged. Slice 63 adds the Kotlin parity wrappers + real buttons
# in BOTH hosts and the owner memory surfaces below. Approval alone
# still grants nothing: only these owner-invoked surfaces create or
# revoke grants.

def permission_gateway_status() -> dict[str, Any]:
    """Content-free gateway counts (slice 63 flags included).

    `opt_out` is True only for the explicit host opt-out
    (`permission_gateway=False` at configure) - a gateway-less shipped
    path must never be silent. `snapshot_encrypted` reports whether
    the installed snapshot store writes AES-256-GCM envelopes under
    the host-held key.
    """
    base = {
        "installed": False,
        "opt_out": bool(_GATEWAY_OPT_OUT),
        "snapshot_encrypted": bool(_SNAPSHOT_ENCRYPTED),
        "grants": 0,
        "active": 0,
        "revoked": 0,
        "audit_entries": 0,
    }
    gateway = _PERMISSION_GATEWAY
    if gateway is None:
        return dict(base)
    try:
        counts = gateway.counts()
    except Exception:  # noqa: BLE001
        return dict(base)
    return {
        **base,
        "installed": True,
        "grants": int(counts.get("grants", 0)),
        "active": int(counts.get("active", 0)),
        "revoked": int(counts.get("revoked", 0)),
        "audit_entries": int(counts.get("audit_entries", 0)),
    }


def permission_gateway_grants() -> dict[str, Any]:
    """Content-free grant list for the owner's permission screen.

    One line per grant, fields comma-joined, lines semicolon-joined -
    separators cannot occur inside a field: ids pass the gateway's
    `_safe_id` (no comma/semicolon) and the rest are fixed enums.
    Fields: grant_id,subject,subject_kind,resource,resource_id,
    capabilities(+joined),duration,memory_scope,project_id,status,
    expires_at("" when none). No memory text, no file content.
    """
    gateway = _PERMISSION_GATEWAY
    empty = {
        "installed": False,
        "opt_out": bool(_GATEWAY_OPT_OUT),
        "snapshot_encrypted": bool(_SNAPSHOT_ENCRYPTED),
        "grants": 0,
        "grants_text": "",
    }
    if gateway is None:
        return dict(empty)
    try:
        rows = gateway.list_grants()
    except Exception:  # noqa: BLE001
        return dict(empty)
    lines: list[str] = []
    for row in rows:
        expires = row.get("expires_at")
        lines.append(",".join((
            str(row.get("grant_id", "")),
            str(row.get("subject", "")),
            str(row.get("subject_kind", "")),
            str(row.get("resource", "")),
            str(row.get("resource_id", "")),
            "+".join(str(c) for c in row.get("capabilities", ())),
            str(row.get("duration", "")),
            str(row.get("memory_scope", "")),
            str(row.get("project_id", "")),
            str(row.get("status", "")),
            "" if expires is None else str(expires),
        )))
    return {
        **empty,
        "installed": True,
        "grants": len(lines),
        "grants_text": ";".join(lines),
    }


def revoke_permission_grant(grant_id: Any = None, by: Any = None) -> dict[str, Any]:
    """Revoke one gateway grant (owner only, immediate). Content-free."""
    gateway = _PERMISSION_GATEWAY
    gid = grant_id.strip() if isinstance(grant_id, str) else ""
    if gateway is None:
        return {"ok": False, "reason": "no_gateway", "grant_id": gid}
    actor = by.strip() if isinstance(by, str) and by.strip() else _OWNER
    # Slice 63 Patch D: a mirrored project grant revoked here also
    # revokes its ledger counterpart(s), so the next sync/recall
    # fails through the shipped ledger checks immediately.
    mirrored_row: tuple[str, str] | None = None
    try:
        _row = gateway.get_grant(gid)
        if (
            _row is not None
            and getattr(_row, "resource", "") == "memory"
            and getattr(_row, "memory_scope", "") == "project"
        ):
            mirrored_row = (str(_row.subject), str(_row.project_id))
    except Exception:  # noqa: BLE001
        mirrored_row = None
    try:
        ok = bool(gateway.revoke(gid, actor))
    except Exception:  # noqa: BLE001
        ok = False
    if ok and mirrored_row is not None and _NETWORK_LEDGER is not None:
        _subject, _project = mirrored_row
        try:
            for _lg in _NETWORK_LEDGER.grants_for(
                kind="project", resource_id=_project, active_only=True
            ):
                if (
                    getattr(_lg, "grantee", "") == _subject
                    and getattr(_lg, "grantor", "")
                    == getattr(gateway, "owner_id", "")
                ):
                    _NETWORK_LEDGER.revoke(_lg.grant_id, _lg.grantor)
        except Exception:  # noqa: BLE001 - gateway revoke stands regardless
            pass
        for _key, _gid in list(_MIRRORED_GRANTS.items()):
            if _gid == gid:
                del _MIRRORED_GRANTS[_key]
        _mirror_ledger_grants()
    persist_shared_books()
    return {"ok": ok, "reason": "revoked" if ok else "revoke_denied", "grant_id": gid}


def grant_permission_gateway(
    subject: Any = None,
    subject_kind: Any = "peer",
    resource: Any = "file",
    resource_id: Any = "",
    capabilities: Any = ("read",),
    duration: Any = "persistent",
    ttl_seconds: Any = None,
    memory_scope: Any = "",
    project_id: Any = "",
    by: Any = None,
) -> dict[str, Any]:
    """Create one gateway grant (owner only). Content-free result."""
    gateway = _PERMISSION_GATEWAY
    if gateway is None:
        return {"ok": False, "reason": "no_gateway", "grant_id": ""}
    actor = by.strip() if isinstance(by, str) and by.strip() else _OWNER
    if isinstance(capabilities, str):
        caps: Any = (capabilities,)
    elif isinstance(capabilities, (list, tuple)):
        caps = tuple(capabilities)
    else:
        caps = ()
    _bind_gateway_owner()
    try:
        grant_id = gateway.grant(
            actor,
            subject if isinstance(subject, str) else "",
            subject_kind=subject_kind,
            resource=resource,
            resource_id=resource_id if isinstance(resource_id, str) else "",
            capabilities=caps,
            duration=duration,
            ttl_seconds=ttl_seconds,
            memory_scope=memory_scope if isinstance(memory_scope, str) else "",
            project_id=project_id if isinstance(project_id, str) else "",
        )
    except Exception:  # noqa: BLE001
        grant_id = ""
    persist_shared_books()
    gid = grant_id if isinstance(grant_id, str) else ""
    return {
        "ok": bool(gid),
        "reason": "ok" if gid else "grant_denied",
        "grant_id": gid,
    }


# -- slice 63: owner memory surfaces (inspect / delete / export) ------------
# Backed only by the real legacy store API (`recall` / `forget` on the
# configured owner's own entries). There is NO edit API in the store,
# so no edit surface is faked here. Owner-only by construction: the
# actor is always the configured `_OWNER`, never a caller-supplied
# name, and nothing here is reachable from transcript text.


def _owner_memory_entries() -> list[Any] | None:
    memory = _MEMORY
    if memory is None or not hasattr(memory, "recall"):
        return None
    try:
        return list(memory.recall(_OWNER, "", 50))
    except Exception:  # noqa: BLE001
        return None


def memory_inspect() -> dict[str, Any]:
    """Owner's own legacy memory entries as flat display lines."""
    entries = _owner_memory_entries()
    if entries is None:
        return {"ok": False, "reason": "no_memory", "count": 0,
                "entries_text": "", "export_text": ""}
    return {
        "ok": True,
        "reason": "ok",
        "count": len(entries),
        "entries_text": "\n".join(
            f"{e.id}|{e.source}|{e.text}" for e in entries
        ),
        "export_text": "\n".join(e.text for e in entries),
    }


def memory_export_text() -> dict[str, Any]:
    """Owner's own entries as plain text for copy/export by the host."""
    entries = _owner_memory_entries()
    if entries is None:
        return {"ok": False, "reason": "no_memory", "count": 0,
                "entries_text": "", "export_text": ""}
    return {
        "ok": True,
        "reason": "ok",
        "count": len(entries),
        "entries_text": "\n".join(
            f"{e.id}|{e.source}|{e.text}" for e in entries
        ),
        "export_text": "\n".join(e.text for e in entries),
    }


def memory_forget(entry_id: Any = None) -> dict[str, Any]:
    """Delete ONE of the configured owner's own entries by id."""
    if isinstance(entry_id, bool):
        eid = 0
    elif isinstance(entry_id, int):
        eid = entry_id
    elif isinstance(entry_id, str) and entry_id.strip().isdigit():
        eid = int(entry_id.strip())
    else:
        eid = 0
    memory = _MEMORY
    if eid <= 0:
        return {"ok": False, "reason": "bad_entry_id", "entry_id": 0}
    if memory is None or not hasattr(memory, "forget"):
        return {"ok": False, "reason": "no_memory", "entry_id": eid}
    try:
        ok = bool(memory.forget(_OWNER, eid))
    except Exception:  # noqa: BLE001
        ok = False
    return {
        "ok": ok,
        "reason": "forgotten" if ok else "not_forgotten",
        "entry_id": eid,
    }


# -- slice 68: approval detail / session allow / receipt / activity -------
# Host-invoked only, flat scalar dicts, frozen three-key wire unchanged.
# approval_detail peeks the live orchestrator's deferred token without
# consuming it; grant_session_allow_for_token creates only the
# gateway's owner-local session grant for that exact mapped scope and
# is deliberately NOT persisted (a session grant must not resurrect
# after a restart). outcome_receipt returns the last verified receipt
# of the live invocation only. activity_log is metadata-only gateway
# audit lines: kind/resource/capability/allowed/reason - no content.


def approval_detail(token: Any = None) -> dict[str, Any]:
    orch = _CURRENT
    empty = {
        "ok": False, "reason": "no_active_runtime", "token": "",
        "tool": "", "action_title": "", "resource": "", "resource_id": "",
        "capability": "", "memory_scope": "", "memory_destination": "",
        "project_id": "", "purpose": "", "duration": "Once",
        "has_mapping": False, "session_allowed": False,
        "group_count": 0, "routine_read": False, "requires_prompt": True,
    }
    if orch is None or not hasattr(orch, "approval_detail"):
        return dict(empty)
    try:
        detail = orch.approval_detail(token if isinstance(token, str) else "")
        return {**empty, **detail}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return dict(empty)


def grant_session_allow_for_token(token: Any = None) -> dict[str, Any]:
    orch = _CURRENT
    if orch is None or not hasattr(orch, "grant_session_allow_for_token"):
        return {"ok": False, "reason": "no_active_runtime", "grant_id": ""}
    try:
        result = orch.grant_session_allow_for_token(
            token if isinstance(token, str) else ""
        )
        return {
            "ok": bool(result.get("ok")),
            "reason": str(result.get("reason", "")),
            "grant_id": str(result.get("grant_id", "")),
        }
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "grant_denied", "grant_id": ""}


def outcome_receipt() -> dict[str, Any]:
    orch = _CURRENT
    empty = {
        "ok": False, "reason": "no_receipt", "completed_locally": False,
        "tool": "", "resource": "", "resource_id": "", "capability": "",
        "memory_scope": "", "memory_destination": "", "project_id": "",
        "shared_externally": "",
    }
    if orch is None or not hasattr(orch, "last_receipt"):
        return dict(empty)
    try:
        receipt = orch.last_receipt()
    except Exception:  # noqa: BLE001
        return dict(empty)
    if not receipt:
        return dict(empty)
    return {**empty, **receipt, "ok": True, "reason": "ok"}


def activity_log() -> dict[str, Any]:
    """Metadata-only gateway audit lines (newest last, cap 20)."""
    gateway = _PERMISSION_GATEWAY
    if gateway is None and _CURRENT is not None:
        gateway = getattr(_CURRENT, "permission_gateway", None)
    if gateway is None or not hasattr(gateway, "audit_events"):
        return {"ok": False, "reason": "no_gateway", "count": 0,
                "activity_text": ""}
    try:
        events = list(gateway.audit_events())[-20:]
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "no_gateway", "count": 0,
                "activity_text": ""}
    lines = []
    for e in events:
        lines.append(" ".join(str(part) for part in (
            e.get("kind", ""), e.get("resource", ""), e.get("capability", ""),
            "allowed" if e.get("allowed") else "denied",
            e.get("reason_code", ""),
        )).strip())
    return {"ok": True, "reason": "ok", "count": len(lines),
            "activity_text": "\n".join(lines)}


def memory_delete_all() -> dict[str, Any]:
    """Delete ALL of the configured owner's own legacy entries.
    Owner-only by construction (actor is always _OWNER); scoped-store
    entries belonging to the owner are forgotten too where the store
    genuinely supports owner forget. Returns a count only."""
    deleted = 0
    memory = _MEMORY
    entries = _owner_memory_entries()
    if entries is None:
        return {"ok": False, "reason": "no_memory", "count": 0}
    if memory is not None and hasattr(memory, "forget"):
        for entry in entries:
            try:
                if bool(memory.forget(_OWNER, int(entry.id))):
                    deleted += 1
            except Exception:  # noqa: BLE001 - keep deleting the rest
                continue
    scoped = _SCOPED_MEMORY
    if scoped is not None and hasattr(scoped, "recall") and hasattr(scoped, "forget"):
        try:
            for entry in scoped.recall(_OWNER, "", limit=200):
                try:
                    if bool(scoped.forget(_OWNER, int(entry.id), confirmed=True)):
                        deleted += 1
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001 - legacy deletions above stand
            pass
    persist_shared_books()
    return {"ok": True, "reason": "ok", "count": deleted}


# -- slice 70: bounded secure send box (host-invoked only) ----------------
# Flat metadata dicts, never reachable from transcript text, and the
# frozen three-key wire dict is unchanged. There is deliberately NO
# bridge begin surface: only a Python-side active step can create a
# request (by registering a one-shot consumer on the box), so the UI
# shows a secure sheet only while `secure_input_status` reports a
# pending request. Submit hands the value to that consumer exactly
# once inside the box; nothing here stores, echoes, audits with
# content, or puts the value into `_LAST`, a Turn, memory, or any
# peer envelope. Cancel drops the request and calls nothing.


def secure_input_status() -> dict[str, Any]:
    """Content-free secure-box descriptor (slice 70).

    `has_pending` is False unless a real active step registered a
    request; the host must show no secure entry affordance then.
    """
    try:
        status = _SECURE_INPUT_BOX.status_dict()
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {"ok": False, "reason": "failed", "has_pending": False}
    return {"ok": True, "reason": "ok", **status}


def submit_secure_input(request_id: Any, value: Any) -> dict[str, Any]:
    """Apply an entered one-time code to its active step, once.

    Returns ok/reason/request_id only. The value is passed straight
    to the box (which hands it to the registered consumer and drops
    it); it is never stored in this module, in `_LAST`, or in any
    reply dict this function builds.
    """
    try:
        ok, reason, rid = _SECURE_INPUT_BOX.submit(request_id, value)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        ok, reason, rid = False, "failed", ""
    finally:
        value = None
    return {"ok": bool(ok), "reason": reason, "request_id": rid}


def cancel_secure_input(request_id: Any) -> dict[str, Any]:
    """Cancel a pending secure request; its consumer never runs."""
    try:
        ok, reason, rid = _SECURE_INPUT_BOX.cancel(request_id)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        ok, reason, rid = False, "failed", ""
    return {"ok": bool(ok), "reason": reason, "request_id": rid}


def secure_custody_status() -> dict[str, Any]:
    """Slice 104: honest durable-custody state (no secret, no handle).

    Host installs with the Kotlin Keystore bridge registered report
    available only when that backend is Keystore-backed and a strong
    biometric is usable. Host test installs without a bridge report
    available=False / no_secure_custody. Never claims custody it
    does not have.
    """
    try:
        return {"ok": True, "reason": "ok", **_custody_status()}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {"ok": False, "reason": "failed", "available": False,
                "keystore_backed": False}


def secure_input_request_durable_secret(kind: Any, site: Any) -> dict[str, Any]:
    """Slice 105: open the secure sheet for one durable-secret save.

    Kind must be a catalog id (site_bound_service_login / api_key);
    the site is owner-typed and still refused for bank /
    non-Google-mail / tax-social destinations, and with
    no_secure_custody until the host Keystore bridge is registered.
    The consumer is a no-op success: the box stores the value
    through custody put BEFORE the consumer runs. Returns metadata
    only (ok/reason/request_id/has_pending) - never a value.
    """
    def _consumer(value: Any) -> bool:
        return True

    try:
        ok, reason, rid = _SECURE_INPUT_BOX.request_durable_secret(
            kind, site, _consumer)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        ok, reason, rid = False, "failed", ""
    try:
        has_pending = bool(_SECURE_INPUT_BOX.status_dict().get("has_pending"))
    except Exception:  # noqa: BLE001
        has_pending = False
    return {"ok": bool(ok), "reason": reason, "request_id": rid,
            "has_pending": has_pending}


def secure_custody_entries() -> dict[str, Any]:
    """Slice 105: vault metadata rows (handle/kind/site, no ciphertext).

    For the owner's own custody panel. Empty (not an error) when no
    backend is registered. Never returns ciphertext or secret text.
    """
    try:
        rows = _SHIPPED_CUSTODY.list_entries()
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        rows = []
    lines = [
        "%s \u00b7 %s \u00b7 %s" % (r.get("handle", ""), r.get("kind", ""), r.get("site", ""))
        for r in rows
    ]
    return {"ok": True, "reason": "ok", "count": len(rows),
            "entries": rows, "entries_text": "\n".join(lines)}


def secure_custody_retrieve(handle: Any) -> dict[str, Any]:
    """Slice 105: retrieve one vault entry to the owner panel only.

    The Kotlin host calls this ONLY after a fresh biometric prompt
    authenticated the decrypt cipher (KeystoreCustody
    authenticateForDecrypt); without that stash the host decrypt
    refuses and backend.get fails closed to None here. The value
    leaves Python only in this flat reply for the owner's own
    panel - it never enters chat, audit, status or memory.
    """
    backend = _SHIPPED_CUSTODY.backend()
    if backend is None:
        return {"ok": False, "reason": "no_secure_custody", "value": ""}
    try:
        value = backend.get(str(handle or "").strip())
    except Exception:  # noqa: BLE001 - unauthenticated/faulty read fails closed
        value = None
    if not isinstance(value, str) or not value:
        return {"ok": False, "reason": "custody_retrieve_failed", "value": ""}
    return {"ok": True, "reason": "ok", "value": value}


def _pairing_sas_lookup(peer_jumi: Any) -> tuple[str, str, str]:
    """(pairing_id, code, reason) for the local<->peer pairing.

    Slice 100. No pairing book installed is `no_pairing_book`; an
    unknown peer is `pairing_not_found`; a pairing whose secret is
    not derived yet (invite still pending) is `sas_unavailable`.
    The code is returned only to `pairing_sas_display` (the owner
    reading their own code); the request/verified surfaces below
    never return it.
    """
    book = _PAIRING_BOOK
    if book is None:
        return "", "", "no_pairing_book"
    peer = str(peer_jumi or "").strip()
    if not peer:
        return "", "", "pairing_not_found"
    try:
        pairing_id, code = book.sas_code_for_peer(_OWNER, peer)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return "", "", "failed"
    if not pairing_id:
        return "", "", "pairing_not_found"
    if not code:
        return pairing_id, "", "sas_unavailable"
    return pairing_id, code, "ok"


def _pairing_sas_flat(
    ok: bool, reason: str, pairing_id: str = "", code: str = "",
    request_id: str = "",
) -> dict[str, Any]:
    try:
        has_pending = bool(_SECURE_INPUT_BOX.status_dict().get("has_pending"))
    except Exception:  # noqa: BLE001
        has_pending = False
    return {
        "ok": bool(ok),
        "reason": reason,
        "pairing_id": pairing_id,
        "code": code,
        "verified": bool(pairing_id) and pairing_id in _PAIRING_SAS_VERIFIED,
        "has_pending": has_pending,
        "request_id": request_id,
    }


def pairing_sas_display(peer_jumi: Any) -> dict[str, Any]:
    """Slice 100: this Jumi's 6-digit pairing code for display.

    The owner reads this code on one Jumi and types it into the
    other Jumi's secure sheet. Only the code ever leaves the
    pairing book here - never the pairing secret or a nonce.
    """
    pairing_id, code, reason = _pairing_sas_lookup(peer_jumi)
    return _pairing_sas_flat(
        reason == "ok", reason, pairing_id=pairing_id, code=code)


def secure_input_request_pairing_sas(peer_jumi: Any) -> dict[str, Any]:
    """Slice 100: register the pairing-code step behind the sheet.

    This is the first shipped active step that creates a secure
    request, through the fixed `pairing_sas` one-time-code target:
    the catalog supplies every metadata field, so nothing here can
    aim the sheet at a new destination. The consumer compares the
    entered digits (spaces ignored) in constant time and, only on
    a match, remembers this pairing as SAS-verified for the
    session; a wrong code verifies nothing. The expected code
    lives only inside the pending consumer closure (dropped on
    submit/cancel/reset) and is never returned by this function.
    """
    pairing_id, expected, reason = _pairing_sas_lookup(peer_jumi)
    if reason != "ok":
        return _pairing_sas_flat(False, reason, pairing_id=pairing_id)

    def _consumer(value: Any) -> bool:
        digits = "".join(
            ch for ch in str(value or "") if ch.isdigit())
        matched = bool(expected) and hmac.compare_digest(digits, expected)
        if matched:
            _PAIRING_SAS_VERIFIED.add(pairing_id)
        return matched

    try:
        ok, reason, rid = _SECURE_INPUT_BOX.request_one_time_code(
            "pairing_sas", _consumer)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        ok, reason, rid = False, "failed", ""
    return _pairing_sas_flat(
        bool(ok), reason, pairing_id=pairing_id, request_id=rid)


def pairing_sas_verified(peer_jumi: Any) -> dict[str, Any]:
    """Slice 100: was this pairing's code verified via the sheet?"""
    pairing_id, _code, reason = _pairing_sas_lookup(peer_jumi)
    if reason == "no_pairing_book":
        return _pairing_sas_flat(False, reason)
    return _pairing_sas_flat(
        reason == "ok", reason, pairing_id=pairing_id)


def pairing_link_encode(envelope_text: Any) -> dict[str, Any]:
    """Slice 95: wrap one pairing envelope in a jumi://pair link.

    Manual handoff only (QR/copy/file). The link is never labelled
    encrypted: kind=plain_handoff, encrypted=False, e2e=0.
    Slice 101 adds the Kotlin transport caller
    (pairingLinkEncode in both hosts) and the SharedProjectsActivity
    make-link button.
    """
    try:
        link, reason = _encode_pairing_link(envelope_text)
    except Exception:  # noqa: BLE001
        link, reason = None, "failed"
    desc = _link_descriptor(link)
    return {"ok": link is not None, "reason": reason, "link": link or "",
            **desc}


def pairing_link_decode(link: Any) -> dict[str, Any]:
    """Slice 95: extract the envelope text from a jumi://pair link.

    Strict: bad scheme/encoding/envelope fails closed with a fixed
    token. Returns the envelope text only (never a secret).
    Slice 101 adds the Kotlin transport caller
    (pairingLinkDecode in both hosts); the phone UI itself uses
    validate (below), which is strict decode plus envelope checks.
    """
    try:
        envelope_text, reason = _decode_pairing_link(link)
    except Exception:  # noqa: BLE001
        envelope_text, reason = None, "failed"
    return {"ok": envelope_text is not None, "reason": reason,
            "envelope": envelope_text or "", "kind": "plain_handoff",
            "encrypted": False, "e2e": 0}


def pairing_link_validate(link: Any) -> dict[str, Any]:
    """Slice 96: decode AND validate the envelope behind a pairing link.

    Checks the full pairing-envelope shape and, when the installed
    pairing book is present, its HMAC signature. Honest caveat: when
    no pairing book is installed (``_PAIRING_BOOK`` is None, the
    shipped Python-host state) only the envelope shape is checked -
    signature verification must never be claimed then, and the full
    ``verify_envelope`` check remains downstream. Still
    plain_handoff / encrypted=False / e2e=0. Slice 99 adds the
    Kotlin transport caller (pairingLinkValidate in both transports);
    Slice 101 adds the SharedProjectsActivity check-link button,
    which on success fills the envelope field only (Accept/Confirm/
    Import gates unchanged). The envelope crosses back only as this
    flat scalar reply for the owner's own pairing flow. Never raises.
    """
    try:
        envelope_text, reason = _validate_pairing_link(link, _PAIRING_BOOK)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        envelope_text, reason = None, "failed"
    return {"ok": envelope_text is not None, "reason": reason,
            "envelope": envelope_text or "", "kind": "plain_handoff",
            "encrypted": False, "e2e": 0}


def learning_schedule_status() -> dict[str, Any]:
    """Slice 95: bounded learning-schedule design (session_time only).

    No scheduler is shipped; background_daily is recorded as a design
    requiring owner approval and reports background_available=False.
    Slice 102 flattens the design scalars (background_shipped,
    scheduler_shipped, background_requires_owner_approval,
    modes_text, invariants_text) alongside the nested design dict so
    both Kotlin hosts can parse flat scalars only; the nested keys
    are kept unchanged for existing callers/tests.
    """
    try:
        status = _schedule_status()
        design = status.get("background_design") or {}
        if not isinstance(design, dict):
            design = {}
        return {"ok": True, "reason": "ok", **status,
                "background_shipped": bool(design.get("shipped")),
                "scheduler_shipped": bool(design.get("scheduler_shipped")),
                "background_requires_owner_approval": bool(
                    design.get("requires_owner_approval")),
                "modes_text": ",".join(
                    str(m) for m in (status.get("modes") or [])),
                "invariants_text": ",".join(
                    str(v) for v in (status.get("invariants") or []))}
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "failed", "mode": "session_time",
                "background_available": False, "background_approved": False,
                "background_shipped": False, "scheduler_shipped": False,
                "background_requires_owner_approval": True,
                "modes_text": "session_time,background_daily",
                "invariants_text": (
                    "shared_never_silent,personal_never_widened,"
                    "deny_stores_nothing,preview_confirm_only_write_path")}

def learning_schedule_request_mode(mode_text: Any, approved_text: Any) -> dict[str, Any]:
    """Slice 105: owner-tap switch to background_daily (approved only).

    ``approved_text`` must be the string "true" (the Kotlin owner
    button); anything else is unapproved and refuses
    owner_approval_required. Returns the same flat schedule scalars
    as learning_schedule_status so hosts parse one shape. Switching
    mode never writes learning data by itself.
    """
    mode = str(mode_text or "").strip()
    approved = str(approved_text or "").strip().lower() == "true"
    try:
        ok, reason = _SHIPPED_SCHEDULE.request_mode(mode, owner_approved=approved)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        ok, reason = False, "failed"
    base = learning_schedule_status()
    return {**base, "ok": bool(ok) and bool(base.get("ok")), "reason": reason}


def daily_learning_check_due() -> dict[str, Any]:
    """Slice 105: is the approved daily learning check due now?

    Host-invoked only (owner tap / app open). When due, marks today
    checked (once per calendar day, max 1 run/day) and reports
    due=True with the next run time. This NEVER writes learning
    records and never guesses a destination: the existing
    preview/confirm path with an explicit destination stays the
    only write path.
    """
    try:
        due = bool(_SHIPPED_SCHEDULE.due())
        next_run = ""
        if due:
            next_run = _SHIPPED_SCHEDULE.mark_checked()
        status = _schedule_status()
        if not next_run:
            next_run = str(status.get("next_run_at") or "")
        return {"ok": True, "reason": "ok", "due": due,
                "next_run_at": next_run,
                "mode": str(status.get("mode") or "session_time"),
                "background_available": bool(status.get("background_available"))}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {"ok": False, "reason": "failed", "due": False,
                "next_run_at": "", "mode": "session_time",
                "background_available": False}


def configure_relay_endpoint(endpoint: Any, token: Any = "") -> dict[str, Any]:
    """Slice 105: set the owner relay endpoint (https, validated).

    Relay protocol v3: the bearer token rides along from the
    Kotlin host (Keystore-encrypted at rest in the relay prefs,
    loaded at startup and on panel save); it is stored only
    inside the transport and never echoed (status reports
    token_configured only). An empty token stays fail-closed
    against the v3 worker.
    """
    try:
        ok, reason = _RELAY_TRANSPORT.configure(endpoint, str(token or ""))
    except Exception:  # noqa: BLE001
        ok, reason = False, "relay_endpoint_refused"
    return {"ok": bool(ok), "reason": reason, **_RELAY_TRANSPORT.status()}


def relay_status() -> dict[str, Any]:
    """Slice 105/137: honest relay state, send + receive (see RelayTransport.status)."""
    try:
        return {"ok": True, "reason": "ok", **_RELAY_TRANSPORT.status()}
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "failed", "configured": False,
                "endpoint_set": False, "poster_configured": False,
                "envelope": "jumi_e2e_opaque_only"}


def bluetooth_transport_status() -> dict[str, Any]:
    """Honest fail-closed status: Bluetooth transport is not implemented.

    Pairing remains within the existing manual/QR and confined LAN
    surfaces. This function requests no Android permission, discovers no
    hardware, and never implies that a Bluetooth channel is available.
    """
    return {
        "ok": True,
        "reason": "not_implemented",
        "implemented": False,
        "available": False,
        "permission_requested": False,
        "transport": "none",
        "scope": "existing_pairing_only",
        "confined_prepare_available": True,
        "radio_implemented": False,
    }


def bluetooth_confined_prepare(packet_json: Any, pinned_peer_fp: Any) -> dict[str, Any]:
    """Confined preparation ONLY for an already-encrypted opaque packet.

    Validates the pinned peer fingerprint and the opaque E2E envelope
    allowlist, then reports byte length/message id. It requests no
    permission, discovers no hardware, transmits nothing, and never
    claims delivery. The radio transport itself remains unimplemented.
    """
    refused = {
        "ok": False,
        "prepared": False,
        "radio_implemented": False,
        "transport": "none",
    }
    fp = pinned_peer_fp if isinstance(pinned_peer_fp, str) else ""
    if (
        not fp.strip()
        or len(fp) > 128
        or any(ch.isspace() or ord(ch) < 32 or ord(ch) > 126 for ch in fp)
    ):
        return {**refused, "reason": "pinned_peer_required"}
    try:
        from .relay_transport import validate_opaque_envelope

        packet = json.loads(str(packet_json or ""))
        clean = validate_opaque_envelope(packet)
    except Exception:  # noqa: BLE001 - malformed/plaintext input fails closed
        return {**refused, "reason": "envelope_not_opaque"}
    if clean.get("peer_pub_fp") != fp:
        return {**refused, "reason": "pinned_peer_mismatch"}
    return {
        "ok": True,
        "reason": "prepared_not_transmitted",
        "prepared": True,
        "radio_implemented": False,
        "transport": "none",
        "msg_id": clean.get("msg_id"),
        "packet_bytes": len(json.dumps(clean, sort_keys=True).encode("utf-8")),
    }


def relay_send_envelope(packet_json: Any) -> dict[str, Any]:
    """Slice 105: forward one opaque E2E packet via the relay.

    The packet JSON is validated allowlist-only first; any
    plaintext-shaped extra key refuses envelope_not_opaque before
    any network call. Unconfigured relay refuses closed.
    """
    try:
        packet = json.loads(str(packet_json or ""))
    except Exception:  # noqa: BLE001 - malformed JSON fails closed
        return {"ok": False, "reason": "envelope_not_opaque"}
    try:
        ok, reason = _RELAY_TRANSPORT.send_envelope(packet)
    except Exception:  # noqa: BLE001
        ok, reason = False, "relay_send_failed"
    return {"ok": bool(ok), "reason": reason}


def relay_sync(
    sender_jumi: Any, flow_id: Any, pairing_id: Any, project_id: Any,
) -> dict[str, Any]:
    """User-triggered cross-network receive (host panel seam).

    Polls the relay mailbox for one PINNED sender (mailbox key is
    the sender fingerprint, as shipped in ``peer_pub_fp``), decrypts
    each packet through the shipped PeerE2EBook path - pin, ledger
    grants, AAD and replay checks all stay inside the book - and
    acks (deletes) only packets that decrypted. Failures stay
    queued. Runs only when invoked from the owner relay panel,
    the same host-invoked seam as relay_send_envelope: no
    background polling, no silent network sync. Plaintext leaves
    only in this return value (``messages``/``messages_json``);
    nothing here is audited with content. The packet carries only
    ``msg_id``; sender/flow/pairing/project context is supplied by
    the caller exactly as the orchestrator sync path supplies it.
    """
    empty: dict[str, Any] = {
        "received": 0, "decrypted": 0, "acked": 0, "failed": 0,
        "messages": [], "messages_json": "[]",
    }
    if _PEER_E2E_BOOK is None:
        return {"ok": False, "reason": "no_peer_e2e_book", **empty}
    try:
        sender_fp = _PEER_E2E_BOOK.peer_fingerprint(sender_jumi)
    except Exception:  # noqa: BLE001 - unpinned/unreadable key fails closed
        sender_fp = ""
    if not sender_fp:
        return {"ok": False, "reason": "peer_key_missing", **empty}
    try:
        packets, reason = _RELAY_TRANSPORT.poll_envelopes(sender_fp)
    except Exception:  # noqa: BLE001 - transport fault fails closed
        return {"ok": False, "reason": "relay_poll_failed", **empty}
    if reason != "ok":
        return {"ok": False, "reason": reason, **empty}
    messages: list[dict[str, Any]] = []
    decrypted = 0
    acked = 0
    failed = 0
    for packet in packets:
        msg_id = str(packet.get("msg_id") or "")
        try:
            plain, _decrypt_reason = _PEER_E2E_BOOK.decrypt_packet(
                packet,
                sender_jumi=sender_jumi,
                recipient_jumi=_PEER_E2E_BOOK.local_jumi,
                flow_id=flow_id,
                pairing_id=pairing_id,
                msg_id=msg_id,
                project_id=project_id,
            )
        except Exception:  # noqa: BLE001 - any decrypt fault stays queued
            plain = None
        if plain is None:
            failed += 1
            continue
        decrypted += 1
        messages.append({"msg_id": msg_id, "text": plain})
        try:
            ack_ok, _ack_reason = _RELAY_TRANSPORT.ack_envelope(
                sender_fp, msg_id
            )
        except Exception:  # noqa: BLE001 - delivered text still counts
            ack_ok = False
        if ack_ok:
            acked += 1
    result: dict[str, Any] = {
        "ok": failed == 0,
        "reason": "ok" if failed == 0 else "e2e_decrypt_failed",
        "received": len(packets),
        "decrypted": decrypted,
        "acked": acked,
        "failed": failed,
        "messages": messages,
    }
    result["messages_json"] = json.dumps(messages)
    return result


def _group_book() -> Any | None:
    """Slice 139: the group book bound to the live ledger, if any."""
    global _GROUP_BOOK, _GROUP_BOOK_LEDGER
    if _NETWORK_LEDGER is None:
        return None
    if _GROUP_BOOK is None or _GROUP_BOOK_LEDGER is not _NETWORK_LEDGER:
        _GROUP_BOOK = _GroupBook(_NETWORK_LEDGER)
        _GROUP_BOOK_LEDGER = _NETWORK_LEDGER
    return _GROUP_BOOK


def _pinned_peer_ids() -> set[str] | None:
    """Pinned peer ids from the E2E book; None means no book."""
    if _PEER_E2E_BOOK is None:
        return None
    try:
        peers = _PEER_E2E_BOOK.status_dict().get("peers") or []
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return set()
    return {
        entry.get("peer_jumi")
        for entry in peers
        if isinstance(entry, dict) and entry.get("peer_jumi")
    }


def _group_flat(ok: bool, reason: str) -> dict[str, Any]:
    """Slice 139: panel flat shape + group fields (metadata only).

    groups_text lines are project_id<TAB>active_member_count;
    members_text lines are project_id<TAB>member<TAB>status<
    TAB>granted|no_grant. Never entry text, keys or packets
    (packets ride only on the publish reply's packets_json).
    """
    flat = _peer_e2e_panel_flat()
    book = _group_book()
    groups_text = ""
    members_text = ""
    group_count = 0
    member_lines = 0
    if book is not None:
        try:
            groups = book.list_groups(_OWNER)
            group_count = len(groups)
            groups_text = "\n".join(
                "%s\t%d" % (g["project_id"], g["member_count"])
                for g in groups
            )
            lines: list[str] = []
            for g in groups:
                for m in book.members_status(g["project_id"], _OWNER):
                    lines.append(
                        "%s\t%s\t%s\t%s" % (
                            g["project_id"], m["peer_jumi"], m["status"],
                            "granted" if m["granted"] else "no_grant",
                        )
                    )
            members_text = "\n".join(lines)
            member_lines = len(lines)
        except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
            groups_text = ""
            members_text = ""
    flat["ok"] = bool(ok)
    flat["reason"] = str(reason or "failed")
    flat["groups_text"] = groups_text
    flat["group_count"] = group_count
    flat["members_text"] = members_text
    flat["member_count"] = member_lines
    flat["sent_count"] = 0
    flat["failed_count"] = 0
    flat["results_text"] = ""
    flat["packets_json"] = "[]"
    return flat


def group_create(project_id: Any, members_json: Any) -> dict[str, Any]:
    """Slice 139: create a group for PINNED peers only (host-invoked).

    Grants are recorded in the ledger and flushed best-effort via
    persist_shared_books; membership itself stays in the group
    book (RAM) - see group_projects docstring. Never raises.
    """
    book = _group_book()
    if book is None:
        return _group_flat(False, "no_ledger")
    pinned = _pinned_peer_ids()
    if pinned is None:
        return _group_flat(False, "no_peer_e2e_book")
    try:
        members = json.loads(members_json) if isinstance(members_json, str) else None
    except Exception:  # noqa: BLE001 - malformed input fails closed
        members = None
    if not isinstance(members, list):
        return _group_flat(False, "bad_members")
    try:
        ok, reason = book.create(project_id, _OWNER, members, pinned)
    except Exception:  # noqa: BLE001
        return _group_flat(False, "failed")
    if ok:
        persist_shared_books()
    return _group_flat(ok, reason)


def group_list() -> dict[str, Any]:
    """Slice 139: list this owner's groups + member statuses."""
    if _group_book() is None:
        return _group_flat(False, "no_ledger")
    return _group_flat(True, "ok")


def group_add(project_id: Any, peer_jumi: Any) -> dict[str, Any]:
    """Slice 139: add one PINNED peer to a group (owner only)."""
    book = _group_book()
    if book is None:
        return _group_flat(False, "no_ledger")
    pinned = _pinned_peer_ids()
    if pinned is None:
        return _group_flat(False, "no_peer_e2e_book")
    try:
        ok, reason = book.add_member(project_id, _OWNER, peer_jumi, pinned)
    except Exception:  # noqa: BLE001
        return _group_flat(False, "failed")
    if ok:
        persist_shared_books()
    return _group_flat(ok, reason)


def group_remove(project_id: Any, peer_jumi: Any) -> dict[str, Any]:
    """Slice 139: remove a member; owner-made grant revoked.

    The member-made grant to the owner is left to its grantor
    (shipped grantor-only revoke rule); publish excludes the
    removed member immediately. See group_projects docstring.
    """
    book = _group_book()
    if book is None:
        return _group_flat(False, "no_ledger")
    try:
        ok, reason = book.remove_member(project_id, _OWNER, peer_jumi)
    except Exception:  # noqa: BLE001
        return _group_flat(False, "failed")
    if ok:
        persist_shared_books()
    return _group_flat(ok, reason)


def group_publish(project_id: Any, text: Any, flow_id: Any,
                  pairing_id: Any) -> dict[str, Any]:
    """Slice 139: per-recipient E2E fan-out (host-invoked only).

    Each active member gets a SEPARATE encrypt_text packet;
    results are metadata-only and packets_json carries only the
    opaque packets for the existing relay/LAN send paths. The
    shipped can_collaborate gate still applies inside
    encrypt_text, so real-ledger reasons are surfaced verbatim.
    """
    global _GROUP_MSG_SEQ
    book = _group_book()
    if book is None:
        return _group_flat(False, "no_ledger")
    if _PEER_E2E_BOOK is None:
        return _group_flat(False, "no_peer_e2e_book")
    _GROUP_MSG_SEQ += 1
    try:
        result = book.publish(
            project_id, _OWNER, text, _PEER_E2E_BOOK.encrypt_text,
            flow_id=flow_id, pairing_id=pairing_id,
            msg_prefix="g%d" % _GROUP_MSG_SEQ,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _group_flat(False, "failed")
    flat = _group_flat(bool(result.get("ok")), str(result.get("reason") or "failed"))
    flat["sent_count"] = int(result.get("sent") or 0)
    flat["failed_count"] = int(result.get("failed") or 0)
    flat["results_text"] = "\n".join(
        "%s %s %s %s" % (
            entry.get("peer_jumi", ""),
            "ok" if entry.get("ok") else "failed",
            entry.get("reason", ""),
            entry.get("msg_id", ""),
        )
        for entry in (result.get("results") or [])
        if isinstance(entry, dict)
    )
    try:
        flat["packets_json"] = json.dumps(result.get("packets") or [])
    except Exception:  # noqa: BLE001
        flat["packets_json"] = "[]"
    return flat


def phone_invite_status() -> dict[str, Any]:
    """Slice 138: honest invite-surface capabilities (host panel)."""
    return {"ok": True, "reason": "ok", **_invite_capabilities()}


def phone_invite_clean(items_json: Any, query: Any) -> dict[str, Any]:
    """Slice 138: clean/dedupe/search the on-device contact list.

    Host-invoked only after the owner taps Load and grants
    READ_CONTACTS on the Kotlin side. Returns tab-joined
    name/number lines for local rendering; numbers appear only
    in this return value, never in a payload, log or relay.
    """
    try:
        items = json.loads(items_json) if isinstance(items_json, str) else None
    except Exception:  # noqa: BLE001 - malformed input fails closed
        items = None
    if not isinstance(items, list):
        return {
            "ok": False, "reason": "bad_items", "contact_count": 0,
            "contacts_text": "", "contacts_json": "[]",
        }
    rows = _search_contacts(
        _clean_contacts(items), query if isinstance(query, str) else ""
    )
    lines = ["%s\t%s" % (row["name"], row["number"]) for row in rows]
    return {
        "ok": True, "reason": "ok", "contact_count": len(rows),
        "contacts_text": "\n".join(lines),
        "contacts_json": json.dumps(rows),
    }


def phone_invite_share_text(link: Any, name: Any) -> dict[str, Any]:
    """Slice 138: share text for the public-only QR invite link.

    The builder takes no number, so no number can enter the
    shared text. Invalid links fail closed with no text.
    """
    text = _build_invite_share_text(link, name if isinstance(name, str) else "")
    if text is None:
        return {"ok": False, "reason": "bad_invite_link", "share_text": ""}
    return {"ok": True, "reason": "ok", "share_text": text}


def relay_validate_endpoint(endpoint: Any, token: Any = "") -> dict[str, Any]:
    """Slice 108: dry-run relay endpoint validation (configures nothing)."""
    try:
        return {"ok": True, **_validate_relay_config(endpoint, str(token or ""))}
    except Exception:  # noqa: BLE001
        return {"ok": False, "valid": False, "configured": False,
                "reason": "relay_endpoint_refused"}


def configure_search_web(template: Any) -> dict[str, Any]:
    """Slice 108: set the owner search template (validated https)."""
    try:
        ok, reason = _SEARCH_PROVIDER.configure(template)
    except Exception:  # noqa: BLE001
        ok, reason = False, "search_template_refused"
    return {"ok": bool(ok), "reason": reason, **_SEARCH_PROVIDER.status()}


def search_web_status() -> dict[str, Any]:
    """Slice 108: honest search state (template value never echoed)."""
    try:
        return {"ok": True, "reason": "ok", **_SEARCH_PROVIDER.status()}
    except Exception:  # noqa: BLE001
        return {"ok": False, "reason": "failed", "configured": False,
                "template_set": False, "fetcher_injected": False,
                "envelope": "owner_configured_https_template_only"}


def seo_audit_status() -> dict[str, Any]:
    """Owner item #1: honest SEO audit state. Never fetches a page."""
    try:
        if _SEO_AUDITOR is None:
            return {
                "ok": False, "reason": "not_configured", "configured": False,
                "fetcher_injected": False, "audits_run": 0,
                "envelope": "public_https_only_fail_closed",
                "ranking_claims": False,
                "unverifiable_without_provider": list(_SEO_UNVERIFIABLE),
            }
        return {"ok": True, "reason": "ok", "configured": True, **_SEO_AUDITOR.status()}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {
            "ok": False, "reason": "failed", "configured": False,
            "fetcher_injected": False, "audits_run": 0,
            "envelope": "public_https_only_fail_closed",
            "ranking_claims": False,
            "unverifiable_without_provider": list(_SEO_UNVERIFIABLE),
        }


def personal_rules_status() -> dict[str, Any]:
    """Owner item #7: honest Personal Algorithm rules state."""
    try:
        if _PERSONAL_RULES is None:
            return {
                "ok": False, "reason": "not_configured", "configured": False,
                "persisted": False, "load_error": "", "rule_count": 0,
                "enabled_count": 0, "kinds": [],
            }
        return {"ok": True, "reason": "ok", "configured": True, **_PERSONAL_RULES.status()}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {
            "ok": False, "reason": "failed", "configured": False,
            "persisted": False, "load_error": "failed", "rule_count": 0,
            "enabled_count": 0, "kinds": [],
        }


def hardware_bridge_status() -> dict[str, Any]:
    """Owner item #9: honest Local Hardware Bridge state. Never
    discovers, pairs or commands a device from a status read."""
    try:
        if _HARDWARE_BRIDGE is None:
            return {
                "ok": False, "reason": "not_configured", "configured": False,
                "persisted": False, "load_error": "", "transport_configured": False,
                "paired_count": 0, "enabled_count": 0, "commands_allowed": [],
                "envelope": "same_lan_paired_devices_only_fail_closed",
                "real_hardware_verified": False,
            }
        return {"ok": True, "reason": "ok", "configured": True, **_HARDWARE_BRIDGE.status()}
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {
            "ok": False, "reason": "failed", "configured": False,
            "persisted": False, "load_error": "failed", "transport_configured": False,
            "paired_count": 0, "enabled_count": 0, "commands_allowed": [],
            "envelope": "same_lan_paired_devices_only_fail_closed",
            "real_hardware_verified": False,
        }


def skills_plugins_status() -> dict[str, Any]:
    """Owner item #4: declarative plugin library state (fresh gated
    Orchestrator over the live backends; installs/runs nothing)."""
    try:
        orch = Orchestrator(
            provider=_MODEL,
            memory=_MEMORY,
            vault=_VAULT,
            shadow=_shared_shadow(),
            owner=_OWNER,
            scoped_memory=_SCOPED_MEMORY,
            network_ledger=_NETWORK_LEDGER,
            shared_project_flow=_SHARED_FLOW,
            pairing_book=_PAIRING_BOOK,
            peer_e2e_book=_PEER_E2E_BOOK,
            permission_gateway=(False if _GATEWAY_OPT_OUT else _PERMISSION_GATEWAY),
            local_note_writer=_LOCAL_NOTE_WRITER,
            browser_opener=_BROWSER_OPENER,
            local_photo_reader=_LOCAL_PHOTO_READER,
            search_provider=_SEARCH_PROVIDER,
            seo_auditor=_SEO_AUDITOR,
            personal_rule_store=_PERSONAL_RULES,
            hardware_bridge=_HARDWARE_BRIDGE,
            plugin_store_path=_PLUGIN_STORE_PATH,
        )
        return {
            "ok": True, "reason": "ok",
            "configured": _PLUGIN_STORE_PATH is not None,
            **orch.plugins_status(),
        }
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return {
            "ok": False, "reason": "failed",
            "configured": _PLUGIN_STORE_PATH is not None,
            "persisted": False, "load_error": "failed", "load_skipped": 0,
            "installed": 0, "enabled": 0, "pending_confirmation": False,
            "code_loading": False, "envelope": "declarative_manifest_only",
        }


# -- slice 71: bounded manual Import memory (host-invoked only) --------
# Flat scalar dicts, never reachable from transcript text; the frozen
# three-key wire dict is unchanged. Preview parses on-device and
# stores nothing. Approve-once is the only store path and requires
# the owner's explicit tap (confirmed_by_owner=True is set by the
# Kotlin Allow once button handler, never by parsing text). Audit
# stays metadata-only inside ManualImportService.


def _manual_import_fail(reason: str) -> dict[str, Any]:
    return {"ok": False, "reason": reason, "preview_id": "",
            "source_type": "", "format": "", "count": 0,
            "eligible_count": 0, "stored_count": 0, "destination": "",
            "items_text": "", "has_pending": False, "touch_target_dp": 48}


def manual_import_preview(source_type: Any, text: Any, filename: Any = "") -> dict[str, Any]:
    """Parse a user-chosen file/paste into a preview; stores nothing."""
    try:
        result = _MANUAL_IMPORT_SERVICE.preview(source_type, text, filename)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _manual_import_fail("failed")
    return {"ok": bool(result.get("ok")), "reason": result.get("reason", ""),
            "preview_id": result.get("preview_id", ""),
            "source_type": result.get("source_type", ""),
            "format": result.get("format", ""),
            "count": int(result.get("count", 0) or 0),
            "eligible_count": int(result.get("eligible_count", 0) or 0),
            "stored_count": 0, "destination": "",
            "items_text": result.get("items_text", ""),
            "has_pending": bool(result.get("has_pending")),
            "touch_target_dp": 48}


def manual_import_status() -> dict[str, Any]:
    """Content-free pending-preview descriptor (slice 71)."""
    try:
        status = _MANUAL_IMPORT_SERVICE.status_dict()
    except Exception:  # noqa: BLE001
        return _manual_import_fail("failed")
    return {"ok": True, "reason": "ok",
            "preview_id": status.get("preview_id", ""),
            "source_type": status.get("source_type", ""),
            "format": status.get("format", ""),
            "count": int(status.get("count", 0) or 0),
            "eligible_count": int(status.get("eligible_count", 0) or 0),
            "stored_count": 0, "destination": "", "items_text": "",
            "has_pending": bool(status.get("has_pending")),
            "touch_target_dp": 48}


def manual_import_approve_once(
    preview_id: Any,
    destination: Any = "",
    selected_ids_text: Any = "",
    project_id: Any = "",
    shared_with_text: Any = "",
    participants_text: Any = "",
    ttl_seconds: Any = "",
) -> dict[str, Any]:
    """Store the owner-selected preview items once, into one category.

    ``selected_ids_text`` is comma-separated 1-based preview numbers.
    Destination is explicit and never defaults to Shared. This is
    the only store path; it is host-invoked only, from the Kotlin
    Allow once tap, which is what makes confirmed_by_owner True.
    """
    def _split(raw: Any) -> list[str]:
        parts = str(raw or "").replace(";", ",").split(",")
        return [part.strip() for part in parts if part.strip()]

    try:
        selected: list[int] = []
        for part in _split(selected_ids_text):
            selected.append(int(part))
    except Exception:  # noqa: BLE001
        return _manual_import_fail("bad_selection")
    try:
        ttl: Any = int(str(ttl_seconds).strip()) if str(ttl_seconds or "").strip() else None
    except Exception:  # noqa: BLE001
        return _manual_import_fail("bad_temporary_destination")
    try:
        result = _MANUAL_IMPORT_SERVICE.approve_once(
            preview_id, destination, selected,
            project_id=project_id, shared_with=_split(shared_with_text),
            participants=_split(participants_text), ttl_seconds=ttl,
            confirmed_by_owner=True,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _manual_import_fail("failed")
    if result.get("ok"):
        persist_shared_books()
    return {"ok": bool(result.get("ok")), "reason": result.get("reason", ""),
            "preview_id": result.get("preview_id", ""),
            "source_type": result.get("source_type", ""),
            "format": result.get("format", ""),
            "count": int(result.get("stored_count", 0) or 0),
            "eligible_count": 0,
            "stored_count": int(result.get("stored_count", 0) or 0),
            "destination": result.get("destination", ""), "items_text": "",
            "has_pending": False, "touch_target_dp": 48}


def manual_import_deny(preview_id: Any) -> dict[str, Any]:
    """Drop the pending preview; nothing was or will be stored."""
    try:
        _ok, reason, pid = _MANUAL_IMPORT_SERVICE.deny(preview_id)
    except Exception:  # noqa: BLE001
        return _manual_import_fail("failed")
    out = _manual_import_fail(reason)
    out.update({"ok": bool(_ok), "preview_id": pid})
    return out


def manual_import_cancel(preview_id: Any) -> dict[str, Any]:
    """Cancel alias for deny: drops the pending preview, stores nothing."""
    return manual_import_deny(preview_id)


# -- slice 79: multi-agent setup (host-invoked only) ------------------------
# Flat scalar dicts, never reachable from transcript text except the
# routed-specialist *label* handle() adds to a succeeded turn; the
# frozen three-key wire dict is unchanged. Mutations persist via
# persist_shared_books() after success. The bridge installs no
# specialist executor (executor=None): a gateway-allowed check
# returns executor_unavailable honestly. Audit stays metadata-only
# inside AgentRosterService (never names, tasks or instructions);
# the execution descriptor (with its instruction) is never returned
# to Kotlin.


def _agent_roster_flat(
    ok: bool, reason: str, agent: Any = None, routed: Any = None,
    execution: Any = None,
) -> dict[str, Any]:
    try:
        agents = _AGENT_ROSTER.list_agents()
        status = _AGENT_ROSTER.status_dict()
    except Exception:  # noqa: BLE001
        agents, status = [], {}
    agent = agent if isinstance(agent, dict) else {}
    routed = routed if isinstance(routed, dict) else {}
    execution = execution if isinstance(execution, dict) else {}
    lines = []
    for a in agents:
        lines.append(
            f"{a.get('agent_id', '')} {a.get('name', '')} "
            f"({a.get('role', '')}, {a.get('status_label', '')}, "
            f"{a.get('mascot_variant', '')}); tasks: "
            f"{', '.join(a.get('tasks') or [])}"
        )
    try:
        agents_json = json.dumps(agents, ensure_ascii=False, sort_keys=True)
    except Exception:  # noqa: BLE001
        agents_json = "[]"
    return {"ok": bool(ok), "reason": str(reason or ""),
            "agent_id": str(agent.get("agent_id") or routed.get("agent_id")
                            or execution.get("agent_id") or ""),
            "role": str(agent.get("role") or routed.get("role")
                        or execution.get("role") or ""),
            "task": str(routed.get("task") or execution.get("task") or ""),
            "routed": bool(routed.get("routed")),
            "allowed": bool(execution.get("allowed")),
            "executed": bool(execution.get("executed")),
            "executor_wired": bool(status.get("executor_wired")),
            "iteration_budget_max": int(status.get("iteration_budget_max", 0) or 0),
            "iteration_budget_used": int(status.get("iteration_budget_used", 0) or 0),
            "iteration_budget_remaining": int(
                status.get("iteration_budget_remaining", 0) or 0),
            "gate_required": True,
            "count": len(agents),
            "enabled_count": int(status.get("enabled", 0) or 0),
            "disabled_count": int(status.get("disabled", 0) or 0),
            "agents_text": "\n".join(lines), "agents_json": agents_json,
            "touch_target_dp": 48}


def _split_roster_tasks(raw: Any) -> list[str]:
    parts = str(raw or "").replace(";", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


def _roster_truthy(raw: Any) -> bool:
    return str(raw or "").strip().lower() in ("true", "1", "yes", "enabled")


def agent_roster_list() -> dict[str, Any]:
    """List the owner-chosen specialists (slice 79 setup surface)."""
    try:
        return _agent_roster_flat(True, "ok")
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _agent_roster_flat(False, "failed")


def agent_roster_add(
    name: Any, role: Any, mascot_variant: Any, tasks_text: Any,
    instruction: Any = "",
) -> dict[str, Any]:
    """Add a disabled-by-default specialist; enable stays separate."""
    try:
        result = _AGENT_ROSTER.add_agent(
            name, role, mascot_variant, _split_roster_tasks(tasks_text),
            instruction=instruction,
        )
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    if result.get("ok"):
        persist_shared_books()
    return _agent_roster_flat(
        bool(result.get("ok")), result.get("reason", ""), result.get("agent"))


def agent_roster_update(
    agent_id: Any, name: Any = "", role: Any = "", mascot_variant: Any = "",
    tasks_text: Any = "", instruction: Any = None,
) -> dict[str, Any]:
    """Update chosen fields; blank name/role/variant/tasks keep current."""
    try:
        tasks = _split_roster_tasks(tasks_text)
        result = _AGENT_ROSTER.update_agent(
            agent_id,
            name=(name if str(name or "").strip() else None),
            role=(role if str(role or "").strip() else None),
            mascot_variant=(
                mascot_variant if str(mascot_variant or "").strip() else None),
            tasks=(tasks if tasks else None),
            instruction=instruction,
        )
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    if result.get("ok"):
        persist_shared_books()
    return _agent_roster_flat(
        bool(result.get("ok")), result.get("reason", ""), result.get("agent"))


def agent_roster_remove(agent_id: Any) -> dict[str, Any]:
    """Remove one specialist; unknown ids fail closed."""
    try:
        removed = _AGENT_ROSTER.remove_agent(agent_id)
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    if removed:
        persist_shared_books()
    return _agent_roster_flat(bool(removed), "ok" if removed else "agent_not_found")


def agent_roster_set_enabled(
    agent_id: Any, enabled_text: Any, confirmed_text: Any = "",
) -> dict[str, Any]:
    """Enable only with the Kotlin owner's explicit confirm tap.

    ``confirmed_text`` is set by the Enable confirm dialog in
    MainActivity; this bridge never forces it. Disable never needs
    confirmation (service rule, unchanged).
    """
    try:
        result = _AGENT_ROSTER.set_enabled(
            agent_id, _roster_truthy(enabled_text),
            confirmed_by_owner=_roster_truthy(confirmed_text),
        )
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    if result.get("ok"):
        persist_shared_books()
    return _agent_roster_flat(
        bool(result.get("ok")), result.get("reason", ""), result.get("agent"))


def agent_roster_execute(
    agent_id: Any, task: Any, resource: Any = "file",
    capability: Any = "read", resource_id: Any = "",
) -> dict[str, Any]:
    """Gate-check one specialist request; never confirms ownership.

    Always confirmed=False. Slice 94: the host explicitly wires the
    specialist executor, so a gateway-allowed allowlisted task runs
    only through main Jumi's execute_verified path and executed=True
    only on verified success; still-unmapped tasks
    (describe-photo/search-web)
    and book-absent installs honestly return executed=False. The
    descriptor/instruction never crosses to Kotlin.
    """
    try:
        result = _AGENT_ROSTER.request_execution(
            agent_id, task=task, resource=resource or "file",
            capability=capability or "read", resource_id=resource_id or "",
            confirmed=False,
        )
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    return _agent_roster_flat(
        bool(result.get("allowed")), result.get("reason", ""),
        execution=result)


def agent_roster_delegate_chain(
    agent_ids_text: Any, tasks_text: Any, resource: Any = "file",
    capability: Any = "read", resource_id: Any = "",
) -> dict[str, Any]:
    """Bounded sequential delegation (slice 100), host-invoked only.

    ``agent_ids_text``/``tasks_text`` are comma-separated lists of
    equal length (1..4 hops, enforced in the service). Every hop
    re-runs the full request_execution gate with the same
    resource/capability and ``confirmed=False``; the chain stops
    at the first hop that did not execute, and ``executed`` in the
    flat reply is true only when every hop executed verified.
    Instructions and executor results never cross to Kotlin.
    """
    try:
        agent_ids = _split_roster_tasks(agent_ids_text)
        tasks = _split_roster_tasks(tasks_text)
        if not agent_ids or len(agent_ids) != len(tasks):
            return _agent_roster_flat(False, "bad_chain", execution={
                "allowed": False, "executed": False, "reason": "bad_chain",
                "agent_id": "", "role": "", "task": ""})
        result = _AGENT_ROSTER.delegate_chain(
            list(zip(agent_ids, tasks)),
            resource=resource or "file",
            capability=capability or "read",
            resource_id=resource_id or "",
            confirmed=False,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _agent_roster_flat(False, "failed")
    return _agent_roster_flat(
        bool(result.get("allowed")), result.get("reason", ""),
        execution=result)


def agent_roster_reset_iteration_budget() -> dict[str, Any]:
    """Owner act (Slice 99): fresh bounded specialist-iteration budget.

    Host-invoked only from an owner tap, like every other roster
    function here; never reachable from transcript text. Without a
    configured budget this honestly returns ok=False.
    """
    try:
        result = _AGENT_ROSTER.reset_iteration_budget()
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _agent_roster_flat(False, "failed")
    return _agent_roster_flat(
        bool(result.get("ok")), result.get("reason", ""))


def agent_roster_route(text: Any, task: Any = "") -> dict[str, Any]:
    """Route a labelled text/task against the enabled roster only."""
    try:
        routed = _AGENT_ROSTER.route(text, task if str(task or "").strip() else None)
    except Exception:  # noqa: BLE001
        return _agent_roster_flat(False, "failed")
    return _agent_roster_flat(
        bool(routed.get("routed")), routed.get("reason", ""), routed=routed)


# -- slice 110: per-specialist least-privilege scope (owner acts) -----------
# Flat-scalar, never-raising, content-free. A scope can only NARROW the
# default-deny gateway: the roster refuses an out-of-scope or revoked
# specialist BEFORE the gateway and BEFORE any executor. Unknown agent
# ids are refused, never crashed. Host-invoked only from owner taps;
# never reachable from transcript text.


def _scope_flat(ok: bool, reason: str, agent_id: Any = "",
                enforced: bool = True, revoked: bool = False,
                scope: Any = None) -> dict[str, Any]:
    scope = scope if isinstance(scope, dict) else {}
    return {
        "ok": bool(ok),
        "reason": str(reason or ""),
        "agent_id": str(agent_id or ""),
        "scope_enforced": bool(enforced),
        "scope_revoked": bool(revoked),
        "resources": ",".join(str(x) for x in (scope.get("resources") or [])),
        "capabilities": ",".join(str(x) for x in (scope.get("capabilities") or [])),
        "memory_scopes": ",".join(str(x) for x in (scope.get("memory_scopes") or [])),
        "project_id": str(scope.get("project_id") or ""),
        "gate_required": True,
    }


def agent_scope_grant(
    agent_id: Any, resource: Any = "file", action: Any = "read",
) -> dict[str, Any]:
    """Owner grants one specialist a narrow scope (resource + action)."""
    try:
        result = _AGENT_ROSTER.grant_scope(
            agent_id,
            resources=[str(resource or "").strip().lower()],
            capabilities=[str(action or "").strip().lower()],
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _scope_flat(False, "failed", agent_id)
    if result.get("ok"):
        persist_shared_books()
    return _scope_flat(
        bool(result.get("ok")), result.get("reason", ""), agent_id)


def agent_scope_revoke(agent_id: Any) -> dict[str, Any]:
    """Owner revokes a specialist's scope; the next request is denied."""
    try:
        result = _AGENT_ROSTER.revoke_scope(agent_id)
    except Exception:  # noqa: BLE001
        return _scope_flat(False, "failed", agent_id)
    if result.get("ok"):
        persist_shared_books()
    return _scope_flat(
        bool(result.get("ok")), result.get("reason", ""), agent_id,
        revoked=bool(result.get("ok")))


def agent_scope_status(agent_id: Any) -> dict[str, Any]:
    """Content-free scope view for the owner's specialist panel."""
    try:
        result = _AGENT_ROSTER.scope_status(agent_id)
    except Exception:  # noqa: BLE001
        return _scope_flat(False, "failed", agent_id)
    return _scope_flat(
        bool(result.get("enforced")), result.get("reason", ""), agent_id,
        enforced=bool(result.get("enforced")),
        revoked=bool(result.get("revoked")),
        scope=result.get("scope"))


# -- slice 122: multi-agent team (host-invoked owner acts) -------------------
# Flat-scalar, never-raising, content-free replies like every roster
# surface above: instructions, executor results and task text never
# cross to Kotlin. Every sub-task still runs the ONE roster gate
# (typed scope check, default-deny gateway, allowlisted executor,
# postcondition verification); the team adds only bounded
# concurrency, queueing and lifecycle around that gate. Host-invoked
# only from owner taps; never reachable from transcript text.


def _agent_team_flat(ok: bool, reason: str, plan_id: Any = "",
                     task_id: Any = "", task_ids: Any = None,
                     counts: Any = None, count: Any = 0) -> dict[str, Any]:
    counts = counts if isinstance(counts, dict) else {}

    def _n(key: str) -> int:
        try:
            return int(counts.get(key, 0) or 0)
        except (TypeError, ValueError):
            return 0

    try:
        _count = int(count or 0)
    except (TypeError, ValueError):
        _count = 0
    return {
        "ok": bool(ok),
        "reason": str(reason or ""),
        "plan_id": str(plan_id or ""),
        "task_id": str(task_id or ""),
        "task_ids": ",".join(str(x) for x in (task_ids or [])),
        "queued": _n("queued"),
        "running": _n("running"),
        "done": _n("done"),
        "failed": _n("failed"),
        "paused": _n("paused"),
        "cancelled": _n("cancelled"),
        "count": _count,
        "gate_required": True,
    }


def _agent_team_status_counts(plan_id: Any) -> tuple[bool, str, dict[str, Any]]:
    try:
        status = _agent_team().plan_status(plan_id)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return False, "failed", {}
    if not status.get("ok"):
        return False, str(status.get("reason") or "plan_not_found"), {}
    counts = status.get("counts")
    return True, "ok", counts if isinstance(counts, dict) else {}


def agent_team_submit(
    plan_id: Any, agent_ids_text: Any, tasks_text: Any,
    resource: Any = "file", capability: Any = "read",
) -> dict[str, Any]:
    """Create one bounded team plan and start dispatching it.

    ``agent_ids_text``/``tasks_text`` are comma-separated lists of
    equal length (1..8 sub-tasks). One runs at a time
    (sequential-first, matching the roster in-flight limit); the
    rest wait FIFO in the plan queue. Every sub-task re-runs the full roster
    gate with ``confirmed=False`` inside AgentTeamService.
    """
    try:
        agent_ids = _split_roster_tasks(agent_ids_text)
        tasks = _split_roster_tasks(tasks_text)
        if not agent_ids or len(agent_ids) != len(tasks) or len(tasks) > 8:
            return _agent_team_flat(False, "bad_tasks", plan_id)
        specs = [
            {"agent_id": aid, "task": task,
             "resource": str(resource or "file").strip().lower() or "file",
             "capability": str(capability or "read").strip().lower() or "read"}
            for aid, task in zip(agent_ids, tasks)
        ]
        team = _agent_team()
        created = team.create_plan(plan_id, specs)
        if not created.get("ok"):
            return _agent_team_flat(
                False, str(created.get("reason") or "failed"), plan_id)
        team.start_plan(plan_id)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _agent_team_flat(False, "failed", plan_id)
    _ok, _reason, counts = _agent_team_status_counts(plan_id)
    return _agent_team_flat(
        True, "ok", plan_id, task_ids=created.get("task_ids"), counts=counts)


def agent_team_status(plan_id: Any) -> dict[str, Any]:
    """Content-free per-plan counts for the owner's specialist panel."""
    ok, reason, counts = _agent_team_status_counts(plan_id)
    return _agent_team_flat(ok, reason, plan_id, counts=counts)


def _agent_team_nonneg_int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def agent_team_workspace(plan_id: Any) -> dict[str, Any]:
    """Metadata-only workspace projection for the owner's panel.

    New backward-compatible surface (the existing flat status
    contract is unchanged): per-task identity/state/reason tokens
    plus a bounded metadata timeline, rendered as plain text lines.
    Instructions, executor results and task text never cross this
    boundary. UI labels map onto actual seated states only;
    COMPLETED requires executed+verified inside Python, and only a
    running task is marked ACTIVE.
    """
    try:
        proj = _agent_team().workspace_projection(plan_id)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        proj = {"ok": False, "reason": "failed",
                "tasks": [], "counts": {}, "timeline": []}
    if not isinstance(proj, dict) or not proj.get("ok"):
        reason = "plan_not_found"
        if isinstance(proj, dict) and proj.get("reason"):
            reason = str(proj.get("reason"))
        flat = _agent_team_flat(False, reason, plan_id)
        flat["archived"] = 0
        flat["workspace_text"] = ""
        return flat
    counts = proj.get("counts") if isinstance(proj.get("counts"), dict) else {}
    lines = [
        f"Plan {proj.get('plan_id', '')}: total "
        f"{_agent_team_nonneg_int(proj.get('total'))}, verified done "
        f"{_agent_team_nonneg_int(proj.get('verified_done'))}"
    ]
    for row in proj.get("tasks") or []:
        if not isinstance(row, dict):
            continue
        who = row.get("agent_name") or row.get("agent_id") or "?"
        role = row.get("role") or "unknown"
        accent = row.get("accent") or "neutral"
        mark = "ACTIVE " if row.get("active") else ""
        reason = row.get("reason") or "-"
        lines.append(
            f"{mark}{who} ({role}/{accent}) \u00b7 {row.get('task', '')} "
            f"\u00b7 {row.get('ui_label', '')} \u00b7 rev "
            f"{_agent_team_nonneg_int(row.get('revision'))} \u00b7 tries "
            f"{_agent_team_nonneg_int(row.get('attempts'))} \u00b7 {reason}"
        )
    timeline = proj.get("timeline") or []
    if timeline:
        lines.append("Recent activity:")
        for ev in timeline[-10:]:
            if isinstance(ev, dict):
                lines.append(
                    "- " + " ".join(
                        str(ev.get(k) or "") for k in
                        ("action", "outcome", "reason", "agent_id")
                    ).strip()
                )
    flat = _agent_team_flat(True, "ok", plan_id, counts=counts)
    flat["archived"] = _agent_team_nonneg_int(counts.get("archived"))
    flat["workspace_text"] = "\n".join(lines)
    return flat


def agent_team_pause(task_id: Any) -> dict[str, Any]:
    """Pause one queued/running sub-task (owner act)."""
    try:
        result = _agent_team().pause_task(task_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", task_id=task_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), task_id=task_id)


def agent_team_resume(task_id: Any) -> dict[str, Any]:
    """Resume one paused sub-task without re-running finished work."""
    try:
        result = _agent_team().resume_task(task_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", task_id=task_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), task_id=task_id)


def agent_team_cancel(task_id: Any) -> dict[str, Any]:
    """Cancel one sub-task; a cancelled result is never merged."""
    try:
        result = _agent_team().cancel_task(task_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", task_id=task_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), task_id=task_id)


def agent_team_reassign(task_id: Any, new_agent_id: Any) -> dict[str, Any]:
    """Move one sub-task to another enabled, in-scope specialist."""
    try:
        result = _agent_team().reassign_task(task_id, new_agent_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", task_id=task_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), task_id=task_id)


def agent_team_archive(plan_id: Any) -> dict[str, Any]:
    """Archive one finished plan (owner act, reversible)."""
    try:
        result = _agent_team().archive_plan(plan_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", plan_id)
    _ok, _reason, counts = _agent_team_status_counts(plan_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), plan_id,
        counts=counts)


def agent_team_restore(plan_id: Any) -> dict[str, Any]:
    """Restore one archived plan to open."""
    try:
        result = _agent_team().restore_plan(plan_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", plan_id)
    _ok, _reason, counts = _agent_team_status_counts(plan_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), plan_id,
        counts=counts)


def agent_team_merge(plan_id: Any) -> dict[str, Any]:
    """Count only postcondition-verified results for one plan.

    The verified results themselves stay inside Python; only the
    count crosses this boundary, like every other roster surface.
    """
    try:
        result = _agent_team().merge_results(plan_id)
    except Exception:  # noqa: BLE001
        return _agent_team_flat(False, "failed", plan_id)
    _ok, _reason, counts = _agent_team_status_counts(plan_id)
    return _agent_team_flat(
        bool(result.get("ok")), result.get("reason", ""), plan_id,
        counts=counts, count=result.get("count", 0))


# -- slice 81: session-time learning phone wiring (host-invoked only) -------
# Flat scalar dicts, never reachable from transcript text: handle()
# only retains the verified record above. Confirm/consolidate are
# called solely from Kotlin owner taps, which is what makes
# confirmed_by_owner True at the service. The gateway check_memory
# fail-closed preflight, atomic writes/rollback, metadata-only
# audit and Permission Receipt all stay inside DailyLearningService
# (Slice 74); this section only maps its results to flat scalars
# and flushes the host snapshot after a successful store.


def _daily_learning_fail(reason: str) -> dict[str, Any]:
    return {"ok": False, "reason": reason, "preview_id": "",
            "destination": "", "count": len(_LEARNING_LAST_RECORDS),
            "eligible_count": 0, "stored_count": 0, "duplicate_count": 0,
            "skipped_count": 0, "learned_count": 0, "has_pending": False,
            "has_session_consent": False, "trigger": "session_time",
            "items_text": "", "receipt_text": "",
            "retained_count": len(_LEARNING_LAST_RECORDS),
            "gate_required": True, "touch_target_dp": 48}


def _daily_learning_reply(result: dict[str, Any]) -> dict[str, Any]:
    try:
        status = _DAILY_LEARNING.status_dict()
    except Exception:  # noqa: BLE001
        status = {}
    candidates = list(result.get("candidates") or [])
    nested = result.get("preview") if isinstance(
        result.get("preview"), dict) else {}
    if not candidates:
        candidates = list(nested.get("candidates") or [])
    has_pending = bool(result.get("has_pending", nested.get("has_pending")))
    items_text = ""
    if has_pending and candidates:
        items_text = "\n".join(
            "%d. %s" % (i + 1, str(c.get("text", "")))
            for i, c in enumerate(candidates))
    skipped_raw = result.get("skipped_count")
    if skipped_raw is None:
        skipped_raw = sum(int(v) for v in (result.get("skipped") or {}).values())
    receipt = result.get("receipt") if isinstance(
        result.get("receipt"), dict) else {}
    receipt_text = ""
    if receipt:
        receipt_text = "Completed locally. Shared externally: %s." % (
            receipt.get("shared_externally", "Nothing"))
    return {"ok": bool(result.get("ok")),
            "reason": result.get("reason", ""),
            "preview_id": result.get("preview_id", nested.get("preview_id", "")),
            "destination": result.get("destination", ""),
            "count": len(_LEARNING_LAST_RECORDS),
            "eligible_count": int(result.get(
                "eligible_count", len(candidates)) or 0),
            "stored_count": int(result.get("stored_count", 0) or 0),
            "duplicate_count": int(result.get("duplicate_count", 0) or 0),
            "skipped_count": int(skipped_raw or 0),
            "learned_count": int(status.get("learned_count", 0) or 0),
            "has_pending": has_pending,
            "has_session_consent": int(status.get("session_consents", 0) or 0) > 0,
            "trigger": "session_time",
            "items_text": items_text, "receipt_text": receipt_text,
            "retained_count": len(_LEARNING_LAST_RECORDS),
            "gate_required": True, "touch_target_dp": 48}


def _split_people(raw: Any) -> list[str]:
    parts = str(raw or "").replace(";", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


def _learning_ttl(destination: str, ttl_text: Any):
    """(ttl, error). Temporary defaults to 24h in the phone UI."""
    if destination != "temporary":
        return None, ""
    text = str(ttl_text or "").strip()
    if not text:
        return 86400, ""
    try:
        ttl = int(text)
    except Exception:  # noqa: BLE001
        return None, "bad_temporary_destination"
    if ttl > 0:
        return ttl, ""
    return None, "bad_temporary_destination"


def daily_learning_status() -> dict[str, Any]:
    """Content-free learning status: session counts + trigger."""
    try:
        return _daily_learning_reply({"ok": True, "reason": "ok"})
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learning_fail("failed")


def daily_learning_preview_last(
    destination: Any = "", project_id: Any = "",
    shared_with_text: Any = "", participants_text: Any = "",
    ttl_text: Any = "",
) -> dict[str, Any]:
    """Preview retained verified completions; stores nothing."""
    dest = str(destination or "").strip().lower()
    if not _LEARNING_LAST_RECORDS:
        return _daily_learning_fail("no_completed_activity")
    ttl, ttl_error = _learning_ttl(dest, ttl_text)
    if ttl_error:
        return _daily_learning_fail(ttl_error)
    try:
        result = _DAILY_LEARNING.preview(
            list(_LEARNING_LAST_RECORDS), dest,
            project_id=str(project_id or ""),
            shared_with=_split_people(shared_with_text),
            participants=_split_people(participants_text),
            ttl_seconds=ttl,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learning_fail("failed")
    return _daily_learning_reply(result)


def daily_learning_consolidate_last(
    destination: Any = "", project_id: Any = "",
    shared_with_text: Any = "", participants_text: Any = "",
    ttl_text: Any = "",
) -> dict[str, Any]:
    """Session-consent path: exact destination only, else preview."""
    dest = str(destination or "").strip().lower()
    if not _LEARNING_LAST_RECORDS:
        return _daily_learning_fail("no_completed_activity")
    ttl, ttl_error = _learning_ttl(dest, ttl_text)
    if ttl_error:
        return _daily_learning_fail(ttl_error)
    try:
        result = _DAILY_LEARNING.consolidate(
            list(_LEARNING_LAST_RECORDS), dest,
            project_id=str(project_id or ""),
            shared_with=_split_people(shared_with_text),
            participants=_split_people(participants_text),
            ttl_seconds=ttl, confirmed_by_owner=False,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learning_fail("failed")
    reply = _daily_learning_reply(result)
    if reply["ok"] and reply["stored_count"] > 0:
        persist_shared_books()
    return reply


def daily_learning_confirm(preview_id: Any, choice: Any) -> dict[str, Any]:
    """Owner-tap confirm: allow_once / allow_session / deny.

    Host-invoked only from the Kotlin details-panel tap, which is
    what makes confirmed_by_owner True. Deny stores nothing and
    is never widened; the service still gateway-checks writes.
    """
    try:
        result = _DAILY_LEARNING.confirm(
            str(preview_id or ""), str(choice or ""),
            confirmed_by_owner=True,
        )
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learning_fail("failed")
    reply = _daily_learning_reply(result)
    if reply["ok"] and reply["stored_count"] > 0:
        persist_shared_books()
    return reply


def daily_learning_revoke_session() -> dict[str, Any]:
    """End the learning session: pending preview + consents drop."""
    try:
        _DAILY_LEARNING.end_session()
        return _daily_learning_reply({"ok": True, "reason": "ok"})
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learning_fail("failed")


# -- Slice 93: learned-item panel (inspect/list/edit/delete) ----------
# Host-invoked only from owner taps in the details-panel learning
# section; handle()/transcript text can never reach these (the
# chat path only retains a verified record, stores nothing).
# Replies are flat scalars in the slice-81 shape plus entry ids /
# counts. Learned text travels only back to the owner's own panel
# (inspect text + list lines) - never into chat, audit, peer sync
# or any export this section adds (none). Edit/delete act only on
# the owner's own learned rows inside DailyLearningService, which
# keeps the credential-like refusal, exact scope preservation and
# slice-91/93 custody + fingerprint tombstones; audit stays
# metadata-only there. A successful edit/delete flushes the host
# snapshot like confirm does.


def _learned_entry_id_arg(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw >= 0 else None
    if isinstance(raw, str):
        text = raw.strip()
        if text and all(c in "0123456789" for c in text):
            return int(text)
    return None


def _daily_learned_rows() -> list[dict[str, Any]]:
    try:
        return list(_DAILY_LEARNING.list_learned())
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return []


def _daily_learned_reply(ok: bool, reason: str, *, entry_id: int = 0,
                         previous_entry_id: int = 0, destination: str = "",
                         text: str = "", source: str = "",
                         rows=None) -> dict[str, Any]:
    if rows is None:
        rows = _daily_learned_rows() if ok else []
    items_text = "\n".join(
        "%d. [%s] %s" % (int(r.get("id", 0)), str(r.get("scope", "")),
                         str(r.get("text", "")))
        for r in rows
    )
    reply = _daily_learning_reply(
        {"ok": bool(ok), "reason": reason, "destination": destination})
    reply.update({
        "entry_id": int(entry_id or 0),
        "previous_entry_id": int(previous_entry_id or 0),
        "learned_items_count": len(rows),
        "text": text,
        "source": source,
        "items_text": items_text,
    })
    return reply


def daily_learned_list() -> dict[str, Any]:
    """List the owner's learned items for the details panel."""
    try:
        rows = list(_DAILY_LEARNING.list_learned())
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learned_reply(False, "failed")
    return _daily_learned_reply(True, "ok", rows=rows)


def daily_learned_inspect(entry_id: Any) -> dict[str, Any]:
    """Inspect one owned learned item; text returns to the panel only."""
    eid = _learned_entry_id_arg(entry_id)
    if eid is None:
        return _daily_learned_reply(False, "bad_entry_id")
    try:
        entry = _DAILY_LEARNING.inspect_learned(eid)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learned_reply(False, "failed", entry_id=eid)
    if entry is None:
        return _daily_learned_reply(False, "not_found", entry_id=eid)
    return _daily_learned_reply(
        True, "ok", entry_id=eid,
        destination=str(entry.get("scope", "")),
        text=str(entry.get("text", "")), source=str(entry.get("source", "")))


def daily_learned_edit(entry_id: Any, new_text: Any) -> dict[str, Any]:
    """Replace text of one owned learned item; scope never changes.

    No destination argument exists here by design: the service
    preserves the row's exact scope (Personal never widened,
    Shared never silent) and refuses credential-like text storing
    nothing, exactly as consolidation does.
    """
    eid = _learned_entry_id_arg(entry_id)
    if eid is None:
        return _daily_learned_reply(False, "bad_entry_id")
    try:
        result = _DAILY_LEARNING.edit_learned(eid, new_text)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learned_reply(False, "failed", entry_id=eid)
    if not result.get("ok"):
        return _daily_learned_reply(
            False, str(result.get("reason") or "failed"), entry_id=eid,
            destination=str(result.get("destination") or ""))
    persist_shared_books()
    return _daily_learned_reply(
        True, "ok", entry_id=int(result.get("entry_id", 0) or 0),
        previous_entry_id=int(result.get("previous_entry_id", eid) or eid),
        destination=str(result.get("destination") or ""))


def daily_learned_delete(entry_id: Any) -> dict[str, Any]:
    """Delete one owned learned item; custody+tombstone prevent return."""
    eid = _learned_entry_id_arg(entry_id)
    if eid is None:
        return _daily_learned_reply(False, "bad_entry_id")
    try:
        deleted = _DAILY_LEARNING.delete_learned(eid)
    except Exception:  # noqa: BLE001 - boundary never raises into Kotlin
        return _daily_learned_reply(False, "failed", entry_id=eid)
    if not deleted:
        return _daily_learned_reply(False, "not_found", entry_id=eid)
    persist_shared_books()
    return _daily_learned_reply(True, "ok", entry_id=eid)


# -- host wiring: JumiHub / Pocket / Copilot / PhoneControl ----------------
# Real ChatGPT-audited host wiring (feat takeover). Host-invoked flat dicts;
# hub_execute is also reached from handle() for known deterministic intents
# only. Every gate still lives in Python: permission, approval, audit chain.

def _hub_root():
    if _HUB_ROOT:
        return _Path(_HUB_ROOT)
    return _Path.cwd() / ".jumi_hub"


def _ensure_hub():
    global _HUB
    if _HUB is None:
        from .jumi_hub.hub import JumiHub

        _HUB = JumiHub(
            _hub_root(),
            owner_peer_id=str(_OWNER or "local"),
            # Owner items #1/#7: the hub must share the configured
            # bridge instances (same objects, same files) - separate
            # objects over one file would split RAM authority.
            seo_auditor=_SEO_AUDITOR,
            personal_rules_store=_PERSONAL_RULES,
            hardware_bridge=_HARDWARE_BRIDGE,
        )
    return _HUB


def _hub_fail(reason):
    return {"ok": False, "reason": reason}


def _bool_arg(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def _int_arg(value, fallback=0):
    try:
        return int(value)
    except Exception:  # noqa: BLE001
        return fallback


def pocket_inspect(repo_url):
    try:
        card = _ensure_hub().pocket.submit_repo_link(str(repo_url or ""))
        return {
            "ok": True,
            "reason": "",
            "workspace_id": card.workspace_id,
            "source_label": card.source_label,
            "category": card.category,
            "support_level": card.support_level,
            "detected_languages_json": json.dumps(list(card.detected_languages)),
            "detected_dependencies_json": json.dumps(list(card.detected_dependencies)),
            "compatibility_reason": card.compatibility_reason,
            "security_overall_severity": card.security_overall_severity,
            "security_findings_json": json.dumps(list(card.security_findings)),
            "can_run": bool(card.can_run),
            "block_reason": card.block_reason,
            "network_policy": card.network_policy,
            "personal_memory_access": bool(card.personal_memory_access),
            "credentials_access": bool(card.credentials_access),
        }
    except Exception as exc:  # noqa: BLE001 - boundary never raises
        return _hub_fail(type(exc).__name__)


def pocket_approve_run(workspace_id, user_confirmed, allow_dependency_download=False):
    try:
        card = _ensure_hub().pocket.approve_inspection(
            str(workspace_id or ""),
            user_confirmed=_bool_arg(user_confirmed),
            allow_dependency_download=_bool_arg(allow_dependency_download),
        )
        return {
            "ok": True,
            "reason": "",
            "workspace_id": card.workspace_id,
            "can_run": bool(card.can_run),
            "block_reason": card.block_reason,
            "support_level": card.support_level,
            "dependency_download_approved": bool(card.dependency_download_approved),
        }
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_run(workspace_id, command_json="[]"):
    try:
        try:
            raw_cmd = json.loads(str(command_json or "[]"))
        except Exception:  # noqa: BLE001
            raw_cmd = []
        command = tuple(str(c) for c in raw_cmd) if isinstance(raw_cmd, list) else ()
        receipt = _ensure_hub().pocket.run_workspace(str(workspace_id or ""), command)
        return {
            "ok": True,
            "reason": "",
            "workspace_id": receipt.workspace_id,
            "status": receipt.status,
            "exit_code": receipt.exit_code,
            "stdout_log": receipt.stdout_log,
            "stderr_log": receipt.stderr_log,
            "duration_seconds": float(receipt.duration_seconds),
            "killed_by_switch": bool(receipt.killed_by_switch),
            "timed_out": bool(receipt.timed_out),
            "network_allowed": bool(receipt.network_allowed),
        }
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_stop():
    try:
        _ensure_hub().pocket.kill_workspace()
        return {"ok": True, "reason": ""}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_list_files(workspace_id):
    try:
        files = _ensure_hub().pocket.list_files(str(workspace_id or ""))
        return {"ok": True, "reason": "", "files_json": json.dumps(files)}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_read_file(workspace_id, relative_path):
    try:
        content, digest = _ensure_hub().pocket.read_file(
            str(workspace_id or ""), str(relative_path or ""),
        )
        return {"ok": True, "reason": "", "file_content": content, "file_sha256": digest}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_search_files(workspace_id, query):
    try:
        files = _ensure_hub().pocket.search_files(
            str(workspace_id or ""), str(query or ""),
        )
        return {"ok": True, "reason": "", "files_json": json.dumps(files)}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_preview_edit(workspace_id, relative_path, replacement):
    try:
        old_sha, new_sha, diff = _ensure_hub().pocket.preview_edit(
            str(workspace_id or ""), str(relative_path or ""), str(replacement or ""),
        )
        return {
            "ok": True, "reason": "", "file_sha256": old_sha,
            "new_sha256": new_sha, "diff_text": diff,
        }
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def pocket_apply_edit(workspace_id, relative_path, replacement, expected_sha256, user_confirmed):
    try:
        digest = _ensure_hub().pocket.apply_edit(
            str(workspace_id or ""), str(relative_path or ""), str(replacement or ""),
            expected_sha256=str(expected_sha256 or ""),
            user_confirmed=_bool_arg(user_confirmed),
        )
        return {"ok": True, "reason": "", "new_sha256": digest}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def copilot_status():
    try:
        from .copilot_live.live_workspace import build_live_workspace_view

        rows = []
        for ws in _ensure_hub().copilot.list_workspaces():
            live_view = build_live_workspace_view(ws)
            rows.append({
                "workspace_id": ws.workspace_id,
                "title": ws.title,
                "mode": ws.mode.value,
                "status": ws.status.value,
                "control_owner": ws.control_owner.value,
                "current_step": ws.current_step,
                "completed_steps": list(ws.completed_steps),
                "allow_personal_memory": bool(ws.allow_personal_memory),
                "preview_active": bool(ws.shared_screen_preview_active),
                "shared_screen_consent": bool(ws.shared_screen_consent),
                "data_location": "on_device_app_private",
                "file_access_scope": "project_only" if ws.mode.value == "independent_workspace" else "app_private",
                "network_access": "not_used_by_workspace_state",
                "preview_state": live_view["preview_state"],
                "controls": live_view["controls"],
                "agent_activity": live_view["agent_activity"],
                "max_memory_mb": int(getattr(ws, "max_memory_mb", 256)),
                "timeline": [
                    {
                        "step_index": ev.step_index,
                        "label": ev.label,
                        "status": ev.status,
                        "permission_detail": ev.permission_detail,
                        "local_execution": bool(ev.local_execution),
                        "agent": entry["agent"],
                        "preview_blocks": entry["preview_blocks"],
                        "receipt_summary": entry["receipt_summary"],
                    }
                    for ev, entry in zip(ws.timeline, live_view["timeline"])
                ],
            })
        return {"ok": True, "reason": "", "workspaces_json": json.dumps(rows)}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def copilot_create(title, mode, consent=False):
    try:
        from .copilot_live import CopilotMode

        ws = _ensure_hub().copilot.create_workspace(
            title=str(title or "Untitled Workspace"),
            mode=CopilotMode(str(mode or "background")),
            shared_screen_consent=_bool_arg(consent),
        )
        return {"ok": True, "reason": "", "workspace_id": ws.workspace_id,
                "status": ws.status.value, "mode": ws.mode.value,
                "control_owner": ws.control_owner.value}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def copilot_control(workspace_id, action):
    try:
        hub = _ensure_hub()
        wid = str(workspace_id or "")
        act = str(action or "")
        if act == "pause":
            ws = hub.copilot.pause(wid)
        elif act == "resume":
            ws = hub.copilot.resume(wid)
        elif act == "stop":
            ws = hub.copilot.stop(wid)
        elif act == "take_control":
            ws = hub.copilot.take_control(wid)
        elif act == "continue_in_background":
            ws = hub.copilot.continue_in_background(wid)
        else:
            return _hub_fail("unknown_copilot_action")
        return {"ok": True, "reason": "", "workspace_id": ws.workspace_id,
                "status": ws.status.value, "mode": ws.mode.value,
                "control_owner": ws.control_owner.value,
                "current_step": ws.current_step}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def copilot_record_step(workspace_id, label, status, permission_detail):
    try:
        ev = _ensure_hub().copilot.record_step(
            str(workspace_id or ""),
            label=str(label or "Step"),
            status=str(status or "completed"),
            permission_detail=str(permission_detail or "host_receipt"),
            activity_receipt={"source": "android_host"},
        )
        return {"ok": True, "reason": "", "workspace_id": str(workspace_id or ""),
                "status": "recorded", "current_step": ev.label}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_status():
    try:
        hub = _ensure_hub()
        perms = hub.phone.permissions
        rules = []
        try:
            for rule in hub.phone.distraction._rules.values():
                rules.append({
                    "package_name": rule.package_name,
                    "daily_limit_minutes": rule.daily_limit_minutes,
                    "hard_block": bool(rule.hard_block),
                    "enabled": bool(rule.enabled),
                })
        except Exception:  # noqa: BLE001
            rules = []
        return {
            "ok": True,
            "reason": "",
            "accessibility_enabled": bool(perms.accessibility_enabled),
            "usage_access_enabled": bool(perms.usage_access_enabled),
            "overlay_permission_granted": bool(perms.overlay_permission_granted),
            "media_projection_session_consent": bool(perms.media_projection_session_consent),
            "revoked": bool(perms.revoked),
            "rules_json": json.dumps(rules),
        }
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_revoke_all():
    try:
        res = _ensure_hub().master_revoke_all()
        return {"ok": bool(res.get("revoked")), "reason": "",
                "revoked": bool(res.get("revoked")),
                "audit_chain_ok": bool(res.get("audit_chain_ok"))}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_set_rule(package_name, limit_minutes, hard_block=True, enabled=True, label=""):
    try:
        res = _ensure_hub().phone.configure_distraction_rule(
            package_name=str(package_name or ""),
            daily_limit_minutes=_int_arg(limit_minutes),
            hard_block=_bool_arg(hard_block),
            enabled=_bool_arg(enabled),
            label=str(label or ""),
        )
        return {"ok": bool(res.get("configured")), "reason": str(res.get("reason") or ""),
                "configured": bool(res.get("configured"))}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_override(package_name, duration_minutes, reason, user_confirmed):
    try:
        res = _ensure_hub().phone.request_distraction_override(
            package_name=str(package_name or ""),
            duration_minutes=_int_arg(duration_minutes, 10),
            user_reason=str(reason or ""),
            user_confirmed=_bool_arg(user_confirmed),
        )
        return {"ok": bool(res.get("allowed")), "reason": str(res.get("reason") or ""),
                "allowed": bool(res.get("allowed"))}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_update_permissions(accessibility_enabled, usage_access_enabled,
                                     overlay_granted, media_projection_consent):
    try:
        from .phone_control import PermissionState

        _ensure_hub().phone.update_permissions(PermissionState(
            accessibility_enabled=_bool_arg(accessibility_enabled),
            usage_access_enabled=_bool_arg(usage_access_enabled),
            overlay_permission_granted=_bool_arg(overlay_granted),
            media_projection_session_consent=_bool_arg(media_projection_consent),
            revoked=False,
        ))
        return {"ok": True, "reason": ""}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def phone_control_foreground(package_name, is_password_screen=False):
    try:
        res = _ensure_hub().phone.handle_foreground_event(
            package_name=str(package_name or ""),
            is_password_screen=_bool_arg(is_password_screen),
        )
        return {"ok": True, "reason": "", "status": str(res.get("status") or ""),
                "detail": str(res.get("detail") or "")}
    except Exception as exc:  # noqa: BLE001
        return _hub_fail(type(exc).__name__)


def _hub_latest_workspace_id(hub):
    try:
        rows = [w for w in hub.copilot.list_workspaces()
                if w.status.value not in ("cancelled", "stopped_revoked", "completed")]
        return rows[-1].workspace_id if rows else None
    except Exception:  # noqa: BLE001
        return None


def _hub_spoken(result):
    intent = result.intent
    status = result.status
    detail = result.detail or {}
    if intent == "revoke_all":
        return "Shob bondho kore dilam. Phone control revoke, screen context clear, workspace stop."
    if intent == "pocket_inspect_repo":
        if status == "awaiting_user_approval":
            return (f"Repo inspect sesh ({detail.get('category')}/{detail.get('support_level')}, "
                    f"risk {detail.get('security_overall_severity')}). Run korte approval lagbe.")
        return f"Repo inspect blocked: {detail.get('error', status)}"
    if intent == "seo_audit":
        if status == "audited":
            fixes = detail.get("fix_list") or []
            first = fixes[0] if fixes else "Observed signals-e boro kono fix nai."
            return (f"SEO audit sesh ({detail.get('host', '')}, score {detail.get('score', '?')}/100). "
                    f"Prothom fix: {first} Ranking claim kori ni - live provider chara ranking/AI citation verify kora jay na.")
        return f"SEO audit blocked: {detail.get('error', status)}"
    if intent == "set_distraction_rule":
        if status == "configured":
            return f"Limit bosiye dilam: {detail.get('rule', {}).get('package_name', '')} {detail.get('rule', {}).get('daily_limit_minutes', '')} min/day."
        return f"Limit bosano jay ni: {detail.get('reason', status)}"
    if intent == "open_settings_toggle":
        return f"Android Settings khulte hobe nije: {detail.get('target', '')}. Jumi silent-enable kore na."
    if intent == "open_pocket_runtime":
        return "Pocket Runtime khulchi - repo link dao. Kichu fetch ba run kori ni; approval pore lagbe."
    if intent == "open_network_connect":
        _who = str(detail.get("person") or "").strip()
        _label = f"{_who}-r Jumi" if _who else "Jumi Network"
        return f"{_label} connect screen khulchi. Kichu connect kori ni - okhane pairing/permission confirm koro."
    if intent in ("copilot_pause", "copilot_resume", "copilot_take_control", "copilot_continue_bg"):
        return f"Workspace {status} ({intent})."
    if intent == "check_voice_entry":
        return f"Voice entry: {status}."
    return f"{intent}: {status}"


def hub_execute(text, workspace_id=""):
    try:
        hub = _ensure_hub()
        wid = str(workspace_id or "") or _hub_latest_workspace_id(hub)
        result = hub.execute_command(str(text or ""), active_workspace_id=wid)
        return {
            "ok": result.status not in ("blocked", "missing_workspace_id", "unrecognized_command"),
            "reason": "",
            "spoken": _hub_spoken(result),
            "status": result.status,
            "intent": result.intent,
            "workspace_id": result.workspace_id or "",
            "audit_chain_ok": bool(result.audit_chain_ok),
            "detail_json": json.dumps(result.detail, default=str)[:2000],
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": type(exc).__name__, "spoken": "",
                "status": "failed", "intent": "unknown", "workspace_id": "",
                "audit_chain_ok": False, "detail_json": "{}"}


_HUB_VOICE_INTENTS = frozenset({
    "revoke_all", "pocket_inspect_repo", "set_distraction_rule", "seo_audit",
    "open_settings_toggle", "copilot_pause", "copilot_resume",
    "copilot_take_control", "copilot_continue_bg",
    "open_pocket_runtime", "open_network_connect",
})


def _hub_voice_reply(command, locked=False):
    """Known deterministic hub intents only; None falls through to Orchestrator."""
    from .jumi_hub.hub import parse_jumi_command

    parsed = parse_jumi_command(str(command or ""))
    if parsed.intent not in _HUB_VOICE_INTENTS:
        return None
    if locked:
        return {"spoken": "Device locked. Nothing was changed.", "status": "blocked",
                "pending_token": None}
    res = hub_execute(str(command), "")
    status = str(res.get("status") or "")
    if status in ("configured", "audited", "revoked_all", "settings_deep_link",
                  "running", "paused", "user_control", "navigation_opened"):
        wire = Status.SUCCEEDED.value
    elif status == "awaiting_user_approval":
        wire = "blocked"
    else:
        wire = "blocked"
    navigation = ""
    if status == "navigation_opened":
        # Frozen wire key: the destination label only (no activity
        # class, person or detail). The chat host maps the closed
        # set {pocket_runtime, jumi_network} to existing screens.
        try:
            _detail = json.loads(str(res.get("detail_json") or "{}"))
            _dest = str(_detail.get("destination") or "")
            if _dest in ("pocket_runtime", "jumi_network"):
                navigation = _dest
        except Exception:  # noqa: BLE001 - malformed detail navigates nowhere
            navigation = ""
    reply = {"spoken": str(res.get("spoken") or ""), "status": wire,
             "pending_token": None}
    # The "navigation" wire key is present only on a navigation-open:
    # every other hub reply keeps its exact shipped key set.
    if navigation:
        reply["navigation"] = navigation
    return reply


# ---------------------------------------------------------------------------
# Fast local tool-first wiring (pattern-only from Eta GPL-3.0, Pinky
# Apache-2.0, DroidPilot MIT, Freedive MIT, OpenDive MIT; zero copied code).
# ---------------------------------------------------------------------------

_FAST_KILL_SWITCH = _SimpleCommandKillSwitch()
_ACCESSIBILITY_LEASE = _AccessibilityLease()
_FAST_ACTION_DISPATCHER: Any = None
_FAST_ACTION_AUDIT: list[dict[str, str]] = []


def configure_fast_action_dispatcher(dispatcher: Any = None) -> dict[str, Any]:
    """Install a host dispatcher for the small Android intent allowlist."""
    global _FAST_ACTION_DISPATCHER
    if dispatcher is not None and not callable(dispatcher) and not callable(
        getattr(dispatcher, "dispatch", None)
    ):
        return {"ok": False, "reason": "dispatcher_not_callable"}
    _FAST_ACTION_DISPATCHER = (
        dispatcher if dispatcher is None or callable(dispatcher)
        else _AndroidFastActionDispatcher(dispatcher)
    )
    return {"ok": True, "configured": dispatcher is not None}


class _AndroidFastActionDispatcher:
    """JSON-only adapter for the Kotlin host; never forwards private text."""

    def __init__(self, host: Any) -> None:
        self._host = host

    def __call__(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            raw = self._host.dispatch(
                str(action), json.dumps(params, separators=(",", ":"))
            )
            value = json.loads(raw if isinstance(raw, str) else str(raw))
            return value if isinstance(value, dict) else {"ok": False, "reason": "bad_host_reply"}
        except Exception:  # noqa: BLE001 - host bridge errors fail closed
            return {"ok": False, "reason": "host_dispatch_failed"}


def fast_action_audit() -> list[dict[str, str]]:
    """Return bounded, content-free fast-action audit metadata."""
    return [dict(row) for row in _FAST_ACTION_AUDIT]


def _record_fast_action(action: str, status: str, reason: str) -> None:
    _FAST_ACTION_AUDIT.append({
        "action": str(action)[:32],
        "status": str(status)[:32],
        "reason": str(reason)[:64],
    })
    del _FAST_ACTION_AUDIT[:-100]


def fast_action_route(command: Any) -> dict[str, Any]:
    """Inspect how a command would route without executing anything."""
    route = _route_fast_action(str(command or ""), kill_switch=_FAST_KILL_SWITCH)
    return {
        "route": route.route,
        "action": route.action,
        "params": dict(route.params),
        "requires_permission": route.requires_permission,
        "requires_screen": route.requires_screen,
        "reason": route.reason,
        "pattern_source": route.pattern_source,
    }


def fast_action_preview(
    action: Any,
    target: Any = "",
    label: Any = None,
) -> dict[str, Any]:
    """Build a non-executing risk preview (Freedive + Pinky patterns)."""
    preview = _build_action_preview(
        str(action or ""),
        str(target or ""),
        None if label is None else str(label),
    )
    return {
        "action": preview.action,
        "target": preview.target,
        "summary": preview.summary,
        "executed": preview.executed,
        "risk": {
            "risk_class": preview.risk.risk_class,
            "requires_approval": preview.risk.requires_approval,
            "stop_before_pay": preview.risk.stop_before_pay,
            "edits_data": preview.risk.edits_data,
            "reason": preview.risk.reason,
        },
    }


def kill_switch_status() -> dict[str, Any]:
    return _FAST_KILL_SWITCH.status()


def reset_kill_switch() -> dict[str, Any]:
    _FAST_KILL_SWITCH.reset()
    return {"ok": True, "active": _FAST_KILL_SWITCH.is_active}


def accessibility_lease_status() -> dict[str, Any]:
    return _ACCESSIBILITY_LEASE.status()


def acquire_accessibility_lease(
    agent_id: Any,
    reason: Any,
    ttl_s: Any = 120.0,
) -> dict[str, Any]:
    ok, detail = _ACCESSIBILITY_LEASE.acquire(
        str(agent_id or ""),
        str(reason or ""),
        float(ttl_s),
    )
    return {"ok": ok, "reason": detail, "status": _ACCESSIBILITY_LEASE.status()}


def release_accessibility_lease(agent_id: Any = None) -> dict[str, Any]:
    ok = _ACCESSIBILITY_LEASE.release(None if agent_id is None else str(agent_id))
    return {"ok": ok, "status": _ACCESSIBILITY_LEASE.status()}


def compact_ui_tree_snapshot(
    tree: Any,
    max_nodes: Any = 80,
    max_text_len: Any = 80,
) -> dict[str, Any]:
    return _compact_ui_tree(tree, max_nodes=max_nodes, max_text_len=max_text_len)


def verify_fast_postcondition(
    before_compact: Any,
    after_compact: Any,
    expected_text: Any = None,
    expected_package: Any = None,
    actual_package: Any = None,
) -> dict[str, Any]:
    res = _verify_postcondition(
        before_compact,
        after_compact,
        expected_text=expected_text,
        expected_package=expected_package,
        actual_package=actual_package,
    )
    return {
        "status": res.status,
        "ok_claimed": res.ok_claimed,
        "reason": res.reason,
        "changed_nodes": res.changed_nodes,
    }


def _fast_action_permission(action: str) -> tuple[bool, str]:
    """Require the installed default-deny gateway for every host action."""
    gateway = _ensure_bridge_gateway()
    if gateway is None or _GATEWAY_OPT_OUT:
        return False, "permission_gateway_unavailable"
    resource, capability = {
        "notes": ("file", "write"),
        "link": ("browser", "execute"),
        "alarm": ("calendar", "write"),
        "timer": ("calendar", "write"),
        "calendar": ("calendar", "write"),
        "settings": ("browser", "execute"),
    }.get(action, ("", ""))
    if not resource:
        return False, "action_scope_unknown"
    try:
        decision = gateway.check(
            _OWNER, "local", resource, capability,
            resource_id="jumi-notes" if action == "notes" else "",
            confirmed=False,
        )
    except Exception:  # noqa: BLE001 - policy faults fail closed
        return False, "permission_check_failed"
    return bool(getattr(decision, "allowed", False)), str(
        getattr(decision, "reason", "permission_denied")
    )


def _fast_action_reply(command: str, locked: bool = False) -> dict[str, Any] | None:
    """Route allowlisted local tool-first commands before Orchestrator.

    Returns None for non-allowlisted / screen-requiring commands so they fall
    through unchanged to Orchestrator. Never copies third-party code, never
    logs note text/queries/secrets, and never fakes execution when no host
    handler is attached.
    """
    route = _route_fast_action(str(command or ""), kill_switch=_FAST_KILL_SWITCH)
    if route.route == "screen_or_model":
        return None
    if route.route == "stop":
        _ACCESSIBILITY_LEASE.release()
        _record_fast_action("stop_all", "blocked" if locked else "succeeded", "instant_stop")
        if locked:
            return {
                "spoken": "Device locked. Fast actions stopped and nothing else was changed.",
                "status": "blocked",
                "pending_token": None,
            }
        return {
            "spoken": "Stopped. Fast actions are paused until reset.",
            "status": Status.SUCCEEDED.value,
            "pending_token": None,
        }
    if route.route == "blocked":
        if route.reason == "kill_switch_active":
            probe = _route_fast_action(str(command or ""), kill_switch=_SimpleCommandKillSwitch())
            if probe.route == "screen_or_model":
                return None
        _record_fast_action(route.action, "blocked", route.reason)
        return {
            "spoken": f"Blocked: {route.reason}.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    if route.route != "local_tool" or route.action not in _ALLOWLISTED_FAST_ACTIONS:
        return None
    if locked:
        _record_fast_action(route.action, "locked", "device_locked")
        return {
            "spoken": "The phone is locked, so I can't do that right now.",
            "status": Status.LOCKED.value,
            "pending_token": None,
        }
    risk = _classify_action_risk(label=str(command or ""), action=route.action)
    if risk.risk_class == "blocked" or risk.stop_before_pay:
        _record_fast_action(route.action, "blocked", risk.reason)
        return {
            "spoken": f"Blocked: {risk.reason}.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    if route.action == "phone_status":
        ks = _FAST_KILL_SWITCH.status()
        lease = _ACCESSIBILITY_LEASE.status()
        _record_fast_action(route.action, "succeeded", "read_only_status")
        return {
            "spoken": (
                f"Phone status (read-only, unmeasured on device): "
                f"kill_switch={'active' if ks['active'] else 'off'}, "
                f"accessibility_lease={'held' if lease['held'] else 'released'}."
            ),
            "status": Status.SUCCEEDED.value,
            "pending_token": None,
        }
    allowed, permission_reason = _fast_action_permission(route.action)
    if not allowed:
        _record_fast_action(route.action, "blocked", permission_reason)
        return {
            "spoken": "That local action is blocked because its permission check did not pass.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    if route.action == "notes":
        if _LOCAL_NOTE_WRITER is None:
            _record_fast_action(route.action, "blocked", "note_writer_unavailable")
            return {
                "spoken": "Local notes aren't configured on this host yet.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        note_text = str(route.params.get("text") or "").strip()
        if not note_text:
            _record_fast_action(route.action, "blocked", "empty_note")
            return {
                "spoken": "Note text was empty. Nothing was saved.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        digest = hashlib.sha256(note_text.encode("utf-8")).hexdigest()[:8]
        filename = f"quick_note_{digest}.txt"
        try:
            stored = _LOCAL_NOTE_WRITER.write(filename, note_text)
        except Exception:  # noqa: BLE001 - fail closed without leaking note text
            _record_fast_action(route.action, "blocked", "note_write_failed")
            return {
                "spoken": "Couldn't save that local note.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        if not isinstance(stored, str) or not stored:
            _record_fast_action(route.action, "blocked", "note_write_unverified")
            return {
                "spoken": "Couldn't verify that local note was saved.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        _record_fast_action(route.action, "succeeded", "note_verified")
        return {
            "spoken": "Saved your local note.",
            "status": Status.SUCCEEDED.value,
            "pending_token": None,
        }
    if route.action == "link":
        url = str(route.params.get("url") or "")
        if _BROWSER_OPENER is None:
            _record_fast_action(route.action, "blocked", "browser_opener_unavailable")
            return {
                "spoken": "No browser opener is configured on this host yet.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        try:
            opened = _BROWSER_OPENER(url)
        except Exception:  # noqa: BLE001 - fail closed
            _record_fast_action(route.action, "blocked", "browser_open_failed")
            return {
                "spoken": "Couldn't open that link.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        if opened is False:
            _record_fast_action(route.action, "blocked", "browser_open_failed")
            return {
                "spoken": "Couldn't open that link.",
                "status": Status.BLOCKED.value,
                "pending_token": None,
            }
        _record_fast_action(route.action, "succeeded", "https_link_opened")
        return {
            "spoken": "Opened the https link.",
            "status": Status.SUCCEEDED.value,
            "pending_token": None,
        }
    # Host-dispatched Android system intents: alarm, timer, calendar, settings.
    if _FAST_ACTION_DISPATCHER is None:
        _record_fast_action(route.action, "blocked", "dispatcher_unavailable")
        return {
            "spoken": f"No host action dispatcher is configured for {route.action}.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    try:
        res = _FAST_ACTION_DISPATCHER(route.action, dict(route.params))
    except Exception:  # noqa: BLE001 - fail closed
        _record_fast_action(route.action, "blocked", "host_dispatch_failed")
        return {
            "spoken": f"Couldn't run {route.action}.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    if isinstance(res, tuple) and len(res) == 2:
        ok, detail = bool(res[0]), str(res[1])
    elif isinstance(res, dict):
        ok, detail = bool(res.get("ok")), str(res.get("reason") or "")
    else:
        ok, detail = bool(res), ""
    if not ok:
        reason = "host_action_failed"
        _record_fast_action(route.action, "blocked", reason)
        return {
            "spoken": f"Couldn't run {route.action}: {reason}.",
            "status": Status.BLOCKED.value,
            "pending_token": None,
        }
    if detail == "confirmation_ui_opened":
        _record_fast_action(route.action, "succeeded", detail)
        return {
            "spoken": f"Opened Android's {route.action} screen. Review it and confirm there; the change is not complete yet.",
            "status": Status.SUCCEEDED.value,
            "pending_token": None,
        }
    _record_fast_action(route.action, "succeeded", "system_screen_opened")
    return {
        "spoken": f"Opened the Android {route.action} screen.",
        "status": Status.SUCCEEDED.value,
        "pending_token": None,
    }

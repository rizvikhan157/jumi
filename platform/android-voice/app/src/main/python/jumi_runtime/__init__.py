"""Jumi on-device runtime. Not a design document - working code.

S2 layers (the minimal boundary, unchanged):
  security.py       allowlist, approval ledger, verifier, redaction
  tools.py          the allowlisted tool set (no shell, no filesystem, no net)
  model.py          the provider seam + ScriptedModel test double
  agent.py          the runtime loop (model proposes, this layer disposes)
  android_bridge.py Chaquopy entrypoint matching JumiRuntime.kt's callAttr

Architecture layers (this milestone, composed on top):
  contracts.py      the Protocol seams every layer talks through
  voice.py          Bangla / Banglish / English detection + normalisation
  memory.py         working + long-term memory (owner-scoped, redacted)
                    + slice-48 scoped memory (Personal/Project/Shared/Temporary)
  skills.py         reusable skill registry + lifecycle
  tool_registry.py  typed tool registry + platform adapters
  providers.py      model/provider abstraction for Jumi-1
  workflow.py       stateful workflows, checkpointing, recovery
  observability.py  redacted logging and tracing
  platform.py       Windows companion + robotics interfaces
  orchestrator.py   composes all of the above into one turn
  network.py        Jumi Network permission book (slice 48, local policy only)
  router.py         Jumi Router tier labels (slices 49/51: consulted every turn)
  network_flow.py   shared-project state machine (slices 49/51, local books only)
  skill_manifest.py skill manifest/permission gate (slices 50-51: checker
                    wired into the shipped turn path in slice 51)
  shared_books.py   host-supplied shared books + SQLite snapshot seam
                    (slice 52: scoped/ledger/flow survive fresh
                    Orchestrator instances only when a host supplies them)
  pairing.py        signed-envelope pairing/transport book (slice 58:
                    manual QR/file/copy handoff only - no sockets,
                    no relay; replay/expiry fail closed)
  permission_gateway.py enforced default-deny gateway (slice 62:
                    every agent/tool/peer action passes it at execution
                    time; metadata-only local audit, instant revoke)

Security invariant across every layer: the model only proposes. The gate,
approval ledger and verifier all live outside it, and `Verifier` refuses to
bless a tool it has no independent verification path for.
"""

from .agent import AgentRuntime, Reply
from .security import (
    Allowlist,
    ApprovalLedger,
    GatedExecutor,
    Outcome,
    PermissionDenied,
    Status,
    ToolSpec,
    Verifier,
    redact,
)
from .model import JumiModel, Proposal, ScriptedModel, UnconfiguredModel
from .tools import NoteStore, build_registry, describe_tools

# Architecture layers
from .orchestrator import Orchestrator, Turn
from .providers import (
    CallableProvider,
    ProviderInfo,
    ProviderRegistry,
    UnconfiguredProvider,
)
from .memory import (
    LongTermMemory,
    MemoryEntry,
    MemoryScope,
    ScopedMemoryEntry,
    ScopedMemoryStore,
    SqliteLongTermMemory,
    WorkingMemory,
)
from .skills import (
    KNOWN_PERMISSIONS,
    SENSITIVE_PERMISSIONS,
    Skill,
    SkillError,
    SkillRegistry,
)
from .skill_manifest import (
    SkillAuditEvent,
    SkillDecision,
    SkillManifestGate,
    required_permission_for,
)
from .voice import detect_language, normalize, reply_language
from .workflow import InMemoryCheckpoints, Node, WorkflowEngine, WorkflowError, WorkflowState

# Beast layers
from .on_device_llm import OnDeviceLLM, manifest_from_file
from .knowledge_vault import LocalKnowledgeVault
from .shadow_mode import ShadowMode
from .emotion import detect_emotion
from .micro_agents import route as route_micro_agent
from .network import (
    NetworkAuditEvent,
    NetworkGrant,
    NetworkPermissionLedger,
    ResourceKind,
    SharedProject,
)
from .router import JumiRouter, RouteDecision, RouteIntent, route_request
from .network_flow import FlowState, SharedProjectFlow, SharedProjectFlowRun
from .shared_books import (
    SqliteSharedBookStore,
    export_shared_books,
    import_shared_books,
    import_shared_books_with_pairing,
    make_shared_books,
)
from .pairing import (
    ENVELOPE_KINDS,
    PAIR_ACCEPT,
    PAIR_CONFIRM,
    PAIR_INVITE,
    PairingBook,
    PairingRecord,
)
from .permission_gateway import (
    GatewayAuditEvent,
    GatewayDecision,
    GatewayGrant,
    PermissionGateway,
)

__all__ = [
    "Orchestrator",
    "Turn",
    "CallableProvider",
    "ProviderInfo",
    "ProviderRegistry",
    "UnconfiguredProvider",
    "LongTermMemory",
    "SqliteLongTermMemory",
    "MemoryEntry",
    "WorkingMemory",
    "MemoryScope",
    "ScopedMemoryEntry",
    "ScopedMemoryStore",
    "Skill",
    "SkillError",
    "SkillRegistry",
    "KNOWN_PERMISSIONS",
    "SENSITIVE_PERMISSIONS",
    "SkillAuditEvent",
    "SkillDecision",
    "SkillManifestGate",
    "required_permission_for",
    "detect_language",
    "normalize",
    "reply_language",
    "InMemoryCheckpoints",
    "Node",
    "WorkflowEngine",
    "WorkflowError",
    "WorkflowState",
    "AgentRuntime",
    "Reply",
    "Allowlist",
    "ApprovalLedger",
    "GatedExecutor",
    "Outcome",
    "PermissionDenied",
    "Status",
    "ToolSpec",
    "Verifier",
    "redact",
    "JumiModel",
    "Proposal",
    "ScriptedModel",
    "UnconfiguredModel",
    "NoteStore",
    "build_registry",
    "describe_tools",
    "OnDeviceLLM",
    "manifest_from_file",
    "LocalKnowledgeVault",
    "ShadowMode",
    "detect_emotion",
    "route_micro_agent",
    "NetworkAuditEvent",
    "NetworkGrant",
    "NetworkPermissionLedger",
    "ResourceKind",
    "SharedProject",
    "JumiRouter",
    "RouteDecision",
    "RouteIntent",
    "route_request",
    "FlowState",
    "SharedProjectFlow",
    "SharedProjectFlowRun",
    "SqliteSharedBookStore",
    "export_shared_books",
    "import_shared_books",
    "import_shared_books_with_pairing",
    "make_shared_books",
    "ENVELOPE_KINDS",
    "PAIR_ACCEPT",
    "PAIR_CONFIRM",
    "PAIR_INVITE",
    "PairingBook",
    "PairingRecord",
    "GatewayAuditEvent",
    "GatewayDecision",
    "GatewayGrant",
    "PermissionGateway",
]

"""Per-tool confirmation policy (F3), ported onto the architecture branch.

The confirmation requirement used to live on the *skill* definition. A skill
such as ``jumi.notes`` exposes four tools, three of which are read-only, so a
skill-wide flag could only ever be used in two ways: gate every note tool
(including ``note_list``) or gate none. This module moves the decision down to
the individual tool.

Design constraints, all founder-approved:

* Ordinary note creation stays routine and autonomous: it executes directly,
  with no extra confirmation.
* A sensitive or risky write must require explicit confirmation. Today that is
  ``reminder_create`` -- the one shipped write that is not ordinary note
  creation. Read-only tools keep their existing behaviour.
* Anything not explicitly listed here fails **closed** as ``deny``. A future
  destructive, financial, externally visible, privacy-sensitive or irreversible
  tool therefore cannot inherit autonomous permission by being added to a
  skill -- it must be given an explicit entry below, which is a reviewable edit.
* ``risk`` is deliberately *not* consulted. Risk classification describes how
  bad a failure would be; confirmation policy describes whether a human must be
  asked. Coupling them is what would force an unrelated read tool to be gated
  the moment one write in the same skill is raised to ``medium``.
* A policy can only ever make a decision *more* restrictive than the existing
  runtime produced. It is merged with the runtime's own decision using
  "most restrictive wins", so this module cannot grant a permission that the
  runtime, the denial list or the lock state withheld.

The seven read/calculate tools remain ``allow``, exactly as before. Only
``reminder_create`` is raised to ``confirm``, which is the single behavioural
change this module makes to the shipped catalogue.

M5.0 port note
--------------
This module is the reviewed F3 table, carried over unchanged for the eight
shipped tools, plus explicit entries for the three tools the architecture
branch actually registers (``word_count``, ``send_note``, ``forbidden_action``).
Those three entries are chosen to reproduce today's behaviour exactly:

  * ``word_count``       allow  -- safe, no side effect (was ``risky=False``)
  * ``send_note``        confirm -- outward-facing write (was ``risky=True``)
  * ``forbidden_action`` allow  -- the *body* refuses unconditionally, so the
                                   call still ends REFUSED, never SUCCEEDED.
                                   Marking it ``deny`` here would change the
                                   reported status from REFUSED to BLOCKED and
                                   would be a behaviour change, not a port.

Task scope
----------
``requires_task_scope`` is enforced by the gate, not merely declared: a tool
carrying the flag is floored to ``confirm`` whenever the trusted caller did not
supply a scope. See ``GatedExecutor.execute`` in ``security.py``. What this
does NOT prove is that a supplied scope corresponds to a real user-authorized
task -- this branch has no task lifecycle. That residual gap is documented in
the M5 report rather than papered over.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

# Decision vocabulary. Ordered from least to most restrictive so that merging
# two decisions is a max() over the rank.
ALLOW = "allow"
CONFIRM = "confirm"
DENY = "deny"

_RANK: Mapping[str, int] = MappingProxyType({ALLOW: 0, CONFIRM: 1, DENY: 2})

# Risk categories. "routine" is the only one that may be autonomous today.
ROUTINE = "routine"
DESTRUCTIVE = "destructive"
FINANCIAL = "financial"
EXTERNAL = "external"
PRIVACY = "privacy"
IRREVERSIBLE = "irreversible"
UNKNOWN = "unknown"

_CATEGORIES = frozenset({
    ROUTINE, DESTRUCTIVE, FINANCIAL, EXTERNAL, PRIVACY, IRREVERSIBLE, UNKNOWN,
})

#: The skill registry names tools with the M0 plan-schema vocabulary while the
#: runtime uses its own shorter verbs. Policies are keyed on the *runtime*
#: vocabulary because that is the string the enforcement point sees; this map
#: lets a caller look a policy up by either spelling.
_REGISTRY_TO_RUNTIME: Mapping[str, str] = MappingProxyType({
    "calculator": "calculate",
    "note_create": "create_note",
    "note_read": "read_note",
    "note_list": "list_notes",
    "note_search": "search_notes",
    "reminder_create": "reminder_create",
    "file_list": "file_list",
    "file_read": "file_read",
})


@dataclass(frozen=True, slots=True)
class ToolPolicy:
    """One tool's confirmation decision and why it holds."""

    tool: str
    decision: str
    category: str
    reason: str
    # True when the tool may act autonomously only inside a task the user
    # explicitly authorized. Enforced by the gate: a call carrying no trusted
    # task scope is floored to ``confirm`` and can never be allowed.
    requires_task_scope: bool = False

    def __post_init__(self) -> None:
        if self.decision not in _RANK:
            raise ValueError("policy decision must be allow, confirm, or deny")
        if self.category not in _CATEGORIES:
            raise ValueError("policy category is not a known category")
        # A non-routine category may never be autonomous. This is the rule that
        # stops a dangerous tool from inheriting an allow merely by registering.
        if self.category != ROUTINE and self.decision == ALLOW:
            raise ValueError("only routine tools may be autonomous")


#: The eight shipped tools, named in the runtime vocabulary, carried over from
#: the reviewed F3 table without a single value changed. Kept explicit rather
#: than derived from the skill registry so that registering a new tool cannot
#: silently gain an autonomous entry.
_SHIPPED_POLICIES = (
    ToolPolicy("calculate", ALLOW, ROUTINE,
               "Pure local arithmetic with an independently verified result; no side effect."),
    ToolPolicy("create_note", ALLOW, ROUTINE,
               "Writes one note inside Jumi's private local store.",
               requires_task_scope=True),
    ToolPolicy("read_note", ALLOW, ROUTINE, "Reads one note from the local store."),
    ToolPolicy("list_notes", ALLOW, ROUTINE, "Lists the local store; no state change."),
    ToolPolicy("search_notes", ALLOW, ROUTINE, "Searches the local store; no state change."),
    ToolPolicy("file_list", ALLOW, ROUTINE, "Lists one bounded local workspace directory."),
    ToolPolicy("file_read", ALLOW, ROUTINE, "Reads one bounded local text file; no writes."),
    # Founder-approved policy: ordinary note creation is direct, but a reminder
    # is a durable commitment the user expects to be asked about. It is the one
    # shipped write that is not "ordinary note creation", so it is the one that
    # requires explicit confirmation. Category stays ``routine`` because the
    # module deliberately keeps risk classification separate from confirmation
    # policy: a reminder is low-risk, yet still a write the user should approve.
    ToolPolicy("reminder_create", CONFIRM, ROUTINE,
               "Stores one durable reminder record locally; the user must approve it."),
)

#: The three tools the architecture branch registers. Each entry reproduces the
#: behaviour the gate already produced from the ``risky`` flag, so the port is
#: a no-op for every shipped call path.
_ARCHITECTURE_POLICIES = (
    ToolPolicy("word_count", ALLOW, ROUTINE,
               "Pure local text measurement with an independently verified result."),
    ToolPolicy("send_note", CONFIRM, ROUTINE,
               "Outward-facing write to the user's notes list; the user must approve it."),
    # The body raises PermissionDenied unconditionally, so the call ends REFUSED
    # whatever the policy says. ``allow`` here preserves that exact status; a
    # ``deny`` entry would silently reclassify it as BLOCKED.
    ToolPolicy("forbidden_action", ALLOW, ROUTINE,
               "Permanently disabled action; the tool body refuses unconditionally."),
    # Slice 105 confined note tools + validated link opener. The write
    # was registered in Slice 103 without a policy row (latent gate
    # bug); it now confirms like send_note. Reads/list are routine
    # confined reads. The opener is external and must confirm.
    ToolPolicy("local_file_note_write", CONFIRM, ROUTINE,
               "Writes one note into the host-confined notes folder; the user must approve it."),
    ToolPolicy("local_file_note_read", ALLOW, ROUTINE,
               "Reads one note from the host-confined notes folder; no writes."),
    ToolPolicy("local_file_note_list", ALLOW, ROUTINE,
               "Lists filenames in the host-confined notes folder; no writes."),
    # Slice 106 confined photo metadata: routine reads over the
    # same confinement discipline, metadata only. The broad
    # media library stays out entirely (no tool, no policy row).
    ToolPolicy("local_file_note_search", ALLOW, ROUTINE,
               "Searches filenames in the host-confined notes folder by content match; names only, no writes."),
    ToolPolicy("local_photo_search", ALLOW, ROUTINE,
               "Filters filenames in the host-confined photos folder; names only, no writes."),
    ToolPolicy("local_photo_list", ALLOW, ROUTINE,
               "Lists filenames in the host-confined photos folder; no writes."),
    ToolPolicy("local_photo_info", ALLOW, ROUTINE,
               "Reads metadata only for one photo in the host-confined photos folder; no writes."),
    ToolPolicy("browser_open_url", CONFIRM, EXTERNAL,
               "Opens one validated public https link externally; the user must approve it."),
    # Slice 108 owner-configured search: external and confirm-gated
    # like the opener, and registered only when the owner configured
    # a validated https template (no template, no tool, no network).
    ToolPolicy("browser_search_web", CONFIRM, EXTERNAL,
               "Searches the web through the owner-configured provider; the user must approve it."),
    # Owner item #1: SEO audit fetches one validated public https
    # page externally; the user approves before any fetch happens.
    ToolPolicy("seo_audit_url", CONFIRM, EXTERNAL,
               "Fetches and audits one validated public https page; the user must approve it."),
    # Owner item #7: writing the user's own rules is a local write
    # the user must approve (routine category, confirm decision);
    # listing/evaluating them is a read of their own store.
    ToolPolicy("personal_rule_set_app_limit", CONFIRM, ROUTINE,
               "Writes one app-limit rule into the user's own rules store; the user must approve it."),
    ToolPolicy("personal_rule_remove", CONFIRM, ROUTINE,
               "Removes one of the user's own rules; the user must approve it."),
    ToolPolicy("personal_rule_list", ALLOW, ROUTINE,
               "Lists the user's own rules; no state change."),
    ToolPolicy("personal_rule_evaluate", ALLOW, ROUTINE,
               "Evaluates the user's own rules for one app; no state change."),
    # Owner item #9: Local Hardware Bridge. Discovery/command/state
    # touch a LAN device externally, so the user approves each one;
    # pairing/unpairing writes the paired-device registry, also
    # approval-gated. Listing the registry is a local read.
    ToolPolicy("hardware_device_discover", CONFIRM, EXTERNAL,
               "Discovers smart devices on the owner's own Wi-Fi; the user must approve it."),
    ToolPolicy("hardware_device_pair", CONFIRM, ROUTINE,
               "Pairs one discovered LAN device for control; the user must approve it."),
    ToolPolicy("hardware_device_unpair", CONFIRM, ROUTINE,
               "Stops pairing one LAN device; the user must approve it."),
    ToolPolicy("hardware_device_list", ALLOW, ROUTINE,
               "Lists the user's paired hardware devices; no state change."),
    ToolPolicy("hardware_device_state", CONFIRM, EXTERNAL,
               "Reads state from one paired LAN device; the user must approve it."),
    ToolPolicy("hardware_device_command", CONFIRM, EXTERNAL,
               "Sends one allowlisted command to a paired LAN device; verified by re-reading its state; the user must approve it."),
)

_BUILTIN_POLICIES = _SHIPPED_POLICIES + _ARCHITECTURE_POLICIES

#: Fail-closed default. Absence from the table is a denial, never an allowance.
UNKNOWN_POLICY = ToolPolicy(
    UNKNOWN, DENY, UNKNOWN,
    "Tool has no declared confirmation policy; denied until one is added.",
)


class ToolPolicyTable:
    """Immutable tool -> policy lookup that fails closed on an unknown tool."""

    def __init__(self, policies=()):
        table: dict[str, ToolPolicy] = {}
        for policy in policies:
            if not isinstance(policy, ToolPolicy):
                raise TypeError("policy table accepts only ToolPolicy instances")
            if policy.tool in table:
                raise ValueError(f"duplicate tool policy: {policy.tool}")
            table[policy.tool] = policy
        self._table: Mapping[str, ToolPolicy] = MappingProxyType(table)

    @classmethod
    def builtin(cls) -> "ToolPolicyTable":
        return cls(_BUILTIN_POLICIES)

    @staticmethod
    def canonical(tool: str) -> str:
        """Normalize either vocabulary to the runtime spelling."""
        if not isinstance(tool, str):
            return ""
        return _REGISTRY_TO_RUNTIME.get(tool, tool)

    def get(self, tool: str) -> ToolPolicy:
        """Return the policy for ``tool``, or the fail-closed default."""
        return self._table.get(self.canonical(tool), UNKNOWN_POLICY)

    def is_declared(self, tool: str) -> bool:
        return self.canonical(tool) in self._table

    @property
    def tool_names(self) -> frozenset[str]:
        return frozenset(self._table)

    def as_dicts(self) -> tuple[dict[str, object], ...]:
        return tuple(
            {
                "tool": self._table[name].tool,
                "decision": self._table[name].decision,
                "category": self._table[name].category,
                "requires_task_scope": self._table[name].requires_task_scope,
                "reason": self._table[name].reason,
            }
            for name in sorted(self._table)
        )


def most_restrictive(first: str, second: str) -> str:
    """Merge two decisions; the more restrictive one wins.

    An unrecognised decision string is treated as ``deny`` so a malformed value
    can never widen a permission.
    """
    left = _RANK.get(first, _RANK[DENY])
    right = _RANK.get(second, _RANK[DENY])
    target = max(left, right)
    for name, rank in _RANK.items():
        if rank == target:
            return name
    return DENY

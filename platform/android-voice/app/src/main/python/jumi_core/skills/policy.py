"""Per-tool confirmation policy (F3).

The confirmation requirement used to live on the *skill* definition. A skill
such as ``Jumi.notes`` exposes four tools, three of which are read-only, so a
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
    # explicitly authorized. Enforced by the runtime: a plan carrying no
    # trusted task scope is floored to ``confirm`` and can never be allowed.
    # The scope is minted by trusted runtime/voice-bridge code, never read from
    # a model candidate, and is bound into the plan digest.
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


#: The eight tools registered today, named in the runtime vocabulary, all
#: routine. Kept explicit rather than derived from the skill registry so that
#: registering a new tool cannot silently gain an autonomous entry.
_BUILTIN_POLICIES = (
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

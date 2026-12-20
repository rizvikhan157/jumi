"""Skill manifest / permission gate (beast slice 50) - checker only.

OpenClaw-style skills, adapted to Jumi's lock rule "Permission Before
Action": a skill may never exceed its visible manifest. The manifest
itself is data on the skill (`skills.py`: tool list + declared
`permissions`, e.g. `calendar.read`, `project_folder.write`). This
module is the checker over that data plus the existing per-tool policy
table (`policy.py`): it decides whether one proposed call, made in a
named skill's name, stays inside the manifest and inside policy.

Honest bounds, stated in code rather than implied:

  * This gate executes nothing and grants nothing beyond its merged
    decision. The shipped `GatedExecutor` downstream still enforces
    allowlist, approval ledger, task scope and verification - merging
    here uses `most_restrictive`, so the manifest layer can only ever
    make a decision more restrictive than policy produced, never less.
    Orchestrator/Android-bridge wiring of this checker into the shipped
    turn path is a later slice (slice 50 does not rewire it).
  * A skill's declared permissions must be exactly the union of what
    its declared tools require (`_REQUIRED_PERMISSION` below). Missing
    a needed permission, or declaring an extra (over-privileged)
    permission its tools do not need, fails closed.
  * Contacts, photos, precise location and private files are denied by
    default. Registration already refuses those declarations
    (`skills.py`); this gate additionally denies any sensitive
    permission that is required or requested at decision time, and
    denies a tool with no declared permission mapping at all. A future
    slice may allow such access only with a tool and an explicit policy
    entry together.
  * Unknown skill, disabled skill, unlisted tool, unmapped tool,
    missing/over-privileged manifest and policy deny all fail closed.
  * Every decision appends a content-free audit record: skill and tool
    names (identifier-shaped only), the required permission, the merged
    decision and a short reason code. Call arguments, note text and any
    other payload never enter this module.

Pattern source: Copilot's OpenClaw-style skill layer (concept only, no
code copied, no package added - stdlib only, on the existing
`skills.py` registry and `policy.py` table).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Callable

from .policy import ALLOW, DENY, ToolPolicyTable, most_restrictive
from .skills import SENSITIVE_PERMISSIONS, SkillRegistry

_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")

#: Canonical (runtime-spelling) tool -> the one data permission it
#: needs, or None for a pure tool that touches no data store. This is
#: the reviewable table a new tool must join before any skill using it
#: can pass; an unmapped tool fails closed as `unmapped_tool`.
#: Registry-spelling names (note_create, calculator, ...) reach the
#: same rows through the policy table's canonical() mapping.
_REQUIRED_PERMISSION: dict[str, str | None] = {
    "word_count": None,
    "calculate": None,
    "send_note": "notes.write",
    "create_note": "notes.write",
    "read_note": "notes.read",
    "list_notes": "notes.read",
    "search_notes": "notes.read",
    "reminder_create": "notes.write",
    "file_list": "project_folder.read",
    "file_read": "project_folder.read",
    "local_file_note_write": "notes.write",
    "local_file_note_read": "notes.read",
    "local_file_note_list": "notes.read",
    "browser_open_url": "browser.open",
    # Slice 108: same bounded browser permission; the tool exists
    # only with an owner-configured validated https template.
    "browser_search_web": "browser.open",
    # Slice 106: confined-folder metadata only. The broad
    # library permission "photos.read" stays sensitive/denied.
    "local_photo_list": "confined_photos.read",
    "local_photo_info": "confined_photos.read",
    "forbidden_action": None,
    # Owner item #1: the SEO auditor fetches one validated public
    # https page - the same bounded class as browser.open.
    "seo_audit_url": "browser.open",
    # Owner item #7: the user's own rules store, split read/write so
    # a manifest can never silently gain write access.
    "personal_rule_set_app_limit": "personal_rules.write",
    "personal_rule_remove": "personal_rules.write",
    "personal_rule_list": "personal_rules.read",
    "personal_rule_evaluate": "personal_rules.read",
    # Owner item #9: paired LAN devices only, split read/write so a
    # manifest can never silently gain control over a device.
    "hardware_device_discover": "hardware.write",
    "hardware_device_pair": "hardware.write",
    "hardware_device_unpair": "hardware.write",
    "hardware_device_command": "hardware.write",
    "hardware_device_state": "hardware.read",
    "hardware_device_list": "hardware.read",
}


def _clean_id(value: Any) -> str:
    """Identifier-shaped audit field, or "": anything else is dropped
    so a malformed name can never smuggle payload text into the audit.
    """
    if not isinstance(value, str):
        return ""
    clean = value.strip()
    return clean if _ID_RE.match(clean) else ""


def required_permission_for(
    tool: Any, policy_table: ToolPolicyTable | None = None
) -> tuple[bool, str | None]:
    """(mapped, permission) for one tool name, in either vocabulary.

    mapped=False means the tool has no row in the table above and must
    fail closed; mapped=True with permission=None is a pure tool.
    """
    table = policy_table or ToolPolicyTable.builtin()
    canonical = table.canonical(tool) if isinstance(tool, str) else ""
    if canonical not in _REQUIRED_PERMISSION:
        return False, None
    return True, _REQUIRED_PERMISSION[canonical]


def _required_union(
    tools: tuple[str, ...], table: ToolPolicyTable
) -> tuple[tuple[str, ...], bool]:
    """Union of permissions the declared tools need, in tool order.

    The second element is False when any declared tool is unmapped -
    the manifest then cannot be validated as exact.
    """
    out: list[str] = []
    complete = True
    for tool in tools:
        mapped, perm = required_permission_for(tool, table)
        if not mapped:
            complete = False
        elif perm is not None and perm not in out:
            out.append(perm)
    return tuple(out), complete


@dataclass(frozen=True)
class SkillDecision:
    """One manifest/policy decision. Never an execution, never a grant."""

    skill_name: str
    tool: str
    permission: str = ""
    declared_permissions: tuple[str, ...] = ()
    decision: str = DENY
    reason_code: str = "unknown_skill"
    at: float = 0.0

    @property
    def allowed(self) -> bool:
        return self.decision == ALLOW

    def as_dict(self) -> dict[str, Any]:
        return {
            "skill": self.skill_name,
            "tool": self.tool,
            "permission": self.permission,
            "declared_permissions": list(self.declared_permissions),
            "decision": self.decision,
            "allowed": self.allowed,
            "reason": self.reason_code,
            "at": self.at,
        }


@dataclass(frozen=True)
class SkillAuditEvent:
    """One content-free audit record. Names and codes only."""

    seq: int
    kind: str = "skill_decision"
    skill_name: str = ""
    tool: str = ""
    permission: str = ""
    decision: str = DENY
    reason_code: str = ""
    at: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "skill": self.skill_name,
            "tool": self.tool,
            "permission": self.permission,
            "decision": self.decision,
            "reason": self.reason_code,
            "at": self.at,
        }


class SkillManifestGate:
    """Checks proposed calls against skill manifests and policy.

    `registry` is the existing `SkillRegistry`; `policy_table` defaults
    to the builtin per-tool table. Unknown or undeclared anything
    fails closed. Decisions never execute and never widen policy.
    """

    def __init__(
        self,
        registry: SkillRegistry,
        policy_table: ToolPolicyTable | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._registry = registry
        self._table = policy_table or ToolPolicyTable.builtin()
        self._clock = clock or time.time
        self._audit: list[SkillAuditEvent] = []

    # -- visible manifest --------------------------------------------------

    def manifest_for(self, skill_name: Any) -> dict[str, Any] | None:
        """The exact declared needs of one skill, or None if unknown.

        `required_permissions` is what the declared tools need;
        declared and required differ exactly when the gate would deny
        the skill (missing or over-privileged manifest).
        """
        skill = self._registry.get(skill_name) if isinstance(skill_name, str) else None
        if skill is None:
            return None
        required, complete = _required_union(skill.tools, self._table)
        return {
            "skill": skill.name,
            "version": skill.version,
            "enabled": skill.enabled,
            "tools": list(skill.tools),
            "permissions": list(skill.permissions),
            "required_permissions": list(required) if complete else None,
            "sensitive_denied_by_default": sorted(SENSITIVE_PERMISSIONS),
        }

    # -- decision ----------------------------------------------------------

    def decide(
        self,
        skill_name: Any,
        tool: Any,
        permission: Any = None,
    ) -> SkillDecision:
        """Decide one proposed call. Fail-closed, auditable, pure."""
        now = float(self._clock())
        skill = self._registry.get(skill_name) if isinstance(skill_name, str) else None
        clean_tool = _clean_id(tool)
        canonical = self._table.canonical(tool) if isinstance(tool, str) else ""

        def finish(
            decision: str,
            reason: str,
            required: str | None = None,
            declared: tuple[str, ...] = (),
        ) -> SkillDecision:
            perm_field = required or ""
            event = SkillAuditEvent(
                seq=len(self._audit) + 1,
                skill_name=_clean_id(skill_name),
                tool=clean_tool,
                permission=perm_field,
                decision=decision,
                reason_code=reason,
                at=now,
            )
            self._audit.append(event)
            return SkillDecision(
                skill_name=event.skill_name,
                tool=clean_tool,
                permission=perm_field,
                declared_permissions=tuple(declared),
                decision=decision,
                reason_code=reason,
                at=now,
            )

        if skill is None:
            return finish(DENY, "unknown_skill")
        declared = tuple(skill.permissions)
        if not skill.enabled:
            return finish(DENY, "skill_disabled", declared=declared)
        declared_tools = {self._table.canonical(t) for t in skill.tools}
        if not canonical or canonical not in declared_tools:
            return finish(DENY, "tool_not_in_manifest", declared=declared)

        mapped, required = required_permission_for(tool, self._table)
        if not mapped:
            return finish(DENY, "unmapped_tool", declared=declared)
        if required is not None and required in SENSITIVE_PERMISSIONS:
            return finish(DENY, "sensitive_permission", required, declared)

        if permission is not None:
            requested = permission.strip() if isinstance(permission, str) else ""
            if requested in SENSITIVE_PERMISSIONS:
                return finish(DENY, "sensitive_permission", required, declared)
            if requested != (required or ""):
                return finish(DENY, "exceeds_manifest", required, declared)

        required_union, complete = _required_union(skill.tools, self._table)
        if not complete:
            return finish(DENY, "unmapped_tool", required, declared)
        if required is not None and required not in declared:
            return finish(DENY, "missing_permission", required, declared)
        if set(declared) - set(required_union):
            return finish(DENY, "over_privileged_manifest", required, declared)
        if set(required_union) - set(declared):
            return finish(DENY, "missing_permission", required, declared)

        policy = self._table.get(canonical)
        decision = most_restrictive(policy.decision, ALLOW)
        if decision == DENY:
            return finish(DENY, "policy_deny", required, declared)
        reason = "ok" if decision == ALLOW else "confirm_required"
        return finish(decision, reason, required, declared)

    def audit_events(self) -> tuple[SkillAuditEvent, ...]:
        return tuple(self._audit)

    def has_transport_surface(self) -> bool:
        return False

"""Slice 98: per-specialist least-privilege scope, revoke and memory isolation.

Owner order (Slice 98): make multi-agent execution real inside Jumi's
existing permission model, not just UI. A specialist is defined by the
owner (name, mascot, tasks, scope); specialist-originated work must go
through the SAME flow as main Jumi:

    typed plan -> Permission Checker -> allowlisted execution
    -> postcondition verification -> log

with ``executed=True`` only on verified success.

What this module adds, and what it deliberately does NOT add:

  * ``SpecialistScope`` - the least-privilege grant the owner gives one
    specialist: which resources it may touch, which capabilities it may
    use, which memory scopes it may read/write, and which project it is
    bound to. It is a NARROWING record only. It can never widen the
    default-deny gateway: every request still goes to
    ``PermissionGateway.check`` as the local owner, and a scope that
    does not cover the request is refused BEFORE the gateway is even
    consulted (``out_of_scope``), so a scope can only ever remove
    reach, never add it.
  * ``SpecialistScopeRegistry`` - holds one scope per agent id, with
    instant ``revoke``. A revoked specialist is denied on the next
    request with ``specialist_revoked``; revoke is not a flag the
    caller can clear by re-requesting, it must be re-granted by the
    owner (``grant``), which is the same explicit-owner act as
    ``set_enabled``.
  * ``SpecialistMemoryView`` - per-specialist memory isolation. A
    specialist reads and writes ONLY under its own scope key, so two
    specialists never see each other's entries even when both are
    enabled and both are allowed by the gateway. Isolation is enforced
    here by construction (the scope key is derived from the agent id
    and the owner, never supplied by the caller), not by convention.

Honest bounds, stated in code rather than implied:

  * This module executes nothing. It has no tool handler, no shell, no
    socket, no filesystem and no network surface. It is a policy record
    plus a view over the existing scoped memory store.
  * It does not replace ``AgentRosterService``; the roster consults it.
    With no scope registered for an agent, the roster keeps its
    pre-Slice-98 behaviour (gateway-only), so nothing that worked
    before is broken by this file.
  * ``photo``/``browser`` resources are NOT in the default scope
    vocabulary: a scope can only name resources the gateway already
    knows. The confined file tools ride ``file``/``folder`` and the
    Slice 106 confined photo-find metadata tools ride the same
    resources; describe-photo/search-web stay ``tool_unmapped``.
    No new tool surface is created here.
  * No device/Pixel/two-phone claim is made or implied.

Pattern sources (Slice 98 audit, see docs/OPEN_SOURCE_REUSE_AUDIT.md):
the least-privilege-scope-per-agent and per-agent-memory-namespace
shapes were read from the OpenClaw / Hermes / LangGraph / OpenManus
audits and adapted as patterns. No upstream code is copied into this
file; it is original Jumi-native stdlib code in the existing style.
"""

from __future__ import annotations

from typing import Any

# Resources a specialist scope may name. This is a SUBSET of the
# gateway's RESOURCES: microphone and contacts have no grant pathway
# at all, so they are not offerable here either.
SCOPE_RESOURCES = ("file", "folder", "memory", "project", "calendar")

# Capabilities a specialist scope may name (subset of the gateway's).
SCOPE_CAPABILITIES = ("read", "write", "execute", "share", "delete")

# Memory scopes a specialist may be given. Personal is deliberately
# absent: a specialist is not the owner, and the gateway already
# blocks peer/project subjects from personal memory. A specialist
# therefore works in its own isolated namespace (see
# SpecialistMemoryView), never in the owner's personal pool.
SCOPE_MEMORY_SCOPES = ("project", "shared", "temporary")

# The default scope for a newly added specialist: the narrowest thing
# that still lets the shipped allowlisted tasks run. No write, no
# delete, no share, no project binding.
DEFAULT_SCOPE: dict[str, Any] = {
    "resources": ("file",),
    "capabilities": ("read",),
    "memory_scopes": (),
    "project_id": "",
}

_MAX_SCOPE_ITEMS = 8


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _clean_tuple(values: Any, allowed: tuple[str, ...]) -> tuple[str, ...] | None:
    """Validate a scope list against a closed vocabulary.

    Returns None (refuse the whole scope) on anything malformed, so a
    hand-built scope can never smuggle an unknown resource or
    capability past the gateway's own vocabulary.
    """
    if values is None:
        return ()
    if not isinstance(values, (list, tuple, set, frozenset)):
        return None
    items = [_clean(v).lower() for v in values]
    if any(not v for v in items) or len(set(items)) != len(items):
        return None
    if len(items) > _MAX_SCOPE_ITEMS:
        return None
    if any(v not in allowed for v in items):
        return None
    return tuple(items)


class SpecialistScope:
    """One specialist's least-privilege grant. Narrowing only."""

    def __init__(
        self,
        agent_id: str,
        *,
        resources: Any = None,
        capabilities: Any = None,
        memory_scopes: Any = None,
        project_id: Any = "",
    ) -> None:
        self.agent_id = _clean(agent_id)
        res = _clean_tuple(resources, SCOPE_RESOURCES)
        caps = _clean_tuple(capabilities, SCOPE_CAPABILITIES)
        scopes = _clean_tuple(memory_scopes, SCOPE_MEMORY_SCOPES)
        self._valid = (
            bool(self.agent_id) and res is not None
            and caps is not None and scopes is not None
        )
        self.resources = res or ()
        self.capabilities = caps or ()
        self.memory_scopes = scopes or ()
        self.project_id = _clean(project_id)

    @property
    def valid(self) -> bool:
        return self._valid

    def covers(
        self, *, resource: str, capability: str, memory_scope: str = "",
        project_id: str = "",
    ) -> tuple[bool, str]:
        """(covered, honest_reason) for one request against this scope.

        A scope with no memory_scopes may not touch memory at all; a
        scope bound to a project may not act outside it. Every refusal
        is a fixed token, never caller text.
        """
        if not self._valid:
            return False, "scope_invalid"
        if resource not in self.resources:
            return False, "out_of_scope_resource"
        if capability not in self.capabilities:
            return False, "out_of_scope_capability"
        if resource == "memory":
            if not memory_scope:
                return False, "out_of_scope_memory_scope"
            if memory_scope not in self.memory_scopes:
                return False, "out_of_scope_memory_scope"
        if self.project_id and project_id and project_id != self.project_id:
            return False, "out_of_scope_project"
        if self.project_id and not project_id and resource in ("project", "memory"):
            return False, "out_of_scope_project"
        return True, "in_scope"

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "resources": list(self.resources),
            "capabilities": list(self.capabilities),
            "memory_scopes": list(self.memory_scopes),
            "project_id": self.project_id,
            "valid": self._valid,
        }


class SpecialistScopeRegistry:
    """One scope per agent id, with instant owner-driven revoke."""

    def __init__(self) -> None:
        self._scopes: dict[str, SpecialistScope] = {}
        self._revoked: set[str] = set()

    def grant(
        self, agent_id: Any, *, resources: Any = None,
        capabilities: Any = None, memory_scopes: Any = None,
        project_id: Any = "",
    ) -> tuple[bool, str]:
        """Owner grants (or re-grants) a scope. Clears a prior revoke."""
        aid = _clean(agent_id)
        if not aid:
            return False, "bad_agent"
        scope = SpecialistScope(
            aid, resources=resources, capabilities=capabilities,
            memory_scopes=memory_scopes, project_id=project_id,
        )
        if not scope.valid:
            return False, "bad_scope"
        self._scopes[aid] = scope
        self._revoked.discard(aid)
        return True, "ok"

    def revoke(self, agent_id: Any) -> bool:
        """Instant revoke. The scope record is dropped, not flagged."""
        aid = _clean(agent_id)
        if not aid:
            return False
        self._scopes.pop(aid, None)
        self._revoked.add(aid)
        return True

    def is_revoked(self, agent_id: Any) -> bool:
        return _clean(agent_id) in self._revoked

    def scope_for(self, agent_id: Any) -> SpecialistScope | None:
        return self._scopes.get(_clean(agent_id))

    def check(
        self, agent_id: Any, *, resource: str, capability: str,
        memory_scope: str = "", project_id: str = "",
    ) -> tuple[bool, str]:
        """(allowed, reason). Revoked beats everything; no scope = no opinion.

        ``no_scope`` is returned when the owner never granted a scope,
        so the caller can keep its pre-Slice-98 gateway-only behaviour
        instead of silently denying work that used to run.
        """
        aid = _clean(agent_id)
        if aid in self._revoked:
            return False, "specialist_revoked"
        scope = self._scopes.get(aid)
        if scope is None:
            return True, "no_scope"
        return scope.covers(
            resource=resource, capability=capability,
            memory_scope=memory_scope, project_id=project_id,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "scopes": {k: v.as_dict() for k, v in self._scopes.items()},
            "revoked": sorted(self._revoked),
        }


class SpecialistMemoryView:
    """Per-specialist memory isolation over the existing scoped store.

    The namespace key is derived from the agent id and the owner, so a
    caller cannot choose it and two specialists can never collide. The
    view writes and reads ONLY under that key; it never touches the
    owner's personal pool and never widens a scope.
    """

    def __init__(self, store: Any, owner: str, agent_id: str) -> None:
        self._store = store
        self._owner = _clean(owner) or "local"
        self._agent_id = _clean(agent_id)

    @property
    def namespace(self) -> str:
        return f"specialist:{self._agent_id}"

    def remember(self, text: Any, *, now: float | None = None) -> int:
        """Write one entry into this specialist's own namespace.

        Uses the store's PROJECT scope with the namespace as the
        project id and the owner as the sole participant: that is the
        one scope the store allows to carry a project id, and it is
        what makes the namespace a real isolation boundary rather than
        a label. Returns -1 fail-closed when the store is absent, the
        agent id is empty, or the store refuses (bad scope, over cap,
        gateway denial).
        """
        if self._store is None or not self._agent_id:
            return -1
        try:
            return self._store.remember(
                self._owner,
                text,
                "project",
                project_id=self.namespace,
                participants=(self._owner,),
                source="specialist",
                now=now,
            )
        except Exception:  # noqa: BLE001 - fault fails closed
            return -1

    def recall(self, query: Any = "", *, limit: int = 20,
               now: float | None = None) -> list[Any]:
        """Read ONLY this specialist's namespace. Never another's."""
        if self._store is None or not self._agent_id:
            return []
        try:
            rows = self._store.recall(
                self._owner, query, limit=limit,
                project_id=self.namespace, now=now,
            )
        except Exception:  # noqa: BLE001 - fault fails closed
            return []
        return [r for r in rows if getattr(r, "project_id", "") == self.namespace]

    def forget(self, entry_id: Any, *, now: float | None = None) -> bool:
        """Delete one entry, but only one inside this namespace."""
        if self._store is None or not self._agent_id:
            return False
        try:
            entry = self._store.entry_by_id(entry_id)
        except Exception:  # noqa: BLE001 - fault fails closed
            return False
        if entry is None or getattr(entry, "project_id", "") != self.namespace:
            return False
        try:
            return bool(self._store.forget(
                self._owner, entry_id, now=now, confirmed=True))
        except Exception:  # noqa: BLE001 - fault fails closed
            return False


__all__ = [
    "DEFAULT_SCOPE",
    "SCOPE_CAPABILITIES",
    "SCOPE_MEMORY_SCOPES",
    "SCOPE_RESOURCES",
    "SpecialistMemoryView",
    "SpecialistScope",
    "SpecialistScopeRegistry",
]

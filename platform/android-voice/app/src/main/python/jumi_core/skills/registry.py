"""Static, immutable metadata for Jumi's built-in skills.

This registry is descriptive/policy metadata only. It never imports code from
user files, model output, packages, or network locations.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping


_SKILL_ID = re.compile(r"^[a-z][a-z0-9]*(?:\.[a-z][a-z0-9_]*)+$")
_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{1,63}$")


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    skill_id: str
    version: str
    name: str
    description: str
    tools: tuple[str, ...]
    permission_scope: str
    risk: str = "low"
    local_only: bool = True
    read_only: bool = True
    requires_confirmation: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.skill_id, str) or not _SKILL_ID.fullmatch(self.skill_id):
            raise ValueError("skill_id must be a namespaced lowercase identifier")
        if not isinstance(self.version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", self.version):
            raise ValueError("skill version must use semantic version form")
        for field_name in ("name", "description", "permission_scope"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise ValueError(f"{field_name} must be a non-empty bounded string")
        if type(self.tools) is not tuple or not self.tools:
            raise ValueError("tools must be a non-empty tuple")
        if any(not isinstance(tool, str) or not _TOOL_NAME.fullmatch(tool) for tool in self.tools):
            raise ValueError("tools must contain valid tool names")
        if len(set(self.tools)) != len(self.tools):
            raise ValueError("tools must contain unique valid tool names")
        if not isinstance(self.risk, str) or self.risk not in {"low", "medium", "high"}:
            raise ValueError("risk must be low, medium, or high")
        if type(self.local_only) is not bool or type(self.read_only) is not bool:
            raise ValueError("local_only and read_only must be booleans")
        if type(self.requires_confirmation) is not bool:
            raise ValueError("requires_confirmation must be a boolean")
        if self.risk != "low" and not self.requires_confirmation:
            raise ValueError("medium- and high-risk skills must require explicit confirmation")
        if not self.local_only:
            raise ValueError("this milestone accepts local-only built-in skills")

    def as_dict(self) -> dict[str, object]:
        return {
            "skill_id": self.skill_id,
            "version": self.version,
            "name": self.name,
            "description": self.description,
            "tools": list(self.tools),
            "permission_scope": self.permission_scope,
            "risk": self.risk,
            "local_only": self.local_only,
            "read_only": self.read_only,
            "requires_confirmation": self.requires_confirmation,
        }


class SkillRegistry:
    """Immutable lookup table for explicitly compiled-in skill definitions."""

    def __init__(self, definitions: Iterable[SkillDefinition]):
        by_id: dict[str, SkillDefinition] = {}
        by_tool: dict[str, SkillDefinition] = {}
        for definition in definitions:
            if not isinstance(definition, SkillDefinition):
                raise TypeError("registry accepts only SkillDefinition instances")
            if definition.skill_id in by_id:
                raise ValueError(f"duplicate skill id: {definition.skill_id}")
            by_id[definition.skill_id] = definition
            for tool in definition.tools:
                if tool in by_tool:
                    raise ValueError(f"tool is already registered: {tool}")
                by_tool[tool] = definition
        self._by_id: Mapping[str, SkillDefinition] = MappingProxyType(by_id)
        self._by_tool: Mapping[str, SkillDefinition] = MappingProxyType(by_tool)

    @classmethod
    def builtins(cls) -> "SkillRegistry":
        return cls((
            SkillDefinition(
                skill_id="jumi.calculator", version="1.0.0", name="Calculator",
                description="Evaluate bounded arithmetic expressions with independent result verification.",
                tools=("calculator",), permission_scope="calculation.evaluate",
            ),
            SkillDefinition(
                skill_id="jumi.notes", version="1.0.0", name="Local Notes",
                description="Create, read, list, and search notes inside Jumi's private notes store.",
                tools=("note_create", "note_read", "note_list", "note_search"),
                permission_scope="notes.read_write", read_only=False,
            ),
            SkillDefinition(
                skill_id="jumi.workspace_files", version="1.0.0", name="Workspace Files",
                description="List and read bounded UTF-8 text files inside one configured workspace; no writes.",
                tools=("file_list", "file_read"), permission_scope="workspace.read",
            ),
            SkillDefinition(
                skill_id="jumi.reminders", version="1.0.0", name="Local Reminders",
                description="Store a reminder record locally; this version does not schedule notifications.",
                tools=("reminder_create",), permission_scope="reminders.create", read_only=False,
            ),
        ))

    def get(self, skill_id: str) -> SkillDefinition | None:
        return self._by_id.get(skill_id)

    def for_tool(self, tool_name: str) -> SkillDefinition | None:
        return self._by_tool.get(tool_name)

    def supports_tool(self, tool_name: str) -> bool:
        return tool_name in self._by_tool

    def list_skills(self) -> tuple[dict[str, object], ...]:
        return tuple(self._by_id[key].as_dict() for key in sorted(self._by_id))

    @property
    def tool_names(self) -> frozenset[str]:
        return frozenset(self._by_tool)

    @property
    def skill_ids(self) -> frozenset[str]:
        return frozenset(self._by_id)

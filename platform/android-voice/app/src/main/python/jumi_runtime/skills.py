"""Reusable skills registry and lifecycle.

A skill is a named, versioned, described capability that maps onto tools
that already exist in the tool registry. It is NOT executable on its own.

Lifecycle:  registered -> enabled -> disabled -> (re-enabled)

Enabling a skill does NOT grant permission. It only makes the skill's tools
*eligible* to be proposed. The permission layer still gates every call, and
a skill can never introduce a tool name that is absent from the allowlist -
`SkillRegistry` refuses to register such a skill at all.

This is the Hermes "procedural skill" idea reduced to what a phone can hold:
a small declarative record, no code loading, no dynamic import, no eval.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import redact

MAX_SKILLS = 64


class SkillError(ValueError):
    """A skill definition is invalid or conflicts with the allowlist."""


@dataclass(frozen=True)
class Skill:
    name: str
    version: str
    description: str
    tools: tuple[str, ...]
    bangla_first: bool = False
    enabled: bool = False
    examples: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": redact(self.description),
            "tools": list(self.tools),
            "bangla_first": self.bangla_first,
            "enabled": self.enabled,
        }


class SkillRegistry:
    """Holds skills. Refuses anything that would widen the tool surface."""

    def __init__(self, allowed_tools: list[str] | None = None) -> None:
        self._skills: dict[str, Skill] = {}
        self._allowed = set(allowed_tools) if allowed_tools is not None else None

    def register(self, skill: Skill) -> Skill:
        if not isinstance(skill, Skill):
            raise SkillError("skill must be a Skill")
        if not skill.name or not skill.name.replace("_", "").isalnum():
            raise SkillError("skill name must be a simple identifier")
        if not skill.tools:
            raise SkillError("a skill must reference at least one tool")
        # The critical check: a skill cannot smuggle in a tool that the
        # allowlist does not already contain.
        if self._allowed is not None:
            unknown = [t for t in skill.tools if t not in self._allowed]
            if unknown:
                raise SkillError(f"skill references non-allowlisted tools: {unknown}")
        if skill.name not in self._skills and len(self._skills) >= MAX_SKILLS:
            raise SkillError("skill cap reached")
        self._skills[skill.name] = skill
        return skill

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def enable(self, name: str) -> bool:
        skill = self._skills.get(name)
        if skill is None:
            return False
        self._skills[name] = Skill(
            name=skill.name,
            version=skill.version,
            description=skill.description,
            tools=skill.tools,
            bangla_first=skill.bangla_first,
            enabled=True,
            examples=skill.examples,
        )
        return True

    def disable(self, name: str) -> bool:
        skill = self._skills.get(name)
        if skill is None:
            return False
        self._skills[name] = Skill(
            name=skill.name,
            version=skill.version,
            description=skill.description,
            tools=skill.tools,
            bangla_first=skill.bangla_first,
            enabled=False,
            examples=skill.examples,
        )
        return True

    def active(self) -> list[Skill]:
        return [s for s in self._skills.values() if s.enabled]

    def all(self) -> list[Skill]:
        return list(self._skills.values())

    def tools_for(self, name: str) -> tuple[str, ...]:
        skill = self._skills.get(name)
        return skill.tools if skill else ()


def default_skills(allowed_tools: list[str]) -> list[Skill]:
    """The skills Jumi ships with. All reference allowlisted tools only."""
    available = set(allowed_tools)
    out: list[Skill] = []

    if {"word_count"} <= available:
        out.append(
            Skill(
                name="text_stats",
                version="1.0",
                description="Count words in a piece of text. Bangla and English.",
                tools=("word_count",),
                bangla_first=True,
                enabled=True,
                examples=("koto gulo shobdo?", "count the words"),
            )
        )

    if {"send_note"} <= available:
        out.append(
            Skill(
                name="notes",
                version="1.0",
                description="Save a short note. Requires the user's confirmation.",
                tools=("send_note",),
                bangla_first=True,
                enabled=True,
                examples=("note likhe rakho", "save a note"),
            )
        )

    return out

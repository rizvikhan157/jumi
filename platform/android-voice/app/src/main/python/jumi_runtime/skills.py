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

Slice 14 (2026-12-14) adds the two declarative elements the slice-13
format comparison found worth adapting from the Hermes skills format
(pattern source pin and license caveat are recorded in
docs/OPEN_SOURCE_REUSE_AUDIT.md; no Hermes content or code is copied
here): `instructions` guidance text and `tags` discovery metadata,
plus emitting `examples` from `as_dict()`. These fields are metadata
only - a proposal hint at most, never execution. Enabling a skill
still grants no permission, and no field here can widen the tool
surface, load code, or reach the network.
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
    # Slice 14: declarative guidance/discovery metadata only (see the
    # module docstring). Both default empty and sit last, so every
    # existing Skill(...) call site keeps working unchanged.
    instructions: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        # Deterministic tag normalization: strip, drop empties, dedupe
        # preserving first-seen order. Tags are plain metadata strings;
        # normalizing them cannot widen the tool surface (register()
        # still gates `tools` against the allowlist).
        seen: set[str] = set()
        cleaned: list[str] = []
        for tag in self.tags:
            if not isinstance(tag, str):
                raise SkillError("skill tags must be strings")
            clean = tag.strip()
            if clean and clean not in seen:
                seen.add(clean)
                cleaned.append(clean)
        object.__setattr__(self, "tags", tuple(cleaned))

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": redact(self.description),
            "tools": list(self.tools),
            "bangla_first": self.bangla_first,
            "enabled": self.enabled,
            "instructions": redact(self.instructions),
            "tags": list(self.tags),
            "examples": [redact(example) for example in self.examples],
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
            instructions=skill.instructions,
            tags=skill.tags,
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
            instructions=skill.instructions,
            tags=skill.tags,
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

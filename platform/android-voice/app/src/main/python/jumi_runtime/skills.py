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

Slice 50 (2026-12-14) adds the visible skill manifest data: every skill
now also declares `permissions` - the exact data accesses its tools need
(e.g. `notes.write`, `calendar.read`, `project_folder.read`) - on top of
the tool list it already declared. The manifest is data only, emitted by
`manifest()`/`as_dict()`; the permission gate that checks a skill never
exceeds it lives in `skill_manifest.py` (OpenClaw-style pattern, concept
only, no code copied). Registration refuses unknown permission strings
and refuses the sensitive-by-default set (`contacts.read`,
`photos.read`, `location.precise`, `private_files.read`,
`private_files.write`): those are denied unless a future slice adds a
tool and a policy entry that explicitly allow them. Declaring a benign
permission still grants nothing - the gate downstream decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import redact

MAX_SKILLS = 64

#: Closed permission vocabulary a skill manifest may declare (slice 50).
#: Benign entries name the bounded local stores Jumi already gates
#: elsewhere (notes, calendar, one project folder). A permission outside
#: this set is refused at registration, exactly like a non-allowlisted
#: tool: adding one is a reviewable code edit, never a metadata widening.
KNOWN_PERMISSIONS = frozenset({
    "notes.read",
    "notes.write",
    "calendar.read",
    "calendar.write",
    "project_folder.read",
    "project_folder.write",
    # Slice 105: opening one validated public https link. Explicitly
    # NOT sensitive-by-default: the tool validates the URL in Python,
    # is CONFIRM/EXTERNAL in policy and browser/execute at the
    # gateway. It still grants nothing until those gates pass.
    "browser.open",
    # Slice 106: metadata reads inside the host-confined photos
    # folder only. Explicitly distinct from the sensitive
    # "photos.read" below, which is the broad media library and
    # stays denied at registration. Declaring the confined
    # permission still grants nothing until the gates pass.
    "confined_photos.read",
    # Personal Algorithm rules (owner item #7): the user's own
    # validated rules store. read = list/evaluate, write = set/remove
    # an app limit. Declaring either still grants nothing: the
    # manifest gate, policy and confirmation decide downstream.
    "personal_rules.read",
    "personal_rules.write",
    # Local Hardware Bridge (owner item #9): the paired-device
    # registry and control of paired LAN devices. read = list/state,
    # write = discover/pair/unpair/command. Declaring either still
    # grants nothing: the manifest gate, policy and confirmation
    # decide downstream, and pairing stays an explicit owner act.
    "hardware.read",
    "hardware.write",
})

#: Sensitive permissions denied by default (slice 50). Declaring any of
#: these is refused at registration today: no shipped tool maps to them
#: and no policy entry allows them, so no manifest can pass the gate
#: with them. A future slice may relax this only together with the tool
#: and the explicit policy entry that allow the access.
SENSITIVE_PERMISSIONS = frozenset({
    "contacts.read",
    "photos.read",
    "location.precise",
    "private_files.read",
    "private_files.write",
})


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
    # Slice 50: the manifest's declared data-access needs, next to the
    # tool list above. Default empty keeps every existing Skill(...)
    # call site working; a pure tool (word_count) needs no permission.
    permissions: tuple[str, ...] = field(default_factory=tuple)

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
        # Same deterministic normalization for declared permissions
        # (slice 50). Membership in the closed vocabulary and the
        # sensitive-by-default refusal happen in register(), where the
        # allowlist check already lives.
        seen_perm: set[str] = set()
        cleaned_perm: list[str] = []
        for perm in self.permissions:
            if not isinstance(perm, str):
                raise SkillError("skill permissions must be strings")
            clean_perm = perm.strip()
            if clean_perm and clean_perm not in seen_perm:
                seen_perm.add(clean_perm)
                cleaned_perm.append(clean_perm)
        object.__setattr__(self, "permissions", tuple(cleaned_perm))

    def manifest(self) -> dict[str, Any]:
        """The visible manifest: exactly the tools and data accesses
        this skill declares it needs (slice 50). Data only - emitting
        it grants nothing; `skill_manifest.py` checks calls against it.
        """
        return {
            "skill": self.name,
            "version": self.version,
            "tools": list(self.tools),
            "permissions": list(self.permissions),
        }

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
            "permissions": list(self.permissions),
            "manifest": self.manifest(),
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
        # Slice 50 manifest checks, mirroring the tool allowlist above:
        # an unknown permission string is refused, and a sensitive
        # permission is refused because it is denied by default (no
        # tool/policy allows it yet). Neither registers anything.
        unknown_perm = [
            pm
            for pm in skill.permissions
            if pm not in KNOWN_PERMISSIONS and pm not in SENSITIVE_PERMISSIONS
        ]
        if unknown_perm:
            raise SkillError(f"skill declares unknown permissions: {unknown_perm}")
        sensitive = [pm for pm in skill.permissions if pm in SENSITIVE_PERMISSIONS]
        if sensitive:
            raise SkillError(
                f"skill declares sensitive permissions denied by default: {sensitive}"
            )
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
            permissions=skill.permissions,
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
            permissions=skill.permissions,
        )
        return True

    def unregister(self, name: str) -> bool:
        """Remove one skill entirely (plugin removal). False if absent.

        Removal is a registry mutation only; the skill-manifest gate
        reads this same registry object, so a removed skill's tools
        stop being claimable immediately.
        """
        if name in self._skills:
            del self._skills[name]
            return True
        return False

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
                # Slice 50 manifest: send_note writes the local notes
                # store, and nothing else. Declaring it grants nothing;
                # the policy gate still asks for confirmation.
                permissions=("notes.write",),
            )
        )

    # Slice 105: the local_notes skill is dynamic - it claims exactly
    # the confined note tools the host actually registered, with the
    # exact permission union those tools require (manifest gate
    # refuses missing/extra permissions).
    _note_tools = tuple(
        t for t in ("local_file_note_write", "local_file_note_read", "local_file_note_list")
        if t in available
    )
    if _note_tools:
        _note_perms: tuple[str, ...] = ()
        if "local_file_note_write" in _note_tools:
            _note_perms += ("notes.write",)
        if "local_file_note_read" in _note_tools or "local_file_note_list" in _note_tools:
            if "notes.read" not in _note_perms:
                _note_perms += ("notes.read",)
        # Manifest union must match required order: write->notes.write,
        # read/list->notes.read. Rebuild in tool order.
        _ordered: list[str] = []
        for _t in _note_tools:
            _p = "notes.write" if _t == "local_file_note_write" else "notes.read"
            if _p not in _ordered:
                _ordered.append(_p)
        out.append(
            Skill(
                name="local_notes",
                version="1.0",
                description="Read, list and write small text notes in the app's own notes folder. Writes require the user's confirmation.",
                tools=_note_tools,
                bangla_first=True,
                enabled=True,
                examples=("note file-e likhe rakho", "write a local note", "note pore dekhao"),
                permissions=tuple(_ordered),
            )
        )

    # Slice 106: the confined_photos skill is dynamic like
    # local_notes - it claims exactly the confined photo metadata
    # tools the host actually registered, with their one exact
    # permission. This is NOT the sensitive broad-library
    # "photos.read"; that stays denied at registration.
    _photo_tools = tuple(
        t for t in ("local_photo_list", "local_photo_info")
        if t in available
    )
    if _photo_tools:
        out.append(
            Skill(
                name="confined_photos",
                version="1.0",
                description="List photos and read metadata in the app's own confined photos folder. Metadata only; never image bytes.",
                tools=_photo_tools,
                bangla_first=True,
                enabled=True,
                examples=("photo khujo", "find photo"),
                permissions=("confined_photos.read",),
            )
        )

    _browser_tools = tuple(
        t for t in ("browser_open_url", "browser_search_web")
        if t in available
    )
    if _browser_tools:
        # Slice 105 (Jumi Flow-style outcome link, permission-gated):
        # Sense/Flow wording is reference only; this declares the
        # validated browser tools the host actually registered and
        # their one exact browser.open need. Slice 108 adds the
        # owner-configured web search tool to the same skill when
        # (and only when) a provider was configured.
        out.append(
            Skill(
                name="browser_open",
                version="1.0",
                description="Open one validated public https link in the device browser, and search the web when the owner configured a search provider. Requires the user's confirmation.",
                tools=_browser_tools,
                bangla_first=True,
                enabled=True,
                examples=("link ta kholo", "open this link", "web khujo", "search web"),
                permissions=("browser.open",),
            )
        )

    # Owner item #1: SEO/AEO/GEO audit over one validated public
    # https page. Dynamic like the tools above - registered only when
    # the host actually wired the auditor. browser.open is its one
    # permission (the same class as the validated link opener).
    if "seo_audit_url" in available:
        out.append(
            Skill(
                name="seo_audit",
                version="1.0",
                description="Audit one public https page for SEO, AEO and local/geo signals and return a report with a fix list. Ranking position and AI-search citation are reported only as not checked without a live provider.",
                tools=("seo_audit_url",),
                bangla_first=True,
                enabled=True,
                examples=("site audit koro", "seo audit this page"),
                permissions=("browser.open",),
            )
        )

    # Owner item #7: the user's own Personal Algorithm rules. Dynamic:
    # claims exactly the personal-rule tools the host registered, in
    # tool order, with the exact permission union (write tools first,
    # then reads) the manifest gate requires.
    _rule_tool_order = (
        "personal_rule_set_app_limit",
        "personal_rule_remove",
        "personal_rule_list",
        "personal_rule_evaluate",
    )
    _rule_tools = tuple(t for t in _rule_tool_order if t in available)
    if _rule_tools:
        _rule_perms: list[str] = []
        for _t in _rule_tools:
            _p = ("personal_rules.write"
                  if _t in ("personal_rule_set_app_limit", "personal_rule_remove")
                  else "personal_rules.read")
            if _p not in _rule_perms:
                _rule_perms.append(_p)
        out.append(
            Skill(
                name="personal_algorithm",
                version="1.0",
                description="Build and use the user's own rules instead of a social-media algorithm: per-app daily limits, focus windows and daily automation. Writes require confirmation.",
                tools=_rule_tools,
                bangla_first=True,
                enabled=True,
                examples=("instagram 20 min limit dao", "amar rules dekhao"),
                permissions=tuple(_rule_perms),
            )
        )

    # Owner item #9: Local Hardware Bridge over paired LAN devices.
    # Dynamic like the tools above - registered only when the host
    # actually wired the bridge. Exact permission union required by
    # the manifest gate (writes first, then reads).
    _hw_tool_order = (
        "hardware_device_discover",
        "hardware_device_pair",
        "hardware_device_unpair",
        "hardware_device_command",
        "hardware_device_state",
        "hardware_device_list",
    )
    _hw_tools = tuple(t for t in _hw_tool_order if t in available)
    if _hw_tools:
        _hw_write = {
            "hardware_device_discover", "hardware_device_pair",
            "hardware_device_unpair", "hardware_device_command",
        }
        _hw_perms: list[str] = []
        for _t in _hw_tools:
            _p = "hardware.write" if _t in _hw_write else "hardware.read"
            if _p not in _hw_perms:
                _hw_perms.append(_p)
        out.append(
            Skill(
                name="local_hardware",
                version="1.0",
                description="Discover, pair and control a smart device (for example an Android TV) on the same Wi-Fi. Pairing and commands require the user's confirmation; every command is verified against the device's own re-read state.",
                tools=_hw_tools,
                bangla_first=True,
                enabled=True,
                examples=("tv on koro", "volume barao", "hardware device dekhao"),
                permissions=tuple(_hw_perms),
            )
        )

    return out

"""Slice 94: explicit specialist executor over main Jumi's gated path.

Owner decision (17 Dec 2026, verbatim tap on the bounded choice):
"Explicit wiring Slice 94 banao". The android_bridge host EXPLICITLY
supplies this executor when it constructs the roster service;
AgentRosterService's constructor default stays executor=None =
nothing runs. There is deliberately NO auto-wire default inversion:
None must never silently mean "runs". ``executor_wired`` is true
only because the host truly wired this executor, and it is honest
for the allowlisted gated tasks below - ``describe-photo`` and
browser ``search-web`` remain unavailable per task (tool_unmapped,
executed=False, with the exact waiting decision recorded in
``UNMAPPED_TASK_REASONS``); Slice 105 adds confined file read/list
and the validated https open-link mapping, and Slice 106 adds
the confined photo find mapping (metadata only).

Adapted-original provenance: this module is original Jumi-native
code written for slice 94 after a read-only review of an external
proposal patch (sha256 cb5463a78339212c1945cc4a06651dd7cea40177e6c5e3180450f5d20189406,
stale base ff4f664, rejected as-is). No upstream code is integrated
and no new dependency is added; THIRD_PARTY_NOTICES.md is unchanged.
Process preserved verbatim: "banaba bolte age code dekhe then ki
change kora lage kore then add korbe numi te" - the code was
inspected first, the slice-92 divergences were fixed, then this was
added to Jumi.

Execution bounds, enforced here and in the roster:

  * Routing goes ONLY through Orchestrator.execute_verified
    (skill-manifest gate, then the default-deny permission gateway,
    then the allowlisted handler, then the independent verifier).
    This module adds no tool handler, no shell, no socket, no
    filesystem and no network surface.
  * Allowlist: voice tasks -> word_count; memory/chat tasks ->
    word_count or send_note; file tasks -> confined note read/list;
    browser open-link -> validated https opener (Slice 105); photo
    find-photo -> confined photo metadata (Slice 106: list the
    confined folder, or metadata for one named confined photo).
    Slice 108: browser search-web maps to the owner-configured
    search tool ONLY when the orchestrator actually carries a
    configured provider; unconfigured it stays honest
    tool_unmapped - no search tool is faked. describe-photo still
    has no tool (honest tool_unmapped, typed contract below).
  * Arguments come from structured descriptor fields first
    (``filename`` / ``url``); fallbacks are validated downstream by
    the tool itself (bare .txt name / https URL only). word_count
    and send_note keep the owner-chosen instruction as ``text``.
    No instruction/structured input -> tool_unmapped, nothing runs.
  * send_note is CONFIRM in policy: execute_verified returns
    NEEDS_CONFIRMATION without an owner session allow, and this
    executor never auto-confirms.
  * Result mapping follows the slice-92 roster contract exactly:
    status succeeded -> verified success only; PARTIAL maps to
    partial/executed=False (never success); BLOCKED and
    NEEDS_CONFIRMATION map to their fixed honest tokens. Outcome
    reason text is NEVER echoed verbatim - every return reason is a
    fixed token from the small map below, so internal detail cannot
    leak into the roster result or audit.
  * default_orchestrator mirrors the bridge's
    _shared_lifecycle_orchestrator guard: when the installed books
    (scoped memory / network ledger / shared flow) are absent it
    returns None fail-closed instead of constructing a RAM-default
    Orchestrator. The roster then honestly reports unavailable.
"""

from __future__ import annotations

from typing import Any, Callable

from .orchestrator import Orchestrator

# Task -> the ONE existing gated tool a specialist task may reach.
# Tasks absent here (describe-photo and browser search-web) have no
# mapping and can never execute through this executor. find-photo's
# primary tool is the confined list; a named bare image filename
# routes to local_photo_info in __call__ below (Slice 106).
TASK_TOOL: dict[str, str] = {
    "listen": "word_count",
    "speak": "word_count",
    "remember": "send_note",
    "recall": "word_count",
    "forget": "word_count",
    "draft-message": "send_note",
    "summarize-chat": "word_count",
    "read-file": "local_file_note_read",
    "organize-files": "local_file_note_list",
    "search-files": "local_file_note_search",
    "open-link": "browser_open_url",
    "find-photo": "local_photo_list",
    "search-photos": "local_photo_search",
}

#: Image suffixes that turn a find-photo request for one named
#: confined photo into a metadata lookup instead of a listing.
#: Routing only - the reader re-validates the bare name itself.
_PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")

#: Tasks still unmapped BY DEFAULT, with the exact decision each
#: one waits on (Slice 106). The executor still returns the fixed
#: ``tool_unmapped`` token for compatibility; this map is the
#: honest in-code record of WHY: describe-photo needs a vision
#: tool (Jumi2/vision scope, later by owner lock), and search-web
#: needs the owner to configure a search provider/URL template -
#: mapping it to bare-URL opening would duplicate open-link.
#: Slice 108 supersede: when the orchestrator carries a configured
#: search provider, search-web maps dynamically (see __call__) and
#: this entry remains only as the unconfigured reason.
UNMAPPED_TASK_REASONS: dict[str, str] = {
    "describe-photo": "vision_tool_not_available",
    "search-web": "search_provider_not_selected",
}

#: Slice 108 typed ready contract for describe-photo. The executor
#: stays fail-closed ``vision_tool_not_available`` until the owner
#: approves a vision provider wired as a gated tool; this contract
#: only fixes the shape that future tool must satisfy. Photo
#: metadata (name/format/bytes/hash from the confined reader) is
#: NEVER a description and must never be presented as one.
DESCRIBE_PHOTO_CONTRACT: dict[str, Any] = {
    "task": "describe-photo",
    "input": "one bare image filename in the confined photos folder",
    "output": "a vision description of what the photo shows",
    "status": "vision_tool_not_available",
    "metadata_is_description": False,
    "requires": (
        "owner-approved vision provider wired as a gated tool "
        "(Jumi2/vision scope, later by owner lock)"
    ),
}


def describe_photo_contract() -> dict[str, Any]:
    """Copy of the typed describe-photo contract (still fail-closed)."""
    return dict(DESCRIBE_PHOTO_CONTRACT)


def _search_provider_configured(orchestrator: Any) -> bool:
    """True only when this orchestrator carries a live search tool.

    Checks the registered tool names when a registry is visible, so
    a hand-built fake with a stray attribute cannot enable search;
    falls back to the provider attribute for minimal test doubles.
    """
    if orchestrator is None:
        return False
    registry = getattr(orchestrator, "registry", None)
    names_fn = getattr(registry, "names", None)
    if callable(names_fn):
        try:
            return "browser_search_web" in names_fn()
        except Exception:  # noqa: BLE001 - fault fails closed
            return False
    provider = getattr(orchestrator, "search_provider", None)
    return provider is not None and bool(getattr(provider, "configured", True))

# Role -> tools that role may reach at all. A task whose mapped tool
# is not in its role set is refused even if the descriptor was
# hand-built inconsistently.
ROLE_TOOLS: dict[str, frozenset[str]] = {
    "voice": frozenset({"word_count"}),
    "memory": frozenset({"word_count", "send_note"}),
    "chat": frozenset({"word_count", "send_note"}),
    "file": frozenset({"local_file_note_read", "local_file_note_list",
                        "local_file_note_search"}),
    "photo": frozenset({"local_photo_list", "local_photo_info",
                         "local_photo_search"}),
    # Slice 108 supersede: browser_search_web joins when the owner
    # configures a search provider; the executor still checks the
    # live orchestrator before mapping search-web (see __call__).
    "browser": frozenset({"browser_open_url", "browser_search_web"}),
}

# Outcome status -> (returned status, verified, ok, fixed reason).
# PARTIAL is deliberately not success (slice-92 semantics).
_STATUS_MAP: dict[str, tuple[str, bool, bool, str]] = {
    "succeeded": ("succeeded", True, True, "ok"),
    "success": ("succeeded", True, True, "ok"),
    "ok": ("succeeded", True, True, "ok"),
    "partial": ("partial", False, False, "executor_partial"),
    "blocked": ("blocked", False, False, "executor_blocked"),
    "needs_confirmation": (
        "needs_confirmation", False, False, "executor_needs_confirmation"),
    "failed": ("failed", False, False, "executor_failed"),
    "refused": ("refused", False, False, "executor_refused"),
}


def _unmapped(tool: str = "") -> dict[str, Any]:
    return {"status": "tool_unmapped", "verified": False, "ok": False,
            "reason": "tool_unmapped", "tool": tool}


def _unavailable(tool: str) -> dict[str, Any]:
    # Books absent at the host: executor-level reason is
    # executor_unavailable; the roster translates the returned
    # status to its fixed tool_unmapped token, executed=False.
    return {"status": "tool_unmapped", "verified": False, "ok": False,
            "reason": "executor_unavailable", "tool": tool}


def _outcome_status(outcome: Any) -> str:
    if isinstance(outcome, dict):
        raw = outcome.get("status")
    else:
        raw = getattr(outcome, "status", None)
    return str(getattr(raw, "value", raw) or "").strip().lower()


def default_orchestrator(
    *,
    provider: Any = None,
    memory: Any = None,
    vault: Any = None,
    shadow: Any = None,
    owner: str = "local",
    clock: Any = None,
    scoped_memory: Any = None,
    network_ledger: Any = None,
    shared_project_flow: Any = None,
    pairing_book: Any = None,
    peer_e2e_book: Any = None,
    permission_gateway: Any = None,
    local_note_writer: Any = None,
    browser_opener: Any = None,
    local_photo_reader: Any = None,
    search_provider: Any = None,
    seo_auditor: Any = None,
    personal_rule_store: Any = None,
    plugin_store_path: Any = None,
    hardware_bridge: Any = None,
) -> Orchestrator | None:
    """Fresh Orchestrator over installed books, or None fail-closed.

    Mirrors android_bridge._shared_lifecycle_orchestrator: with no
    host-installed books there is no execution at all - never a
    RAM-default Orchestrator pretending the books exist.
    """
    if (
        scoped_memory is None
        or network_ledger is None
        or shared_project_flow is None
    ):
        return None
    return Orchestrator(
        provider=provider,
        memory=memory,
        vault=vault,
        shadow=shadow,
        owner=owner,
        clock=clock,
        scoped_memory=scoped_memory,
        network_ledger=network_ledger,
        shared_project_flow=shared_project_flow,
        pairing_book=pairing_book,
        peer_e2e_book=peer_e2e_book,
        permission_gateway=permission_gateway,
        local_note_writer=local_note_writer,
        browser_opener=browser_opener,
        local_photo_reader=local_photo_reader,
        search_provider=search_provider,
        seo_auditor=seo_auditor,
        personal_rule_store=personal_rule_store,
        plugin_store_path=plugin_store_path,
        hardware_bridge=hardware_bridge,
    )


class SpecialistExecutor:
    """Roster executor callable: descriptor in, fixed-shape dict out.

    The host supplies exactly one of ``orchestrator`` (a fixed
    instance, used by tests) or ``orchestrator_getter`` (called per
    execution so each specialist execution runs on a fresh
    Orchestrator over the live books, exactly like a bridge turn).
    """

    def __init__(
        self,
        orchestrator_getter: Callable[[], Any] | None = None,
        orchestrator: Any | None = None,
    ) -> None:
        self._orchestrator_getter = orchestrator_getter
        self._orchestrator = orchestrator

    def _get_orchestrator(self) -> Any:
        if self._orchestrator is not None:
            return self._orchestrator
        if self._orchestrator_getter is None:
            return None
        return self._orchestrator_getter()

    def __call__(self, descriptor: Any) -> dict[str, Any]:
        tool = ""
        try:
            if not isinstance(descriptor, dict):
                return _unmapped()
            role = str(descriptor.get("role") or "").strip().lower()
            task = str(descriptor.get("task") or "").strip().lower()
            tool = TASK_TOOL.get(task, "")
            orchestrator_cache: Any = None
            if task == "search-web" and role == "browser":
                # Slice 108: dynamic mapping only with a configured
                # provider on the live orchestrator. Unconfigured,
                # search-web keeps the exact Slice 106 behaviour
                # (tool_unmapped, nothing runs, no network).
                orchestrator_cache = self._get_orchestrator()
                if _search_provider_configured(orchestrator_cache):
                    tool = "browser_search_web"
            if not tool or tool not in ROLE_TOOLS.get(role, frozenset()):
                return _unmapped(tool)
            text = descriptor.get("instruction")
            text = text.strip() if isinstance(text, str) else ""
            # Per-tool args (Slice 105): structured descriptor fields
            # win; validated fallbacks keep old descriptors working.
            # The downstream tool re-validates everything (bare .txt
            # name / public https URL), so a bad fallback refuses there.
            if tool == "local_file_note_read":
                fname = descriptor.get("filename")
                fname = fname.strip() if isinstance(fname, str) else ""
                if not fname:
                    fname = text
                if not fname:
                    return _unmapped(tool)
                args: dict[str, Any] = {"filename": fname}
            elif tool == "local_file_note_list":
                args = {}
            elif tool == "local_file_note_search":
                # Query is the caller's resource_id, not the specialist's
                # persistent instruction. The tool and verifier both
                # re-validate it; empty input never becomes a broad scan.
                query = descriptor.get("resource_id")
                query = query.strip() if isinstance(query, str) else ""
                if not query or descriptor.get("resource") != "file":
                    return _unmapped(tool)
                args = {"query": query}
            elif tool == "local_photo_search":
                # Search remains confined to the already configured photos
                # folder. A folder read grant is required; no MediaStore.
                name = descriptor.get("resource_id")
                name = name.strip() if isinstance(name, str) else ""
                if not name or descriptor.get("resource") != "folder":
                    return _unmapped(tool)
                args = {"name_contains": name, "format": ""}
            elif tool == "local_photo_list":
                # Slice 106: find-photo lists the confined photos
                # folder, or reports metadata for one named confined
                # photo when a bare image filename arrives via the
                # filename / resource_id descriptor fields or the
                # instruction text. The reader re-validates the name
                # downstream (traversal/symlink/format refuse there);
                # anything without an image suffix is an honest
                # listing - never a media-library scan.
                candidate = ""
                for _src in (descriptor.get("filename"),
                             descriptor.get("resource_id")):
                    if isinstance(_src, str) and _src.strip():
                        candidate = _src.strip()
                        break
                if not candidate:
                    candidate = text
                if candidate.lower().endswith(_PHOTO_EXTENSIONS):
                    tool = "local_photo_info"
                    args = {"filename": candidate}
                else:
                    args = {}
            elif tool == "browser_search_web":
                # Structured query field wins; the owner's instruction
                # text is the fallback. The provider re-validates
                # (bounded, no control characters) downstream.
                query = descriptor.get("query")
                query = query.strip() if isinstance(query, str) else ""
                if not query:
                    query = text
                if not query:
                    return _unmapped(tool)
                args = {"query": query}
            elif tool == "browser_open_url":
                url = descriptor.get("url")
                url = url.strip() if isinstance(url, str) else ""
                if not url and text.startswith("https://"):
                    url = text
                if not url:
                    return _unmapped(tool)
                args = {"url": url}
            else:
                if not text:
                    return _unmapped(tool)
                args = {"text": text}
            orchestrator = (
                orchestrator_cache
                if orchestrator_cache is not None
                else self._get_orchestrator()
            )
            if orchestrator is None:
                return _unavailable(tool)
            outcome = orchestrator.execute_verified(tool, args)
        except Exception:  # noqa: BLE001 - fault fails closed, no leak
            return {"status": "failed", "verified": False, "ok": False,
                    "reason": "executor_error", "tool": tool}
        mapped = _STATUS_MAP.get(
            _outcome_status(outcome),
            ("unknown", False, False, "executor_unverified"),
        )
        return {"status": mapped[0], "verified": mapped[1], "ok": mapped[2],
                "reason": mapped[3], "tool": tool}

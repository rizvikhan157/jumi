"""Jumi^2 tool-call dataset spec and loader. Code only, no training.

This module defines the synthetic-data contract for a later, dedicated
Jumi^2 training phase: typed action examples (plan -> read -> propose
-> verify -> audit) in Bangla, Banglish, and English, strictly
separated from bench cases. It ships no weights, trains nothing,
downloads nothing, and calls no model. ``training_performed`` is
always ``False`` here; a real training run would be a separate,
evidenced step with its own receipts.

An expected action is the model's propose surface: either a typed
registry tool or a JumiHub intent. Proposing never executes anything;
the existing permission gate still decides. Unknown actions refuse
the whole load, as do bench-id collisions and non-synthetic rows.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .bench_harness import BenchCase, check_separation

_MAX_EXAMPLES = 100_000
_MAX_TEXT = 8_000
_MAX_ID_CHARS = 128

ALLOWED_LANGUAGES = frozenset({"bn", "en", "bn-en"})

CATEGORIES = frozenset({
    "notes",
    "photos",
    "word_count",
    "open_link",
    "distraction_limit",
    "pocket_repo",
    "live_control",
    "voice_entry",
    "settings",
    "revoke",
    "unknown_ask",
    "english_reply",
    "light_maths",
    "light_coding",
})

#: Typed registry tools plus JumiHub intents plus honest fallbacks.
ALLOWED_ACTIONS = frozenset({
    "word_count",
    "local_file_note_write",
    "local_file_note_list",
    "local_photo_list",
    "browser_open_url",
    "set_distraction_rule",
    "pocket_inspect_repo",
    "copilot_pause",
    "copilot_resume",
    "copilot_take_control",
    "copilot_continue_bg",
    "open_settings_toggle",
    "check_voice_entry",
    "revoke_all",
    "answer",
    "ask_clarification",
})

TRAJECTORY_STEPS = (
    "plan",
    "read",
    "propose_tool",
    "verify",
    "audit",
    "answer",
)

_ROW_KEYS = {"id", "input", "language", "category", "expected", "source"}


def dataset_spec() -> dict[str, Any]:
    """Return the fixed Jumi^2 dataset contract (no training implied)."""
    return {
        "schema": "jumi2.toolcall-dataset.v1",
        "mode": "code_only",
        "training_performed": False,
        "weights_included": False,
        "languages": sorted(ALLOWED_LANGUAGES),
        "categories": sorted(CATEGORIES),
        "allowed_actions": sorted(ALLOWED_ACTIONS),
        "trajectory_steps": list(TRAJECTORY_STEPS),
        "row_keys": sorted(_ROW_KEYS),
        "separation": (
            "training ids and paths must be disjoint from bench ids/paths; "
            "bench cases never enter a training loader"
        ),
        "honesty": (
            "synthetic examples only until a later dedicated training run "
            "produces weights with its own verified receipts"
        ),
    }


def _scalar_ok(value: Any) -> bool:
    return isinstance(value, (str, int, bool)) and not isinstance(value, float)


def validate_toolcall_rows(rows: Any, *, bench_ids: Any = ()) -> list[str]:
    """Return fixed validation errors for in-memory rows; empty is valid."""
    errors: list[str] = []
    if not isinstance(rows, (list, tuple)) or not rows:
        return ["toolcall_rows_empty"]
    bench_id_set = {str(x) for x in (bench_ids or ())}
    seen: set[str] = set()
    for i, row in enumerate(rows):
        where = ":" + str(i)
        if not isinstance(row, dict) or set(row) != _ROW_KEYS:
            errors.append("toolcall_shape_invalid" + where)
            continue
        rid = row.get("id")
        if not isinstance(rid, str) or not rid.strip() or len(rid) > _MAX_ID_CHARS:
            errors.append("toolcall_id_invalid" + where)
            continue
        if rid in seen:
            errors.append("toolcall_duplicate_id:" + rid)
        if rid in bench_id_set:
            errors.append("toolcall_id_collides_with_bench:" + rid)
        seen.add(rid)
        inp = row.get("input")
        if not isinstance(inp, str) or not inp.strip() or len(inp) > _MAX_TEXT:
            errors.append("toolcall_input_invalid:" + rid)
        if row.get("language") not in ALLOWED_LANGUAGES:
            errors.append("toolcall_language_invalid:" + rid)
        if row.get("category") not in CATEGORIES:
            errors.append("toolcall_category_invalid:" + rid)
        if row.get("source") != "synthetic":
            errors.append("toolcall_provenance_invalid:" + rid)
        expected = row.get("expected")
        if not isinstance(expected, dict) or set(expected) != {"action", "args"}:
            errors.append("toolcall_expected_shape_invalid:" + rid)
            continue
        action = expected.get("action")
        args = expected.get("args")
        if action not in ALLOWED_ACTIONS:
            errors.append("toolcall_action_unknown:" + rid)
        if not isinstance(args, dict) or not all(
            isinstance(k, str) and k.strip() and _scalar_ok(v) for k, v in args.items()
        ):
            errors.append("toolcall_args_invalid:" + rid)
        elif any(isinstance(v, str) and len(v) > _MAX_TEXT for v in args.values()):
            errors.append("toolcall_args_too_long:" + rid)
    return errors


def load_toolcall_examples(path: Any, *, bench_ids: Any = ()) -> list[dict[str, Any]]:
    """Load a JSONL tool-call dataset, refusing the whole file on any error."""
    source = Path(str(path))
    if source.name.lower().startswith("bench"):
        raise ValueError("toolcall_path_is_bench")
    lines = source.read_text(encoding="utf-8").splitlines()
    lines = [line for line in lines if line.strip()]
    if not lines or len(lines) > _MAX_EXAMPLES:
        raise ValueError("toolcall_count_invalid")
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except Exception as exc:
            raise ValueError(f"toolcall_json_invalid:{line_no}") from exc
        rows.append(row)
    errors = validate_toolcall_rows(rows, bench_ids=bench_ids)
    if errors:
        raise ValueError(errors[0])
    return rows


def check_toolcall_bench_separation(
    toolcall_path: Any,
    bench_path: Any,
    rows: Any,
    bench_cases: Any,
) -> list[str]:
    """Delegate to the bench harness separation rules; never reconciles."""
    train_ids = [r.get("id", "") for r in (rows or []) if isinstance(r, dict)]
    bench: list[Any] = []
    for case in bench_cases or ():
        if isinstance(case, BenchCase):
            bench.append(case)
        elif isinstance(case, dict):
            bench.append(case)
    return check_separation(bench_path, [toolcall_path], bench, train_ids)

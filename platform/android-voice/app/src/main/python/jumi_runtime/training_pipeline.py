"""Jumi code-only synthetic training/evaluation preparation.

This module validates explicitly synthetic examples and emits metadata-only
benchmark reports. It does not train, download datasets, load model weights,
call a model, or let benchmark cases enter a training loader.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from .bench_harness import BenchCase, check_separation, load_bench_cases, run_bench

_MAX_EXAMPLES = 100_000
_MAX_TEXT = 8_000
_ALLOWED_LANGS = frozenset({"bn", "en", "bn-en"})


def load_synthetic_training_examples(path: Any, *, bench_path: Any,
                                      bench_ids: Any = ()) -> list[dict[str, str]]:
    """Load JSONL only when the file explicitly declares synthetic provenance.

    Each row has exactly id/input/target/language/source. Unknown fields,
    duplicate IDs, non-synthetic provenance and malformed text refuse the
    entire load. The benchmark file/path/id separation is checked first.
    """
    source = Path(str(path))
    if source.name.lower().startswith("bench") or source.name.lower() == "bench_cases.json":
        raise ValueError("training_path_is_bench")
    resolved_bench = Path(str(bench_path))
    if source.resolve() == resolved_bench.resolve() or source.name == resolved_bench.name:
        raise ValueError("training_path_is_bench")
    raw_lines = source.read_text(encoding="utf-8").splitlines()
    if not raw_lines or len(raw_lines) > _MAX_EXAMPLES:
        raise ValueError("training_count_invalid")
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    bench_id_set = {str(x) for x in (bench_ids or ())}
    for line_no, line in enumerate(raw_lines, 1):
        try:
            row = json.loads(line)
        except Exception as exc:
            raise ValueError(f"training_json_invalid:{line_no}") from exc
        if not isinstance(row, dict) or set(row) != {"id", "input", "target", "language", "source"}:
            raise ValueError(f"training_shape_invalid:{line_no}")
        rid, inp, target, lang, provenance = (row[k] for k in ("id", "input", "target", "language", "source"))
        if not all(isinstance(v, str) and v.strip() for v in (rid, inp, target, lang, provenance)):
            raise ValueError(f"training_value_invalid:{line_no}")
        if rid in seen or rid in bench_id_set:
            raise ValueError("training_id_collision")
        if provenance != "synthetic" or lang not in _ALLOWED_LANGS:
            raise ValueError("training_provenance_or_language_invalid")
        if len(inp) > _MAX_TEXT or len(target) > _MAX_TEXT:
            raise ValueError("training_text_too_long")
        seen.add(rid)
        rows.append({"id": rid, "input": inp, "target": target,
                     "language": lang, "source": provenance})
    return rows


def validate_training_bench_separation(training_path: Any, bench_path: Any,
                                       training_rows: Any, bench_cases: Any) -> list[str]:
    """Return fixed separation errors; never silently reconcile collisions."""
    train_ids = [r.get("id", "") for r in (training_rows or []) if isinstance(r, dict)]
    return check_separation(bench_path, [training_path], bench_cases, train_ids)


def generate_eval_report(bench_path: Any, report_path: Any,
                         predictor: Callable[[str], str], *,
                         training_path: Any = None) -> dict[str, Any]:
    """Run deterministic bench and write a metadata-only JSON report."""
    bench_file = Path(str(bench_path))
    report_file = Path(str(report_path))
    if report_file.resolve() == bench_file.resolve() or report_file.name == bench_file.name:
        raise ValueError("report_path_conflicts_with_bench")
    if training_path is not None:
        train = Path(str(training_path))
        if report_file.resolve() == train.resolve() or report_file.name == train.name:
            raise ValueError("report_path_conflicts_with_training")
    cases = load_bench_cases(bench_file)
    if training_path is not None:
        errors = check_separation(bench_file, [training_path], cases)
        if errors:
            raise ValueError("bench_training_separation_failed")
    result = run_bench(cases, predictor)
    report = {"schema": "jumi.eval-report.v1", "mode": "code_only",
              "training_performed": False, "total": result["total"],
              "passed": result["passed"], "failed": result["failed"],
              "results": result["results"]}
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True,
                                      separators=(",", ":")) + "\n", encoding="utf-8")
    return report

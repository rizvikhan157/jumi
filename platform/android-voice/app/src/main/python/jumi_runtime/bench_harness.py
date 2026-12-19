"""Bench/data harness CODE ONLY (cloud-8 Item 7). No training.

Original Jumi code. Bench cases are strictly separate from training
data: disjoint ids, bench path basename must not be a training
path/name, same resolved path refused. Loading refuses the whole
file on malformed/duplicate/unknown-shape cases. run_bench is
deterministic exact tool match and returns metadata only (never
echoes input text). No model work, no training code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class BenchCase:
    case_id: str
    input: str
    expected_tool: str

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.case_id, "input": self.input, "expected_tool": self.expected_tool}


def _basename(p: Any) -> str:
    return Path(str(p)).name


def check_separation(bench_path: Any, training_paths: Any, bench_cases: Any, training_ids: Any = None) -> list[str]:
    errors: list[str] = []
    bench_resolved = None
    try:
        bench_resolved = Path(str(bench_path)).resolve()
    except Exception:
        errors.append("bench_path_invalid")
    train_resolved: list[Path] = []
    train_names: set[str] = set()
    for tp in (training_paths or []):
        train_names.add(_basename(tp))
        try:
            train_resolved.append(Path(str(tp)).resolve())
        except Exception:
            errors.append("training_path_invalid")
    if bench_resolved is not None and bench_resolved in train_resolved:
        errors.append("bench_path_is_training_path")
    if _basename(bench_path) in train_names and bench_path is not None:
        # Same basename as a training file is refused even in another dir,
        # unless it is literally the same file already flagged above.
        if bench_resolved not in train_resolved:
            errors.append("bench_basename_collides_with_training")
    if training_ids:
        train_id_set = set(training_ids)
        for c in (bench_cases or []):
            cid = c.case_id if isinstance(c, BenchCase) else str(c.get("id", ""))
            if cid in train_id_set:
                errors.append("bench_id_overlaps_training:" + cid)
    return errors


def load_bench_cases(path: Any) -> list[BenchCase]:
    text = Path(str(path)).read_text(encoding="utf-8")
    data = json.loads(text)
    if isinstance(data, dict) and "cases" in data:
        raw = data["cases"]
    elif isinstance(data, list):
        raw = data
    else:
        raise ValueError("bench_file_shape_invalid")
    if not isinstance(raw, list):
        raise ValueError("bench_cases_not_list")
    cases: list[BenchCase] = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError("bench_case_not_object:" + str(i))
        extra = set(item) - {"id", "input", "expected_tool"}
        if extra:
            raise ValueError("bench_case_unknown_fields:" + ",".join(sorted(extra)))
        cid = item.get("id")
        inp = item.get("input")
        exp = item.get("expected_tool")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError("bench_case_id_invalid:" + str(i))
        if cid in seen:
            raise ValueError("bench_case_duplicate_id:" + cid)
        seen.add(cid)
        if not isinstance(inp, str) or not inp.strip():
            raise ValueError("bench_case_input_invalid:" + cid)
        if not isinstance(exp, str) or not exp.strip():
            raise ValueError("bench_case_expected_tool_invalid:" + cid)
        cases.append(BenchCase(case_id=cid, input=inp, expected_tool=exp))
    return cases


def load_training_ids(path: Any) -> list[str]:
    text = Path(str(path)).read_text(encoding="utf-8")
    data = json.loads(text)
    ids: list[str] = []
    if isinstance(data, dict) and "cases" in data:
        raw = data["cases"]
    elif isinstance(data, list):
        raw = data
    elif isinstance(data, dict) and "ids" in data:
        raw = data["ids"]
        if isinstance(raw, list):
            return [str(x) for x in raw]
        raise ValueError("training_ids_invalid")
    else:
        raise ValueError("training_file_shape_invalid")
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            ids.append(item["id"])
        elif isinstance(item, str):
            ids.append(item)
    return ids


def run_bench(cases: Any, predictor: Callable[[str], str]) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    passed = 0
    for c in (cases or []):
        if isinstance(c, BenchCase):
            cid, inp, exp = c.case_id, c.input, c.expected_tool
        elif isinstance(c, dict):
            cid, inp, exp = str(c.get("id", "")), str(c.get("input", "")), str(c.get("expected_tool", ""))
        else:
            continue
        try:
            actual = predictor(inp)
        except Exception:
            actual = ""
        if not isinstance(actual, str):
            actual = ""
        ok = actual == exp
        if ok:
            passed += 1
        results.append({"id": cid, "expected_tool": exp, "actual_tool": actual, "ok": ok})
    total = len(results)
    return {"total": total, "passed": passed, "failed": total - passed, "results": results}

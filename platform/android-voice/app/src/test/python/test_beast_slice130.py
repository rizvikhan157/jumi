"""Slice 130 tests: bench/data harness code only (cloud-8 Item 7).

No training, no model work. Bench strictly separate from training.
Base b9b367f.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.bench_harness import (
    BenchCase, check_separation, load_bench_cases, load_training_ids, run_bench,
)


def _bench_path():
    return Path(__file__).resolve().parent / "bench_cases.json"


def test_load_shipped_bench_cases():
    cases = load_bench_cases(_bench_path())
    assert len(cases) == 5
    ids = [c.case_id for c in cases]
    assert len(ids) == len(set(ids))
    assert all(c.expected_tool for c in cases)
    assert all(c.input for c in cases)


def test_load_refuses_malformed_whole_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"cases": [
        {"id": "x1", "input": "hi", "expected_tool": "word_count"},
        {"id": "x1", "input": "dup", "expected_tool": "word_count"},
    ]}), encoding="utf-8")
    try:
        load_bench_cases(bad)
        raise AssertionError("duplicate should refuse")
    except ValueError as exc:
        assert "duplicate" in str(exc)
    bad2 = tmp_path / "bad2.json"
    bad2.write_text(json.dumps([{"id": "y1", "input": "hi", "expected_tool": "word_count", "extra": 1}]), encoding="utf-8")
    try:
        load_bench_cases(bad2)
        raise AssertionError("unknown field should refuse")
    except ValueError as exc:
        assert "unknown" in str(exc)
    bad3 = tmp_path / "bad3.json"
    bad3.write_text(json.dumps({"nope": []}), encoding="utf-8")
    try:
        load_bench_cases(bad3)
        raise AssertionError("shape should refuse")
    except ValueError:
        pass


def test_separation_enforced_path_and_ids(tmp_path):
    bench = tmp_path / "bench_cases.json"
    bench.write_text(json.dumps({"cases": [{"id": "b1", "input": "hi", "expected_tool": "word_count"}]}), encoding="utf-8")
    train = tmp_path / "training_cases.json"
    train.write_text(json.dumps({"cases": [{"id": "t1", "input": "hi", "expected_tool": "word_count"}]}), encoding="utf-8")
    cases = load_bench_cases(bench)
    assert check_separation(bench, [train], cases, ["t1"]) == []
    # Same path refused
    assert "bench_path_is_training_path" in check_separation(bench, [bench], cases)
    # Same basename in another dir refused
    other = tmp_path / "sub" / "bench_cases.json"
    assert any("basename" in e for e in check_separation(other, [bench], cases))
    # Overlapping id refused
    errs = check_separation(bench, [train], cases, ["b1"])
    assert any("overlaps" in e for e in errs)
    # Real shipped bench vs a tmp training file with disjoint ids passes.
    real_cases = load_bench_cases(_bench_path())
    assert check_separation(_bench_path(), [train], real_cases, load_training_ids(train)) == []


def test_run_bench_deterministic_metadata_only():
    cases = load_bench_cases(_bench_path())
    def predictor(text):
        if "notes" in text and "list" in text:
            return "local_file_note_list"
        if "photos" in text:
            return "local_photo_list"
        if "link" in text:
            return "browser_open_url"
        if "note" in text and "write" in text:
            return "local_file_note_write"
        return "word_count"
    report = run_bench(cases, predictor)
    assert report["total"] == 5
    assert report["passed"] == 5
    assert report["failed"] == 0
    # Metadata only: no input echo in report.
    assert "count words in hello world" not in json.dumps(report)
    for row in report["results"]:
        assert set(row.keys()) == {"id", "expected_tool", "actual_tool", "ok"}
    # Deterministic repeat
    assert run_bench(cases, predictor) == report
    # A nowrong predictor fails honestly
    report2 = run_bench(cases, lambda t: "word_count")
    assert report2["passed"] == 1
    assert report2["failed"] == 4

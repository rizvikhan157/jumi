"""Slice 133: synthetic-only training loaders and metadata eval reports."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from jumi_runtime.training_pipeline import load_synthetic_training_examples, validate_training_bench_separation, generate_eval_report
from jumi_runtime.bench_harness import load_bench_cases

BENCH = Path(__file__).resolve().parent / "bench_cases.json"

def _row(i="syn-1", source="synthetic", lang="bn"):
    return {"id":i,"input":"নোট খুঁজ","target":"local_file_note_search","language":lang,"source":source}

def test_loads_only_explicit_synthetic_examples(tmp_path):
    f=tmp_path/"synthetic.jsonl"; f.write_text(json.dumps(_row(), ensure_ascii=False)+"\n", encoding="utf-8")
    rows=load_synthetic_training_examples(f, bench_path=BENCH)
    assert len(rows)==1 and rows[0]["source"]=="synthetic"

def test_refuses_unknown_or_non_synthetic_rows(tmp_path):
    for row in (_row(source="web"), {**_row(),"extra":1}, _row(lang="xx")):
        f=tmp_path/"train.jsonl"; f.write_text(json.dumps(row), encoding="utf-8")
        try: load_synthetic_training_examples(f, bench_path=BENCH)
        except ValueError: pass
        else: raise AssertionError("unsafe training row accepted")

def test_bench_and_training_id_separation(tmp_path):
    f=tmp_path/"train.jsonl"; f.write_text(json.dumps(_row("bench-word-count-1")), encoding="utf-8")
    rows=load_synthetic_training_examples(f, bench_path=BENCH)
    assert "bench_id_overlaps_training:bench-word-count-1" in validate_training_bench_separation(f, BENCH, rows, load_bench_cases(BENCH))

def test_eval_report_is_deterministic_metadata_only(tmp_path):
    out=tmp_path/"eval.json"
    def predict(text):
        if "photos" in text: return "local_photo_list"
        if "notes" in text: return "local_file_note_list"
        if "link" in text: return "browser_open_url"
        if "write" in text: return "local_file_note_write"
        return "word_count"
    a=generate_eval_report(BENCH, out, predict)
    b=generate_eval_report(BENCH, out, predict)
    assert a==b and a["total"]==5 and a["passed"]==5
    saved=out.read_text(encoding="utf-8")
    assert "count words in hello world" not in saved
    assert '"training_performed":false' in saved

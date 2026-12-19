"""Slice 126 tests: hash-chain audit log (cloud-8 Item 3).

Metadata only. Base: feat HEAD b9b367f. main untouched.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.audit_chain import GENESIS_HASH, AuditChainLog, verify_rows
from jumi_runtime.observability import HashChainSink, RingBufferSink


def test_chain_genesis_and_verify_ok():
    log = AuditChainLog()
    assert log.head_hash() == GENESIS_HASH
    assert log.verify()["ok"] is True
    r1 = log.append("turn.start", {"tool": "word_count", "count": 2}, timestamp="t1")
    r2 = log.append("tool.executed", {"tool": "word_count", "status": "succeeded"}, timestamp="t2")
    assert r1["seq"] == 1 and r1["prev_hash"] == GENESIS_HASH
    assert r2["seq"] == 2 and r2["prev_hash"] == r1["hash"]
    assert len(r1["hash"]) == 64 and len(r2["hash"]) == 64
    assert log.verify() == {"ok": True, "reason": "ok", "count": 2, "bad_seq": None}
    assert log.head_hash() == r2["hash"]


def test_tamper_detection_all_kinds():
    log = AuditChainLog()
    log.append("a", {"tool": "word_count"}, timestamp="t1")
    log.append("b", {"tool": "send_note"}, timestamp="t2")
    log.append("c", {"tool": "word_count"}, timestamp="t3")
    rows = log.rows()
    # field tamper
    bad = copy.deepcopy(rows); bad[1]["fields"]["tool"] = "evil"
    assert verify_rows(bad)["ok"] is False
    assert verify_rows(bad)["reason"] == "hash_mismatch"
    # seq gap / reorder
    bad2 = copy.deepcopy(rows); bad2[1], bad2[2] = bad2[2], bad2[1]
    assert verify_rows(bad2)["ok"] is False
    # prev mismatch
    bad3 = copy.deepcopy(rows); bad3[2]["prev_hash"] = "f" * 64
    assert verify_rows(bad3)["ok"] is False
    # duplicate
    bad4 = copy.deepcopy(rows); bad4.append(copy.deepcopy(rows[-1]))
    assert verify_rows(bad4)["ok"] is False
    # hash tamper
    bad5 = copy.deepcopy(rows); bad5[0]["hash"] = "0" * 64
    assert verify_rows(bad5)["ok"] is False


def test_sensitive_fields_refused_and_redacted():
    log = AuditChainLog()
    for bad_fields in ({"password": "x"}, {"note_text_body": "hi"}, {"data": {"nested": 1}}, {"items": [1, 2]}):
        try:
            log.append("evt", bad_fields)
            raise AssertionError("should refuse %r" % (bad_fields,))
        except ValueError:
            pass
    assert log.count() == 0
    # Long strings truncated to bound, never stored whole.
    r = log.append("evt", {"tool": "x" * 500})
    assert len(r["fields"]["tool"]) == 256


def test_jsonl_roundtrip_and_tampered_file_refused(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditChainLog(path)
    log.append("turn.start", {"agent": "chat"}, timestamp="t1")
    log.append("tool.executed", {"tool": "word_count"}, timestamp="t2")
    reopened = AuditChainLog(path)
    assert reopened.count() == 2
    assert reopened.verify()["ok"] is True
    assert reopened.head_hash() == log.head_hash()
    reopened.append("turn.end", {"agent": "chat"}, timestamp="t3")
    assert AuditChainLog.load_rows_from(path)[-1]["seq"] == 3
    # Tamper the file: reopening must refuse.
    lines = path.read_text().splitlines()
    lines[0] = lines[0].replace("chat", "evilx")
    path.write_text("\n".join(lines) + "\n")
    try:
        AuditChainLog(path)
        raise AssertionError("tampered chain should refuse")
    except ValueError as exc:
        assert "tampered" in str(exc)


def test_hash_chain_sink_integration():
    inner = RingBufferSink()
    chain = AuditChainLog()
    sink = HashChainSink(inner=inner, chain=chain, timestamp="ts")
    sink.emit("info", "tool.executed", tool="word_count", status="succeeded")
    sink.emit("info", "turn.start", agent="chat")
    assert inner.count() == 2
    assert chain.count() == 2
    assert sink.verify_chain()["ok"] is True
    assert chain.rows()[0]["event"] == "tool.executed"
    # A bad field must not crash the turn (sink swallows chain errors).
    sink.emit("info", "bad.event", password="nope")
    assert inner.count() == 3
    assert chain.count() == 2

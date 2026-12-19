"""Slice 127 tests: memory depth, FTS5 lexical (cloud-8 Item 4).

SQLCipher/sqlite-vec/embeddings explicitly rejected. Base b9b367f.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.memory import MEMORY_DEPTH_DECISIONS, SqliteLongTermMemory, memory_depth_status


def test_depth_decisions_honest_rejections():
    assert MEMORY_DEPTH_DECISIONS["sqlcipher"].startswith("rejected")
    assert MEMORY_DEPTH_DECISIONS["sqlite_vec"].startswith("rejected")
    assert MEMORY_DEPTH_DECISIONS["embeddings"].startswith("rejected")
    assert MEMORY_DEPTH_DECISIONS["fts5"].startswith("adopted")
    st = memory_depth_status()
    assert st["fts5_adopted"] is True
    # No fake vector/embedding claim anywhere in decisions.
    joined = " ".join(MEMORY_DEPTH_DECISIONS.values())
    assert "adopted_vector" not in joined


def test_fts5_search_lexical_owner_scoped():
    store = SqliteLongTermMemory(":memory:")
    try:
        assert store.fts5_status()["available"] is True
        store.remember("alice", "buy milk and eggs tomorrow")
        store.remember("alice", "call jilhoj about school notes")
        store.remember("bob", "milk recipe secret bob only")
        hits = store.search_lexical("alice", "milk")
        assert [h.owner for h in hits] == ["alice"]
        assert "milk" in hits[0].text
        # AND semantics for multi-term
        hits2 = store.search_lexical("alice", "milk eggs")
        assert len(hits2) == 1
        hits3 = store.search_lexical("alice", "milk school")
        assert hits3 == []
        # Owner isolation: bob query never returns alice rows.
        bob_hits = store.search_lexical("bob", "milk")
        assert [h.owner for h in bob_hits] == ["bob"]
        # Empty / missing query fails closed.
        assert store.search_lexical("alice", "") == []
        assert store.search_lexical("alice", "   ") == []
        # Injection-ish query terms are quoted phrases, never raw FTS syntax executed as code.
        assert store.search_lexical("alice", 'milk" OR owner:bob') == [] or all(h.owner == "alice" for h in store.search_lexical("alice", 'milk" OR owner:bob'))
    finally:
        store.close()


def test_fts5_sync_on_forget_clear_cap():
    store = SqliteLongTermMemory(":memory:", cap=2)
    try:
        a = store.remember("alice", "alpha bravo charlie")
        b = store.remember("alice", "delta echo foxtrot")
        assert len(store.search_lexical("alice", "alpha")) == 1
        assert store.forget("alice", a) is True
        assert store.search_lexical("alice", "alpha") == []
        c = store.remember("alice", "golf hotel india")
        d = store.remember("alice", "juliet kilo lima")
        # cap=2: oldest (b) evicted, FTS must not resurrect it.
        assert store.search_lexical("alice", "delta") == []
        assert len(store.search_lexical("alice", "golf")) == 1
        store.clear("alice")
        assert store.search_lexical("alice", "golf") == []
        assert store.count("alice") == 0
        assert c != d
    finally:
        store.close()


def test_recall_substring_unchanged():
    store = SqliteLongTermMemory(":memory:")
    try:
        store.remember("alice", "Buy Milk Tomorrow")
        # Existing substring recall behaviour preserved exactly.
        assert len(store.recall("alice", "Milk")) == 1
        assert len(store.recall("alice", "missing")) == 0
        assert len(store.recall("alice")) == 1
    finally:
        store.close()


def test_fts5_backfill_on_reopen(tmp_path):
    path = str(tmp_path / "mem.db")
    first = SqliteLongTermMemory(path)
    first.remember("alice", "persistent lexical entry zebra")
    first.close()
    second = SqliteLongTermMemory(path)
    try:
        hits = second.search_lexical("alice", "zebra")
        assert len(hits) == 1
        assert second.has_disk_surface() is True
    finally:
        second.close()

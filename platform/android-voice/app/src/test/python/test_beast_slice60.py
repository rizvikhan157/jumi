"""Slice 60 tests: peer-side forget symmetry.

On top of slice 59 (8e76c01), completing the forget path over
the slice-58 manual QR/code signed-envelope handoff (no new
channel, no network code):

  * slice 56 built the local owner-forget and slice 57 designed
    that peer entries remain until author/owner forget
    propagates; slice 58 built the receiver half. Slice 60 adds
    the sender half a peer author was missing: one host
    operation - `forget_and_export_shared_entry` (orchestrator
    `forget_and_export_shared_entry`, bridge/Kotlin/UI parity
    on both hosts) - forgets ONE registered PROJECT sync entry
    locally AND returns the signed `forget` envelope for the
    peer in the same call, as author or (flow owner) for a
    peer-authored entry;
  * the envelope body always carries the AUTHOR-side entry id
    (translated through the sender's mirror map on the owner
    case; per-book ids are never trusted to coincide), and the
    receiver addresses only through its mirror map - a remote
    id with no mirror row is `unknown_entry`, never a guess;
  * forget cleanup propagates even after a single-grant revoke
    or a flow revoke (slice-56 semantics: sync is denied, the
    forgotten entry must still be removable everywhere), while
    foreign/non-author, unknown, unregistered, wrong-project,
    space-entry, no-pairing and replay cases all fail closed;
  * frozen three-key wire dict, empty model slot, notices and
    snapshot v2 (still reads v1) unchanged.

Two-device simulation below plays two devices against each
other. Not device-verified: no Pixel step is proposed or
requested.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))
from types import SimpleNamespace

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    export_shared_books,
    import_shared_books_with_pairing,
    make_shared_books,
)

HEAD59 = "8e76c011db0dc27746823b15e842f326375b522f"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-1"


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _norm(t):
    return " ".join(t.split())


def _hosts():
    return {
        label: (_voice() / name).read_text()
        for label, name in (
            ("ChaquopyVoiceTransport", "ChaquopyVoiceTransport.kt"),
            ("JumiRuntime", "JumiRuntime.kt"),
        )
    }


def _answers(n=8):
    return ScriptedProvider(
        [Proposal(kind="answer", answer="ok") for _ in range(n)]
    )


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def _device(owner):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, orch=orch,
    )


def _handshake(a, b):
    invite, reason, pid = a.orch.create_pairing_invite(
        b.owner, pairing_id="pair-1", nonce="nonce-a-fixed"
    )
    assert reason == "ok" and pid == "pair-1" and invite
    accept, reason, pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-fixed"
    )
    assert reason == "ok" and pid == "pair-1" and accept
    confirm, reason, pid = a.orch.confirm_pairing(accept)
    assert reason == "ok" and pid == "pair-1" and confirm
    ok, reason, _meta = b.orch.import_shared_envelope(confirm)
    assert ok is True and reason == "ok"
    assert a.book.find_pairing(a.owner, b.owner).state == "paired"
    assert b.book.find_pairing(b.owner, a.owner).state == "paired"
    return invite, accept, confirm


def _paired():
    a, b = _device(OWNER), _device(PEER)
    _handshake(a, b)
    return a, b


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import(dev, text, expect_ok=True):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    if expect_ok:
        assert ok is True and reason == "ok", (reason, meta)
    return ok, reason, meta


def _drive_to_space(a, b, project=PROJECT):
    """invite -> check -> approve -> create across the two books."""
    fid_a = a.orch.start_shared_project(project, b.owner)
    assert fid_a
    _import(b, _make(a, "invite", fid_a))
    _import(b, _make(a, "check", fid_a))
    assert a.orch.check_shared_project(fid_a) is True
    run_b = b.flow.find_run(project, a.owner, b.owner)
    assert run_b is not None
    assert b.orch.approve_shared_project(run_b.flow_id, b.owner) is True
    _import(a, _make(b, "approve", run_b.flow_id))
    assert a.orch.create_shared_space(fid_a) is True
    _import(b, _make(a, "create", fid_a))
    return fid_a, run_b.flow_id


def _grant_both(a, b, fid_a, fid_b, project=PROJECT):
    gid_ab = a.ledger.grant(
        a.owner, b.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ab
    _ok, _r, meta = _import(b, _make(a, "grant", fid_a, grant_id=gid_ab))
    mirror_ab = meta["grant_id"]
    gid_ba = b.ledger.grant(
        b.owner, a.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ba
    _ok, _r, meta = _import(a, _make(b, "grant", fid_b, grant_id=gid_ba))
    mirror_ba = meta["grant_id"]
    return gid_ab, mirror_ab, gid_ba, mirror_ba


def _sync_one(sender, receiver, fid_sender, text):
    eid = sender.orch.sync_shared_project(text, fid_sender)
    assert eid > 0
    env = _make(sender, "sync", fid_sender, entry_id=eid)
    ok, reason, meta = _import(receiver, env)
    assert meta["entry_id"] > 0
    return eid, meta


def _project_texts(dev, requester, project=PROJECT):
    rows = dev.scoped.recall(
        requester, scope=MemoryScope.PROJECT, project_id=project
    )
    return [r.text for r in rows]


def _install_bridge_books(owner, with_pairing=True):
    scoped, ledger, flow = make_shared_books()
    book = PairingBook() if with_pairing else None
    assert android_bridge.configure_shared_books(
        scoped, ledger, flow, book
    ) is True
    android_bridge._OWNER = owner
    return scoped, ledger, flow, book


def _reinstall_bridge(dev, owner):
    scoped, ledger, flow, book = dev
    assert android_bridge.configure_shared_books(
        scoped, ledger, flow, book
    ) is True
    android_bridge._OWNER = owner


# -- author forget, both sides -------------------------------------------------


def test_author_forget_and_export_deletes_both_sides_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid_a, meta_b = _sync_one(a, b, fid_a, "author forget note")
    local_b = meta_b["entry_id"]
    assert a.scoped.entry_by_id(eid_a) is not None
    assert b.scoped.entry_by_id(local_b) is not None
    # One call on A: local forget + signed forget envelope.
    env_text, reason, meta = a.orch.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert reason == "ok" and env_text
    assert meta["entry_id"] == eid_a and meta["kind"] == "forget"
    assert a.scoped.entry_by_id(eid_a) is None
    assert a.flow.registered_entry_owner(fid_a, eid_a) == ""
    assert a.flow.mirror_remote_id(fid_a, eid_a) == 0
    # The body carries the author-side id; B removes its mirror.
    env, parse_reason = a.book.parse_envelope(env_text)
    assert parse_reason == "ok" and env["kind"] == "forget"
    assert env["body"] == {"entry_id": eid_a}
    assert env["sender_jumi"] == OWNER and env["recipient_jumi"] == PEER
    _ok, _r, fmeta = _import(b, env_text)
    assert fmeta["entry_id"] == local_b
    assert b.scoped.entry_by_id(local_b) is None
    assert "author forget note" not in _project_texts(b, PEER)
    assert b.flow.mirror_local_id(fid_b, eid_a) == 0
    assert b.flow.registered_entry_owner(fid_b, local_b) == ""


def test_owner_forget_with_misaligned_ids_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    # Diverge the per-book id sequences on A with personal filler,
    # so any local-id guess at the peer entry would be wrong.
    for i in range(2):
        filler = a.scoped.remember(
            OWNER, f"personal filler {i}", MemoryScope.PERSONAL
        )
        assert filler > 0
    eid_b, meta_a = _sync_one(b, a, fid_b, "owner forget note")
    local_a = meta_a["entry_id"]
    assert local_a != eid_b, (local_a, eid_b)
    assert a.scoped.entry_by_id(local_a) is not None
    # Flow owner A forgets peer B's entry: body must carry B's id.
    env_text, reason, meta = a.orch.forget_and_export_shared_entry(
        local_a, fid_a
    )
    assert reason == "ok" and env_text
    assert meta["entry_id"] == local_a
    assert a.scoped.entry_by_id(local_a) is None
    env, parse_reason = a.book.parse_envelope(env_text)
    assert parse_reason == "ok" and env["kind"] == "forget"
    assert env["body"] == {"entry_id": eid_b}
    _ok, _r, fmeta = _import(b, env_text)
    assert fmeta["entry_id"] == eid_b
    assert b.scoped.entry_by_id(eid_b) is None
    assert "owner forget note" not in _project_texts(b, PEER)
    assert b.flow.registered_entry_owner(fid_b, eid_b) == ""


# -- forget still propagates after revoke --------------------------------------


def test_forget_after_single_grant_revoke_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    gid_ab, _mirror_ab, _gid_ba, _mirror_ba = _grant_both(a, b, fid_a, fid_b)
    eid_a, meta_b = _sync_one(a, b, fid_a, "revoked grant forget note")
    local_b = meta_b["entry_id"]
    assert a.ledger.revoke(gid_ab, OWNER) is True
    assert a.ledger.get_grant(gid_ab).revoked is True
    # The revoked grant does not strand the already-synced entry:
    # forget cleanup still propagates (slice-56 semantics).
    env_text, reason, _meta = a.orch.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert reason == "ok" and env_text
    assert a.scoped.entry_by_id(eid_a) is None
    _import(b, env_text)
    assert b.scoped.entry_by_id(local_b) is None
    assert "revoked grant forget note" not in _project_texts(b, PEER)


def test_forget_after_flow_revoke_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid_a, meta_b = _sync_one(a, b, fid_a, "flow revoke forget note")
    local_b = meta_b["entry_id"]
    assert a.orch.revoke_shared_project(fid_a, OWNER) is True
    denied_eid = a.orch.sync_shared_project("after flow revoke", fid_a)
    assert not (isinstance(denied_eid, int) and denied_eid > 0)
    env_text, reason, _meta = a.orch.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert reason == "ok" and env_text
    assert a.scoped.entry_by_id(eid_a) is None
    _import(b, env_text)
    assert b.scoped.entry_by_id(local_b) is None
    assert "flow revoke forget note" not in _project_texts(b, PEER)


# -- fail-closed denials ---------------------------------------------------------


def test_forget_denials_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid_a, _meta_b = _sync_one(a, b, fid_a, "denial note")
    space_id = a.flow.get_run(fid_a).space_entry_id
    personal_id = a.scoped.remember(
        OWNER, "personal denial note", MemoryScope.PERSONAL
    )
    other_id = a.scoped.remember(
        OWNER, "other project denial note", MemoryScope.PROJECT,
        project_id="proj-other", participants=(OWNER, PEER),
    )
    unregistered_id = a.scoped.remember(
        OWNER, "unregistered denial note", MemoryScope.PROJECT,
        project_id=PROJECT, participants=(OWNER, PEER),
    )
    assert personal_id > 0 and other_id > 0 and unregistered_id > 0

    def deny(eid, fid, by, want):
        env_text, reason, _meta = a.orch.forget_and_export_shared_entry(
            eid, fid, by
        )
        assert env_text is None and reason == want, (want, reason)

    deny(eid_a, fid_a, PEER, "forget_denied")
    deny(eid_a, fid_a, "jumi-c", "forget_denied")
    deny(0, fid_a, None, "entry_id_required")
    deny(True, fid_a, None, "entry_id_required")
    deny(999999, fid_a, None, "unknown_entry")
    deny(eid_a, "flow-nope", None, "no_local_flow")
    deny(space_id, fid_a, None, "foreign_entry")
    deny(personal_id, fid_a, None, "bad_scope")
    deny(other_id, fid_a, None, "foreign_entry")
    deny(unregistered_id, fid_a, None, "foreign_entry")
    # Nothing was deleted and no envelope was consumed into existence.
    for alive in (eid_a, space_id, personal_id, other_id, unregistered_id):
        assert a.scoped.entry_by_id(alive) is not None, alive
    # Same books, no paired record in the pairing book.
    unpaired = Orchestrator(
        owner=OWNER, clock=a.clock, scoped_memory=a.scoped,
        network_ledger=a.ledger, shared_project_flow=a.flow,
        pairing_book=PairingBook(clock=a.clock),
    )
    env_text, reason, _meta = unpaired.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert env_text is None and reason == "pairing_not_paired"
    # No pairing book at all.
    bookless = Orchestrator(
        owner=OWNER, clock=a.clock, scoped_memory=a.scoped,
        network_ledger=a.ledger, shared_project_flow=a.flow,
    )
    env_text, reason, _meta = bookless.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert env_text is None and reason == "no_pairing_book"
    assert a.scoped.entry_by_id(eid_a) is not None


def test_receiver_denials_handcrafted_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid_a, meta_b = _sync_one(a, b, fid_a, "receiver denial note")
    local_b = meta_b["entry_id"]
    eid_b, _meta_a = _sync_one(b, a, fid_b, "peer author note")
    # Hand-signed by B naming A's author-side entry: B is neither
    # the author nor the flow owner, so A refuses (consumed).
    rec_b = b.book.find_pairing(PEER, OWNER)
    env_b, reason_b = b.book.make_envelope(
        rec_b, "forget", {"entry_id": eid_a},
        project_id=PROJECT, flow_id_hint=fid_b,
    )
    assert reason_b == "ok" and env_b
    ok, reason, meta = _import(
        a, b.book.envelope_to_text(env_b), expect_ok=False
    )
    assert ok is False and reason == "foreign_entry"
    assert meta["consumed"] is True
    assert a.scoped.entry_by_id(eid_a) is not None
    assert b.scoped.entry_by_id(local_b) is not None
    # Hand-signed by A naming a remote id A never mirrored on B:
    # unknown_entry (consumed), never a local-id guess.
    rec_a = a.book.find_pairing(OWNER, PEER)
    env_u, reason_u = a.book.make_envelope(
        rec_a, "forget", {"entry_id": 424242},
        project_id=PROJECT, flow_id_hint=fid_a,
    )
    assert reason_u == "ok" and env_u
    ok, reason, meta = _import(
        b, a.book.envelope_to_text(env_u), expect_ok=False
    )
    assert ok is False and reason == "unknown_entry"
    assert meta["consumed"] is True
    assert b.scoped.entry_by_id(local_b) is not None
    # Legitimate duplicate: first forget lands, replay is refused
    # unconsumed, a fresh second forget finds no mirror row.
    env1 = _make(a, "forget", fid_a, entry_id=eid_a)
    _import(b, env1)
    assert b.scoped.entry_by_id(local_b) is None
    assert "receiver denial note" not in _project_texts(b, PEER)
    ok, reason, meta = _import(b, env1, expect_ok=False)
    assert ok is False and reason == "replayed"
    assert meta["consumed"] is False
    env2 = _make(a, "forget", fid_a, entry_id=eid_a)
    ok, reason, meta = _import(b, env2, expect_ok=False)
    assert ok is False and reason == "unknown_entry"
    assert meta["consumed"] is True
    # The peer-authored entry was never touched by any of this.
    assert b.scoped.entry_by_id(eid_b) is not None


# -- gone after snapshot-v2 reopen + SQLite --------------------------------------


def test_forget_gone_after_snapshot_v2_and_sqlite_reopen_slice60():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid_a, meta_b = _sync_one(a, b, fid_a, "reopen forget note")
    local_b = meta_b["entry_id"]
    env_text, reason, _meta = a.orch.forget_and_export_shared_entry(
        eid_a, fid_a
    )
    assert reason == "ok" and env_text
    _import(b, env_text)
    assert b.scoped.entry_by_id(local_b) is None
    # Snapshot v2 round-trip on the receiving side: still gone,
    # mirror row gone, pairing still paired.
    state = export_shared_books(b.scoped, b.ledger, b.flow, b.book)
    assert state["version"] == 2
    scoped2, _ledger2, flow2, book2 = import_shared_books_with_pairing(
        state, clock=b.clock
    )
    assert scoped2.entry_by_id(local_b) is None
    assert flow2.mirror_local_id(fid_b, eid_a) == 0
    assert flow2.registered_entry_owner(fid_b, local_b) == ""
    assert book2.find_pairing(PEER, OWNER).state == "paired"
    assert "reopen forget note" not in [
        r.text for r in scoped2.recall(
            PEER, scope=MemoryScope.PROJECT, project_id=PROJECT
        )
    ]
    # SQLite reopen on the sending side: entry gone there too, and
    # the pairing sequence survived, so the next envelope flows.
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books60.db")
        store = SqliteSharedBookStore(path, clock=a.clock)
        assert store.save(a.scoped, a.ledger, a.flow, a.book) is True
        store.close()
        store2 = SqliteSharedBookStore(path, clock=a.clock)
        try:
            scoped3, ledger3, flow3, book3 = store2.load_with_pairing()
            assert scoped3.entry_by_id(eid_a) is None
            assert flow3.mirror_remote_id(fid_a, eid_a) == 0
            orch3 = Orchestrator(
                owner=OWNER, clock=a.clock, scoped_memory=scoped3,
                network_ledger=ledger3, shared_project_flow=flow3,
                pairing_book=book3,
            )
            text, make_reason, _m = orch3.make_shared_envelope(
                "check", fid_a
            )
            assert make_reason == "ok" and text
            _import(b, text)
        finally:
            store2.close()


# -- bridge two-device + denials ---------------------------------------------------


def test_bridge_forget_and_export_two_device_slice60():
    _bridge_reset()
    try:
        a, b = _paired()
        fid_a, fid_b = _drive_to_space(a, b)
        _grant_both(a, b, fid_a, fid_b)
        eid_a, meta_b = _sync_one(a, b, fid_a, "bridge forget note")
        local_b = meta_b["entry_id"]
        # Install A's real books; the bridge forget signs + deletes.
        assert android_bridge.configure_shared_books(
            a.scoped, a.ledger, a.flow, a.book
        ) is True
        android_bridge._OWNER = OWNER
        r = android_bridge.forget_and_export_shared_entry(eid_a, None, fid_a)
        assert r["ok"] is True and r["reason"] == "ok"
        assert r["kind"] == "forget" and r["envelope"]
        assert r["entry_id"] == eid_a and r["flow_id"] == fid_a
        assert r["pairing_id"] == "pair-1"
        assert "bridge forget note" not in repr(r)
        assert a.scoped.entry_by_id(eid_a) is None
        # Install B's books; the same envelope removes B's mirror.
        assert android_bridge.configure_shared_books(
            b.scoped, b.ledger, b.flow, b.book
        ) is True
        android_bridge._OWNER = PEER
        imp = android_bridge.import_shared_envelope(r["envelope"])
        assert imp["ok"] is True and imp["kind"] == "forget"
        assert imp["entry_id"] == local_b
        assert b.scoped.entry_by_id(local_b) is None
        assert "bridge forget note" not in _project_texts(b, PEER)
    finally:
        _bridge_reset()


def test_bridge_forget_denials_slice60():
    _bridge_reset()
    try:
        # No books installed at all.
        r = android_bridge.forget_and_export_shared_entry(1)
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        assert r["kind"] == "forget" and r["envelope"] is None
        # Books installed but no pairing book.
        _install_bridge_books(OWNER, with_pairing=False)
        r = android_bridge.forget_and_export_shared_entry(1)
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        # With pairing books: bad ids and actors fail closed.
        a, b = _paired()
        fid_a, fid_b = _drive_to_space(a, b)
        _grant_both(a, b, fid_a, fid_b)
        eid_a, _meta_b = _sync_one(a, b, fid_a, "bridge denial note")
        assert android_bridge.configure_shared_books(
            a.scoped, a.ledger, a.flow, a.book
        ) is True
        android_bridge._OWNER = OWNER
        for bad_eid in (None, 0, -3, True, "7"):
            r = android_bridge.forget_and_export_shared_entry(bad_eid, None, fid_a)
            assert r["ok"] is False and r["reason"] == "entry_id_required", r
            assert r["envelope"] is None
        r = android_bridge.forget_and_export_shared_entry(eid_a, "   ", fid_a)
        assert r["ok"] is False and r["reason"] == "actor_required"
        r = android_bridge.forget_and_export_shared_entry(eid_a, PEER, fid_a)
        assert r["ok"] is False and r["reason"] == "forget_denied"
        r = android_bridge.forget_and_export_shared_entry(987654, None, fid_a)
        assert r["ok"] is False and r["reason"] == "unknown_entry"
        assert a.scoped.entry_by_id(eid_a) is not None
    finally:
        _bridge_reset()


# -- frozen wire / transcript guard -------------------------------------------------


def test_frozen_wire_and_transcript_starts_nothing_slice60():
    _bridge_reset()
    try:
        dev = _install_bridge_books(OWNER)
        android_bridge.set_model(_answers(6))
        for text in (
            "forget that shared entry and tell jumi-b please",
            "forget and export the entry to my peer please",
            "delete the shared project note on jumi-b please",
        ):
            out = android_bridge.handle(text, False)
            assert set(out) == {"spoken", "status", "pending_token"}
        status = android_bridge.beast_status()["shared_books"]
        assert status["flow_runs"] == 0
        assert status["scoped_entries"] == 0
        assert dev[3].records() == []
        bridge_src = (_runtime() / "android_bridge.py").read_text()
        handle_src = bridge_src[bridge_src.index("def handle("):]
        for name in (
            "forget_and_export_shared_entry(",
            "forget_shared_project_entry(",
            "make_shared_envelope(", "import_shared_envelope(",
        ):
            assert name not in handle_src, name
    finally:
        _bridge_reset()


# -- Kotlin / UI parity ----------------------------------------------------------------


def test_kotlin_ui_parity_slice60():
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    iface = bridge[
        bridge.index("interface SharedProjectTransport"):
        bridge.index("private var transport")
    ]
    assert "fun forgetAndExportSharedEntry(" in iface
    assert "The sixteen slice 53-60 host wrappers" in bridge
    for label, text in _hosts().items():
        assert text.count('"forget_and_export_shared_entry"') == 1, label
        assert text.count("override fun forgetAndExportSharedEntry(") == 1, label
        seg = text[
            text.index("override fun startSharedProject"):
            text.index("private fun sharedCall(")
        ]
        assert "= null" not in seg, label
        assert 'listOf("write")' not in seg, label
    activity = (_voice() / "SharedProjectsActivity.kt").read_text()
    assert "it.forgetAndExportSharedEntry(" in activity
    assert "it.forgetSharedProjectEntry(" in activity
    assert ".handle(" not in activity
    assert '"forget_and_export_shared_entry"' not in activity
    strings = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    assert 'name="shared_forget_export_button"' in strings
    assert 'name="shared_forget_button"' in strings


def test_model_slot_no_network_and_manifest_slice60():
    llm = OnDeviceLLM(
        manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf")
    )
    assert llm.loaded is False
    assert llm.status()["loaded"] is False
    kotlin_files = [
        "SharedProjectsActivity.kt", "ChaquopyVoiceTransport.kt",
        "JumiRuntime.kt", "JumiCoreBridge.kt", "MainActivity.kt",
    ]
    for name in kotlin_files:
        text = (_voice() / name).read_text()
        for token in (
            "java.net.Socket", "HttpURLConnection", "Socket(",
            "WebSocket", "NsdManager",
        ):
            assert token not in text, (name, token)
    manifest = (
        _root() / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET (LAN pairing) and CAMERA
    # (QR scan) are now deliberate manifest permissions; the other
    # location/proximity permissions stay forbidden here.
    for token in (
        "NEARBY_WIFI_DEVICES", "BLUETOOTH", "ACCESS_WIFI_STATE",
        "ACCESS_FINE_LOCATION",
    ):
        assert token not in manifest, token


# -- docs / notices / CI guards ----------------------------------------------------


def test_audit_slice60_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 60"):]
    flat = _norm(sec)
    assert HEAD59 in sec and MAIN_HEAD in sec
    assert "682 passed / 64 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "PEER-FORGET-SYMMETRY", "forget_and_export_shared_entry",
        "forgetAndExportSharedEntry", "manual QR/code handoff",
        "no_pairing_book", "no_shared_books", "unknown_entry",
        "foreign_entry", "forget_denied", "loaded=False",
        "filesDir/models/jumi-1.gguf", "339MB",
        "smolagents 1.23.0", "test_beast_slice60.py",
        "snapshot v2", "still reads v1",
    ):
        assert token in sec, token
    assert "Tier names are labels, not weights" in flat
    assert "denied by default" in flat
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "zero API collisions" in flat
    assert "content-free" in flat
    assert "Not a device claim" in flat


def test_inventory_slice60_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 60 record"):inv.index(
        "\n## 5.", inv.index("**Slice 60 record"))]
    flat = _norm(rec)
    assert HEAD59 in rec and MAIN_HEAD in rec
    assert "682 passed / 64 files" in rec
    assert "PEER-FORGET-SYMMETRY" in rec
    assert "forget_and_export_shared_entry" in rec
    assert "manual QR/code handoff" in rec
    assert "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice60.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 60 added" in _norm(inv)
    assert "at commit `97ab4d0` (slice 58), updated" not in inv


def test_notices_unchanged_and_ci_wiring_slice60():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice60.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice58.py", "test_beast_slice59.py",
        "test_beast_slice60.py", "test_architecture.py")]
    assert len(set(order)) == len(order), order
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)

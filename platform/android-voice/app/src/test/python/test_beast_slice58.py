"""Slice 58 tests: signed-envelope pairing/transport implementation.

On top of slice 57 (54697d0), implementing the recorded design
exactly one channel wide - manual QR/code/file/copy handoff of
signed envelopes, no sockets, no relay, no manifest permission:

  * `pairing.py` PairingBook: pair_invite (nonce A) -> pair_accept
    (nonce B) -> signed pair_confirm; secret derived from both
    nonces + both jumi ids + pairing id, audits carry only a
    fingerprint prefix; every later envelope is one canonical
    JSON object HMAC-SHA256 signed (hmac.compare_digest) with
    per-sender sequence, epoch expiry, replay and exact-next-seq
    enforcement, all fail-closed and content-free;
  * ledger `import_grant` imports PROJECT-only mirror grants and
    the flow `receive_*` surfaces re-run every shipped gate on the
    receiving books (importing never skips a gate; only
    PROJECT-scope entries traverse);
  * snapshot v2 adds the pairing book and still reads v1 (empty
    pairing book); the 3-tuple APIs stay compatible;
  * orchestrator + bridge (`create_pairing_invite`,
    `accept_pairing_invite`, `confirm_pairing`,
    `export_shared_envelope`, `import_shared_envelope`) and both
    Kotlin hosts expose the surfaces host-invoked only - never
    from transcript text; the frozen three-key wire dict and the
    empty model slot are unchanged; no pairing book installed
    fails closed (`no_pairing_book`).

Two-book simulation below plays two devices against each other.
Not device-verified: no Pixel step is proposed or requested.
"""

import ast
import hashlib
import inspect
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
    import_shared_books,
    import_shared_books_with_pairing,
    make_shared_books,
)

HEAD57 = "54697d0d1b24a4c1e5bdea4c39d82106a69b03bd"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397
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


# -- handshake ---------------------------------------------------------------


def test_pairing_handshake_both_sides_and_fingerprint_only_audits():
    a, b = _device(OWNER), _device(PEER)
    invite, accept, confirm = _handshake(a, b)
    for text, kind in (
        (invite, "pair_invite"), (accept, "pair_accept"),
        (confirm, "pair_confirm"),
    ):
        env, reason = a.book.parse_envelope(text)
        assert reason == "ok" and env["kind"] == kind
        assert env["pairing_id"] == "pair-1"
        assert json.loads(text) == env
    assert json.loads(invite)["sig"] == ""
    assert json.loads(accept)["sig"] == ""
    assert json.loads(confirm)["sig"]
    ra = a.book.find_pairing(OWNER, PEER)
    rb = b.book.find_pairing(PEER, OWNER)
    assert ra.state == rb.state == "paired"
    assert ra.secret_fingerprint and len(ra.secret_fingerprint) == 16
    assert ra.secret_fingerprint == rb.secret_fingerprint
    assert ra._secret_hex and ra._secret_hex == rb._secret_hex
    audit_blob = json.dumps(a.book.audit_events() + b.book.audit_events())
    assert "nonce-a-fixed" not in audit_blob
    assert "nonce-b-fixed" not in audit_blob
    assert ra._secret_hex not in audit_blob
    for rec in (ra, rb):
        public = rec.public_dict()
        assert public["secret_fingerprint"] == ra.secret_fingerprint
        for key in public:
            assert "secret_hex" not in key and "nonce" not in key
    # A third device is not the invite's recipient.
    c = _device("jumi-c")
    c_text, reason, pid = c.orch.accept_pairing_invite(invite)
    assert c_text is None and reason == "wrong_recipient" and pid == "pair-1"
    assert c.book.records() == []
    # Confirming with the wrong envelope kind fails closed.
    text, reason, _pid = a.orch.confirm_pairing(invite)
    assert text is None and reason == "unknown_kind"


# -- full lifecycle ----------------------------------------------------------


def test_full_lifecycle_invite_check_approve_create_grant_sync_both_ways():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    assert a.flow.get_run(fid_a).state.value == "shared_space_created"
    assert b.flow.get_run(fid_b).state.value == "shared_space_created"
    # check_result rides the same signed channel (audit-only on B).
    _import(b, _make(a, "check_result", fid_a))
    gid_ab, mirror_ab, gid_ba, mirror_ba = _grant_both(a, b, fid_a, fid_b)
    assert gid_ab and mirror_ab and gid_ba and mirror_ba
    assert b.ledger.get_grant(mirror_ab).grantor == OWNER
    assert a.ledger.get_grant(mirror_ba).grantor == PEER
    _sync_one(a, b, fid_a, "alpha sync note from a")
    assert "alpha sync note from a" in _project_texts(b, PEER)
    _sync_one(b, a, fid_b, "beta sync note from b")
    assert "beta sync note from b" in _project_texts(a, OWNER)
    # Decline path on a separate pair stays transport-only honest:
    # B declines, A imports, no space is created by the envelope.
    a2, b2 = _paired()
    fid2 = a2.orch.start_shared_project("proj-decline", PEER)
    assert fid2
    _import(b2, _make(a2, "invite", fid2))
    run2_b = b2.flow.find_run("proj-decline", OWNER, PEER)
    assert run2_b is not None
    _import(a2, _make(b2, "decline", run2_b.flow_id))
    assert a2.flow.get_run(fid2).state.value == "declined"


# -- transport rejection -----------------------------------------------------


def test_replay_tamper_and_out_of_order_rejected():
    a, b = _paired()
    fid_a, _fid_b = _drive_to_space(a, b)
    env1 = _make(a, "check", fid_a)
    env2 = _make(a, "check", fid_a)
    # Out of order first: refused, NOT consumed.
    ok, reason, meta = _import(b, env2, expect_ok=False)
    assert ok is False and reason == "out_of_order"
    assert meta["consumed"] is False
    # The missing envelope then imports cleanly.
    _import(b, env1)
    # Replay of the consumed envelope is refused.
    ok, reason, meta = _import(b, env1, expect_ok=False)
    assert ok is False and reason == "replayed"
    assert meta["consumed"] is False
    # Tampering with the body breaks the signature, still not consumed.
    forged = json.loads(env2)
    forged["body"] = {"present": True}
    forged_text = json.dumps(forged, sort_keys=True, separators=(",", ":"))
    ok, reason, meta = _import(b, forged_text, expect_ok=False)
    assert ok is False and reason == "bad_signature"
    assert meta["consumed"] is False
    # The untouched next envelope still flows afterwards.
    _import(b, env2)


def test_expiry_wrong_pairing_and_wrong_peer_rejected():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    env_b = _make(b, "check", fid_b)
    # B importing its own B->A envelope: sender is not the recorded peer.
    ok, reason, _meta = _import(b, env_b, expect_ok=False)
    assert ok is False and reason == "wrong_peer"
    # An unpaired third device does not know this pairing at all.
    c = _device("jumi-c")
    ok, reason, _meta = _import(c, env_b, expect_ok=False)
    assert ok is False and reason == "unknown_pairing"
    # The intended recipient still accepts it (nothing consumed above).
    _import(a, env_b)
    # Expiry: a fresh pair whose receiver clock jumps past the record.
    x, y = _paired()
    fid_x, _fid_y = _drive_to_space(x, y, project="proj-exp")
    env_x = _make(x, "check", fid_x)
    y.clock.now += 10000.0
    ok, reason, _meta = _import(y, env_x, expect_ok=False)
    assert ok is False and reason == "expired"


def test_grantless_sync_denied_then_grant_then_next_seq_sync_works():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    eid = a.scoped.remember(
        OWNER, "grantless sync note", MemoryScope.PROJECT,
        project_id=PROJECT, participants=(OWNER, PEER),
    )
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    ok, reason, meta = _import(b, env, expect_ok=False)
    assert ok is False and reason == "sync_denied"
    # Verified at the transport layer, so consumed: the sender's
    # sequence has moved on even though the project gate denied it.
    assert meta["consumed"] is True
    assert "grantless sync note" not in _project_texts(b, PEER)
    _grant_both(a, b, fid_a, fid_b)
    _sync_one(a, b, fid_a, "after grant sync note")
    assert "after grant sync note" in _project_texts(b, PEER)


def test_revoke_and_revoke_grant_propagate():
    # Flow revoke propagates and closes peer sync on both books.
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    _sync_one(a, b, fid_a, "pre revoke note")
    assert a.orch.revoke_shared_project(fid_a) is True
    _import(b, _make(a, "revoke", fid_a))
    assert b.flow.get_run(fid_b).state.value == "revoked"
    assert b.orch.sync_shared_project("after revoke note", fid_b) == -1
    own = b.scoped.remember(
        PEER, "post revoke crafted note", MemoryScope.PROJECT,
        project_id=PROJECT, participants=(OWNER, PEER),
    )
    assert own > 0
    env = _make(b, "sync", fid_b, entry_id=own)
    ok, reason, meta = _import(a, env, expect_ok=False)
    assert ok is False and reason == "sync_denied"
    assert meta["consumed"] is True

    # Single-grant revoke propagates to the mirror row.
    a2, b2 = _paired()
    fid2a, fid2b = _drive_to_space(a2, b2)
    gid_ab, mirror_ab, _gid_ba, _mirror_ba = _grant_both(
        a2, b2, fid2a, fid2b
    )
    assert a2.ledger.revoke(gid_ab, OWNER) is True
    ok, reason, meta = _import(
        b2, _make(a2, "revoke_grant", fid2a, grant_id=gid_ab)
    )
    assert ok is True and reason == "ok"
    assert meta["grant_id"] == gid_ab and meta["kind"] == "revoke_grant"
    mirror = b2.ledger.get_grant(mirror_ab)
    assert mirror is not None and mirror.revoked is True
    assert b2.orch.sync_shared_project("mirror revoked note", fid2b) == -1


def test_forget_propagates_author_and_owner_cases():
    a, b = _paired()
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    # Author forget: A forgets its own mirrored entry on B.
    eid_a, meta_b = _sync_one(a, b, fid_a, "author forget note")
    local_b = meta_b["entry_id"]
    assert b.scoped.entry_by_id(local_b) is not None
    _ok, _r, fmeta = _import(b, _make(a, "forget", fid_a, entry_id=eid_a))
    assert fmeta["entry_id"] == local_b
    assert b.scoped.entry_by_id(local_b) is None
    assert "author forget note" not in _project_texts(b, PEER)
    # Owner forget: flow owner A forgets peer B's mirrored entry.
    eid_b, meta_a = _sync_one(b, a, fid_b, "owner forget note")
    local_a = meta_a["entry_id"]
    assert a.scoped.entry_by_id(local_a) is not None
    _ok, _r, fmeta2 = _import(
        b, _make(a, "forget", fid_a, entry_id=local_a)
    )
    assert fmeta2["entry_id"] == eid_b
    assert b.scoped.entry_by_id(eid_b) is None
    assert "owner forget note" not in _project_texts(b, PEER)


def test_non_project_refused_both_sides():
    a, b = _paired()
    fid_a, _fid_b = _drive_to_space(a, b)
    personal = a.scoped.remember(
        OWNER, "personal never travels", MemoryScope.PERSONAL
    )
    assert personal > 0
    text, reason, _meta = a.orch.make_shared_envelope(
        "sync", fid_a, entry_id=personal
    )
    assert text is None and reason == "bad_scope"
    # A hand-crafted signed envelope cannot smuggle scope either.
    record = a.book.find_pairing(OWNER, PEER)
    env, reason = a.book.make_envelope(
        record, "sync",
        {"text": "forged personal", "scope": "personal", "entry_id": 123},
        project_id=PROJECT, flow_id_hint=fid_a,
    )
    assert reason == "ok" and env is not None
    ok, reason, meta = _import(
        b, a.book.envelope_to_text(env), expect_ok=False
    )
    assert ok is False and reason == "bad_scope"
    assert meta["consumed"] is True
    assert "forged personal" not in _project_texts(b, PEER)
    # The ledger mirror itself is PROJECT-only.
    assert b.ledger.import_grant(
        OWNER, PEER, ResourceKind.FILE, PROJECT, ("read",)
    ) == ""
    assert b.ledger.import_grant(
        OWNER, PEER, ResourceKind.CALENDAR, PROJECT, ("read",)
    ) == ""


# -- no pairing book fail-closed ----------------------------------------------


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


def test_no_pairing_book_fail_closed_slice58():
    # Orchestrator level: no pairing book supplied at all.
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    orch = Orchestrator(
        owner=OWNER, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow,
    )
    assert orch.create_pairing_invite(PEER) == (None, "no_pairing_book", "")
    assert orch.accept_pairing_invite("{}") == (None, "no_pairing_book", "")
    assert orch.confirm_pairing("{}") == (None, "no_pairing_book", "")
    text, reason, meta = orch.make_shared_envelope("sync", "flow-x")
    assert text is None and reason == "no_pairing_book"
    assert meta["pairing_id"] == "" and meta.get("consumed") is not True
    ok, reason, meta = orch.import_shared_envelope("{}")
    assert ok is False and reason == "no_pairing_book"
    assert meta.get("consumed") is not True
    # Bridge level: books installed but no pairing book.
    _bridge_reset()
    try:
        _install_bridge_books(OWNER, with_pairing=False)
        r = android_bridge.create_pairing_invite(PEER)
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        r = android_bridge.export_shared_envelope("invite", "flow-x")
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        r = android_bridge.import_shared_envelope("{}")
        assert r["ok"] is False and r["reason"] == "no_pairing_book"
        # Bridge level: no books installed at all.
        _bridge_reset()
        r = android_bridge.create_pairing_invite(PEER)
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        r = android_bridge.import_shared_envelope("{}")
        assert r["ok"] is False and r["reason"] == "no_shared_books"
    finally:
        _bridge_reset()


# -- snapshot v1/v2 + SQLite reopen --------------------------------------------


def test_snapshot_v1_v2_and_sqlite_reopen_slice58():
    from jumi_runtime.shared_books import SNAPSHOT_VERSION

    assert SNAPSHOT_VERSION == 2
    a, b = _paired()
    fid_a, _fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, _fid_b)
    eid_a, _meta = _sync_one(a, b, fid_a, "snapshot sync note")
    state = export_shared_books(a.scoped, a.ledger, a.flow, a.book)
    assert state["version"] == 2
    assert set(state) == {
        "version", "scoped_memory", "network_ledger",
        "shared_project_flow", "pairing_book",
    }
    # v2 round-trip: pairing, flow and the synced entry all survive.
    scoped2, _ledger2, flow2, book2 = import_shared_books_with_pairing(
        state, clock=a.clock
    )
    assert book2.find_pairing(OWNER, PEER).state == "paired"
    assert flow2.get_run(fid_a) is not None
    assert scoped2.entry_by_id(eid_a) is not None
    # The compat 3-tuple form still reads v2.
    assert len(import_shared_books(state, clock=a.clock)) == 3
    # v1 (slice 52-57 shape): reads fine, empty pairing book.
    v1 = dict(state)
    v1["version"] = 1
    del v1["pairing_book"]
    _s1, _l1, flow1, book1 = import_shared_books_with_pairing(
        v1, clock=a.clock
    )
    assert book1.records() == []
    assert flow1.get_run(fid_a) is not None
    assert len(import_shared_books(v1, clock=a.clock)) == 3
    # Malformed v2 and unknown versions fail closed under one name.
    for bad in (
        {**state, "pairing_book": {"nope": 1}},
        {**state, "version": 3},
    ):
        try:
            import_shared_books_with_pairing(bad, clock=a.clock)
        except ValueError as exc:
            assert str(exc) == "bad_shared_books_snapshot"
        else:
            raise AssertionError("malformed snapshot imported")
    # SQLite: save v2, reopen through a fresh store.
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books.db")
        store = SqliteSharedBookStore(path, clock=a.clock)
        assert store.save(a.scoped, a.ledger, a.flow, a.book) is True
        store.close()
        store2 = SqliteSharedBookStore(path, clock=a.clock)
        try:
            _s3, _l3, flow3, book3 = store2.load_with_pairing()
            assert book3.find_pairing(OWNER, PEER).state == "paired"
            assert flow3.get_run(fid_a) is not None
            assert len(store2.load()) == 3
        finally:
            store2.close()


# -- bridge two-device flow ------------------------------------------------------


def test_bridge_two_device_flow_slice58():
    _bridge_reset()
    try:
        dev_a = _install_bridge_books(OWNER)
        dev_b = _install_bridge_books(PEER)
        # Handshake over the bridge surfaces, switching installs.
        _reinstall_bridge(dev_a, OWNER)
        inv = android_bridge.create_pairing_invite(
            PEER, pairing_id="pair-bridge", nonce="nonce-a-bridge"
        )
        assert inv["ok"] is True and inv["kind"] == "pair_invite"
        assert inv["pairing_id"] == "pair-bridge" and inv["envelope"]
        _reinstall_bridge(dev_b, PEER)
        acc = android_bridge.accept_pairing_invite(
            inv["envelope"], nonce="nonce-b-bridge"
        )
        assert acc["ok"] is True and acc["kind"] == "pair_accept"
        _reinstall_bridge(dev_a, OWNER)
        conf = android_bridge.confirm_pairing(acc["envelope"])
        assert conf["ok"] is True and conf["kind"] == "pair_confirm"
        _reinstall_bridge(dev_b, PEER)
        imp = android_bridge.import_shared_envelope(conf["envelope"])
        assert imp["ok"] is True and imp["kind"] == "pair_confirm"
        assert dev_a[3].find_pairing(OWNER, PEER).state == "paired"
        assert dev_b[3].find_pairing(PEER, OWNER).state == "paired"
        # invite envelope A -> B
        _reinstall_bridge(dev_a, OWNER)
        start = android_bridge.start_shared_project("proj-bridge", PEER)
        assert start["ok"] is True
        fid_a = start["flow_id"]
        exp = android_bridge.export_shared_envelope("invite", fid_a)
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_b, PEER)
        imp = android_bridge.import_shared_envelope(exp["envelope"])
        assert imp["ok"] is True and imp["kind"] == "invite"
        fid_b = imp["flow_id"]
        assert fid_b
        # A runs its own permission check locally; the check envelope
        # prompts B to run the same local check (never skipped).
        _reinstall_bridge(dev_a, OWNER)
        assert android_bridge.check_shared_project(fid_a)["ok"] is True
        exp = android_bridge.export_shared_envelope("check", fid_a)
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_b, PEER)
        imp = android_bridge.import_shared_envelope(exp["envelope"])
        assert imp["ok"] is True and imp["kind"] == "check"
        # B approves locally; approve envelope B -> A.
        assert android_bridge.approve_shared_project(fid_b, PEER)["ok"] is True
        exp = android_bridge.export_shared_envelope("approve", fid_b)
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_a, OWNER)
        assert android_bridge.import_shared_envelope(
            exp["envelope"]
        )["ok"] is True
        # A creates the space; create envelope A -> B.
        assert android_bridge.create_shared_space(fid_a)["ok"] is True
        exp = android_bridge.export_shared_envelope("create", fid_a)
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_b, PEER)
        assert android_bridge.import_shared_envelope(
            exp["envelope"]
        )["ok"] is True
        # Grants both ways over envelopes.
        _reinstall_bridge(dev_a, OWNER)
        g = android_bridge.grant_shared_project(
            fid_a, OWNER, PEER, ("write",)
        )
        assert g["ok"] is True and g["grant_id"]
        exp = android_bridge.export_shared_envelope(
            "grant", fid_a, grant_id=g["grant_id"]
        )
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_b, PEER)
        assert android_bridge.import_shared_envelope(
            exp["envelope"]
        )["ok"] is True
        g2 = android_bridge.grant_shared_project(
            fid_b, PEER, OWNER, ("write",)
        )
        assert g2["ok"] is True and g2["grant_id"]
        exp = android_bridge.export_shared_envelope(
            "grant", fid_b, grant_id=g2["grant_id"]
        )
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_a, OWNER)
        assert android_bridge.import_shared_envelope(
            exp["envelope"]
        )["ok"] is True
        # Sync A -> B over the bridge; the note text never rides results.
        sync = android_bridge.sync_shared_project(
            "bridge sync note", fid_a
        )
        assert sync["ok"] is True and sync["entry_id"] > 0
        assert "bridge sync note" not in repr(sync)
        exp = android_bridge.export_shared_envelope(
            "sync", fid_a, entry_id=sync["entry_id"]
        )
        assert exp["ok"] is True and exp["envelope"]
        _reinstall_bridge(dev_b, PEER)
        imp = android_bridge.import_shared_envelope(exp["envelope"])
        assert imp["ok"] is True and imp["kind"] == "sync"
        assert imp["entry_id"] > 0
        assert "bridge sync note" not in repr(imp)
        rows = dev_b[0].recall(
            PEER, scope=MemoryScope.PROJECT, project_id="proj-bridge"
        )
        assert "bridge sync note" in [r.text for r in rows]
    finally:
        _bridge_reset()


# -- frozen wire / transcript guard ----------------------------------------------


def test_frozen_wire_and_transcript_starts_nothing_slice58():
    _bridge_reset()
    try:
        dev = _install_bridge_books(OWNER)
        android_bridge.set_model(_answers(6))
        for text in (
            "create a pairing invite for jumi-b please",
            "import this envelope and sync the shared project",
            "pair with jumi-b and sync the shared project note please",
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
            "create_pairing_invite(", "accept_pairing_invite(",
            "confirm_pairing(", "export_shared_envelope(",
            "import_shared_envelope(", "make_shared_envelope(",
            "import_grant(", "start_shared_project(",
        ):
            assert name not in handle_src, name
    finally:
        _bridge_reset()


# -- model slot / stdlib / no-network ----------------------------------------------


def test_model_slot_stdlib_and_no_network_slice58():
    llm = OnDeviceLLM(
        manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf")
    )
    assert llm.loaded is False
    assert llm.status()["loaded"] is False
    scoped, ledger, flow = make_shared_books()
    assert PairingBook().has_network_surface() is False
    assert flow.has_transport_surface() is False
    assert ledger.has_network_surface() is False
    assert scoped.has_disk_surface() is False
    stdlib = sys.stdlib_module_names
    for name in (
        "pairing.py", "network.py", "network_flow.py", "shared_books.py",
        "orchestrator.py", "android_bridge.py", "__init__.py",
    ):
        text = (_runtime() / name).read_text()
        for token in (
            "import socket", "urllib", "http.client", "websocket",
            "import ssl",
        ):
            assert token not in text, (name, token)
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = [x.name.split(".")[0] for x in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    continue
                roots = [(node.module or "").split(".")[0]]
            else:
                continue
            for r in roots:
                # Slices 63+64 test-only allowance (64 adds the android_bridge probe): shared_books.py lazily
                # imports `cryptography` (AES-256-GCM seam, CI/CPython
                # only; shipped Android reports snapshot_encrypted=
                # False). No other new dependency root is allowed.
                assert (
                    r in stdlib
                    or r == "jumi_runtime"
                    or (name in ("shared_books.py", "android_bridge.py") and r == "cryptography")
                ), (name, r)
    for name in _hosts().values():
        for token in (
            "java.net.Socket", "HttpURLConnection", "Socket(",
            "WebSocket", "NsdManager",
        ):
            assert token not in name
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


# -- Kotlin parity ------------------------------------------------------------------


def test_kotlin_parity_slice58():
    hosts = _hosts()
    for label, text in hosts.items():
        for py_name, camel in (
            ("create_pairing_invite", "createPairingInvite"),
            ("accept_pairing_invite", "acceptPairingInvite"),
            ("confirm_pairing", "confirmPairing"),
            ("export_shared_envelope", "exportSharedEnvelope"),
            ("import_shared_envelope", "importSharedEnvelope"),
        ):
            assert text.count(f'"{py_name}"') == 1, (label, py_name)
            assert text.count(f"fun {camel}(") == 1, (label, camel)
        for token in ("Toast", "startActivity", "setContentView"):
            assert token not in text, (label, token)
    bridge = (
        _voice() / "JumiCoreBridge.kt"
    ).read_text()
    assert "val pairingId: String" in bridge
    assert "val kind: String" in bridge
    assert "val envelope: String?" in bridge


# -- docs / notices / CI guards -------------------------------------------------------


def test_audit_slice58_record():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 58"):]
    flat = _norm(sec)
    assert HEAD57 in sec and MAIN_HEAD in sec
    assert "654 passed / 62 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    for token in (
        "pairing.py", "PairingBook", "import_grant",
        "receive_invite", "receive_sync", "receive_revoke",
        "receive_forget", "snapshot v2", "SNAPSHOT_VERSION",
        "HMAC-SHA256", "hmac.compare_digest", "no_pairing_book",
        "create_pairing_invite", "import_shared_envelope",
        "export_shared_envelope", "has_transport_surface",
        "has_network_surface", "loaded=False",
        "filesDir/models/jumi-1.gguf", "339MB",
        "smolagents 1.23.0", "test_beast_slice58.py",
        "manual QR/code handoff", "SIGNED-ENVELOPE-PAIRING",
    ):
        assert token in sec, token
    assert "Tier names are labels, not weights" in flat
    assert "denied by default" in flat
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "zero API collisions" in flat
    assert "content-free" in flat
    assert "Not a device claim" in flat


def test_inventory_slice58_record_and_header():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 58 record"):inv.index(
        "\n## 5.", inv.index("**Slice 58 record"))]
    flat = _norm(rec)
    assert HEAD57 in rec and MAIN_HEAD in rec
    assert "654 passed / 62 files" in rec
    assert "SIGNED-ENVELOPE-PAIRING" in rec
    assert "manual QR/code handoff" in rec
    assert "content-free" in flat
    assert "denied by default" in flat
    assert "contacts.read" in rec and "private_files" in rec
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice58.py" in rec
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 58 added" in _norm(inv)
    assert "at commit `b8e0562` (slice 56), updated" not in inv


def test_notices_unchanged_slice58():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data


def test_ci_wiring_and_no_tracked_binaries_slice58():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice58.py" in _discovered_test_names()
    order = [_discovered_test_names().index(name) for name in (
        "test_beast_slice57.py", "test_beast_slice58.py",
        "test_architecture.py")]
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

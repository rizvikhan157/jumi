"""Slice 90 tests: explicit plain-sync marker (no shipped downgrade).

On top of slice 89 (ff4f6648245a7c3e5f7d5fe03f0b67c9b517bdf2),
feat branch only; main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched, 1015 passed / 94 files baseline.

Closes the Network audit gap (a): a book-less legacy plain sync
previously carried NO e2e field, so plain was distinguished only
by absence. Now the maker plain branch emits "e2e": 0 (explicit
plaintext, never encrypted-labelled), the receiver accepts only
exact int 0 as plain and exact int 1 as E2E (every other present
marker - 2, "1", 1.0, true/false, null, -1 - is bad_envelope),
and an absent marker keeps the pre-90 legacy import. A
configured peer_e2e_book still encrypts or returns a failure
reason and sends nothing: it never falls back to e2e 0.

bridge peer_e2e_status gains transport_mode
(plain_legacy | e2e_configured | unavailable); the slice-84
panel flat shape and _shared_result are deliberately unchanged
(exact-shape neighbours), so transport_mode rides only on the
status shape. No custody, cloud-relay, link-pairing or device
change in this slice.

Proves, with two simulated devices (never a device claim):
  * plain legacy envelopes are labelled plain end to end;
  * a configured+pinned book emits e2e 1 only, and a configured
    book with no pinned peer fails closed (peer_key_missing)
    instead of emitting anything;
  * hand-crafted signed envelopes with unknown e2e markers are
    rejected bad_envelope and store nothing;
  * an absent marker still imports (back-compat), while PERSONAL
    scope never traverses at maker or receiver;
  * transport_mode values on peer_e2e_status, the register
    exception override to unavailable, and the panel flat shape
    unchanged (no transport_mode key);
  * AndroidManifest still has no VIEW/BROWSABLE/scheme deep
    link and QrScanActivity stays exported=false;
  * invariants unchanged: muted token, exactly one .handle(,
    MotionFeel. count 7, notices byte-identical root == asset,
    workflow wires slice90 after slice89.

No Pixel/two-phone/device claim is made or implied.
"""

import hashlib
import json
import os
import sys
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
from jumi_runtime import peer_e2e as peer_e2e_module  # noqa: E402
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

OWNER = "jumi-a"
PEER = "jumi-b"
PROJECT = "proj-90"
SENTINEL = "slice90-private-sentinel-4d2"
NOTICES_SHA256 = (
    "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
)
MAIN = "platform/android-voice/app/src/main"
JAVA = MAIN + "/java/dev/jumi/voice"
PY = MAIN + "/python/jumi_runtime"
MAINACTIVITY = JAVA + "/MainActivity.kt"
COLORS = MAIN + "/res/values/colors.xml"
AUDIT = "docs/OPEN_SOURCE_REUSE_AUDIT.md"
WORKFLOW = ".github/workflows/android-build.yml"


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


def _read(rel):
    return (_root() / rel).read_text()


def _device(owner, e2e=False):
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    e2e_book = (
        PeerE2EBook(owner, ledger=ledger, clock=clock) if e2e else None
    )
    orch = Orchestrator(
        owner=owner, clock=clock, scoped_memory=scoped,
        network_ledger=ledger, shared_project_flow=flow, pairing_book=book,
        peer_e2e_book=e2e_book,
    )
    return SimpleNamespace(
        owner=owner, clock=clock, scoped=scoped, ledger=ledger, flow=flow,
        book=book, e2e=e2e_book, orch=orch,
    )


def _pin_keys(a, b):
    ok, reason = a.e2e.register_peer(b.owner, b.e2e.public_key_b64())
    assert ok and reason == "ok"
    ok, reason = b.e2e.register_peer(a.owner, a.e2e.public_key_b64())
    assert ok and reason == "ok"


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import(dev, text):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    assert ok is True and reason == "ok", (reason, meta)
    return ok, reason, meta


def _handshake(a, b):
    invite, reason, pid = a.orch.create_pairing_invite(
        b.owner, pairing_id="pair-90", nonce="nonce-a-90"
    )
    assert reason == "ok" and pid == "pair-90" and invite
    accept, reason, pid = b.orch.accept_pairing_invite(
        invite, nonce="nonce-b-90"
    )
    assert reason == "ok" and pid == "pair-90" and accept
    confirm, reason, pid = a.orch.confirm_pairing(accept)
    assert reason == "ok" and pid == "pair-90" and confirm
    _import(b, confirm)
    assert a.book.find_pairing(a.owner, b.owner).state == "paired"
    assert b.book.find_pairing(b.owner, a.owner).state == "paired"


def _drive_to_space(a, b, project=PROJECT):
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


def _setup_encrypted():
    a, b = _device(OWNER, e2e=True), _device(PEER, e2e=True)
    _pin_keys(a, b)
    _handshake(a, b)
    fid_a, fid_b = _drive_to_space(a, b)
    grants = _grant_both(a, b, fid_a, fid_b)
    return a, b, fid_a, fid_b, grants


def _setup_plain():
    a, b = _device(OWNER), _device(PEER)
    _handshake(a, b)
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    return a, b, fid_a, fid_b


def _project_texts(dev, requester, project=PROJECT):
    rows = dev.scoped.recall(
        requester, scope=MemoryScope.PROJECT, project_id=project
    )
    return [r.text for r in rows]


def _personal_texts(dev, requester):
    rows = dev.scoped.recall(requester, scope=MemoryScope.PERSONAL)
    return [r.text for r in rows]


def _craft(dev, fid, body):
    record = dev.book.find_pairing(dev.owner, PEER)
    env, reason = dev.book.make_envelope(
        record, "sync", body, project_id=PROJECT, flow_id_hint=fid,
    )
    assert reason == "ok" and env is not None
    return dev.book.envelope_to_text(env)


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


# -- wire marker: plain labelled plain, encrypted stays encrypted ----------


def test_plain_legacy_envelope_labelled_plain_end_to_end():
    a, b, fid_a, _fid_b = _setup_plain()
    eid = a.orch.sync_shared_project("slice90 plain note", fid_a)
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    body = json.loads(env)["body"]
    assert body["e2e"] == 0 and type(body["e2e"]) is int
    assert body["scope"] == "project"
    assert body["text"] == "slice90 plain note"
    assert "jumi_e2e" not in env
    _import(b, env)
    assert "slice90 plain note" in _project_texts(b, PEER)


def test_configured_book_encrypts_and_never_emits_plain_marker():
    a, b, fid_a, _fid_b, _grants = _setup_encrypted()
    eid = a.orch.sync_shared_project(SENTINEL + " slice90", fid_a)
    assert eid > 0
    env = _make(a, "sync", fid_a, entry_id=eid)
    body = json.loads(env)["body"]
    assert body["e2e"] == 1 and type(body["e2e"]) is int
    assert body["scope"] == "project"
    assert SENTINEL not in env
    _import(b, env)
    assert SENTINEL + " slice90" in _project_texts(b, PEER)


def test_configured_book_without_pin_fails_closed_no_fallback():
    a, b = _device(OWNER, e2e=True), _device(PEER, e2e=True)
    _handshake(a, b)
    fid_a, fid_b = _drive_to_space(a, b)
    _grant_both(a, b, fid_a, fid_b)
    eid = a.orch.sync_shared_project(SENTINEL + " no pin", fid_a)
    assert eid > 0
    text, reason, _meta = a.orch.make_shared_envelope(
        "sync", fid_a, entry_id=eid
    )
    assert text is None and reason == "peer_key_missing"


def test_unknown_e2e_markers_rejected_bad_envelope():
    a, b, fid_a, _fid_b = _setup_plain()
    bad_markers = [2, "1", True, False, 1.0, -1, None, "0"]
    for i, marker in enumerate(bad_markers):
        forged = "slice90 forged marker %d" % i
        env = _craft(
            a, fid_a,
            {
                "text": forged, "scope": "project",
                "entry_id": 999, "e2e": marker,
            },
        )
        ok, reason, _meta = b.orch.import_shared_envelope(env)
        assert ok is False and reason == "bad_envelope", (
            marker, reason,
        )
        assert forged not in _project_texts(b, PEER)


def test_absent_marker_legacy_import_and_personal_never_traverses():
    a, b, fid_a, _fid_b = _setup_plain()
    eid = a.orch.sync_shared_project("slice90 absent marker note", fid_a)
    assert eid > 0
    env = _craft(
        a, fid_a,
        {
            "text": "slice90 absent marker note", "scope": "project",
            "entry_id": eid,
        },
    )
    assert "e2e" not in json.loads(env)["body"]
    _import(b, env)
    assert "slice90 absent marker note" in _project_texts(b, PEER)

    personal = a.scoped.remember(
        OWNER, "slice90 personal sentinel", MemoryScope.PERSONAL
    )
    assert personal > 0
    text, reason, _meta = a.orch.make_shared_envelope(
        "sync", fid_a, entry_id=personal
    )
    assert text is None and reason == "bad_scope"
    forged = _craft(
        a, fid_a,
        {
            "text": "slice90 forged personal", "scope": "personal",
            "entry_id": personal, "e2e": 0,
        },
    )
    ok, reason, _meta = b.orch.import_shared_envelope(forged)
    assert ok is False and reason == "bad_scope"
    assert "slice90 personal sentinel" not in _project_texts(b, PEER)
    assert "slice90 forged personal" not in _project_texts(b, PEER)
    assert "slice90 personal sentinel" in _personal_texts(a, OWNER)


# -- transport_mode on peer_e2e_status only --------------------------------


def test_transport_mode_peer_e2e_status():
    _bridge_reset()
    clock = FakeClock()
    try:
        assert android_bridge._PEER_E2E_BOOK is None
        status = android_bridge.peer_e2e_status()
        assert status["reason"] == "no_peer_e2e_book"
        assert status["transport_mode"] == "plain_legacy"
        assert status["configured"] is False
        refused = android_bridge.register_peer_e2e_key(
            PEER, "whatever"
        )
        assert refused["reason"] == "no_peer_e2e_book"
        assert refused["transport_mode"] == "plain_legacy"

        scoped, ledger, flow = make_shared_books(clock=clock)
        pairing = PairingBook(clock=clock)
        e2e_book = PeerE2EBook(OWNER, ledger=ledger, clock=clock)
        android_bridge._OWNER = OWNER
        assert android_bridge.configure_shared_books(
            scoped_memory=scoped, network_ledger=ledger,
            shared_project_flow=flow, pairing_book=pairing,
            peer_e2e_book=e2e_book,
        ) is True
        status = android_bridge.peer_e2e_status()
        assert status["ok"] is True and status["configured"] is True
        assert status["available"] is True
        assert status["transport_mode"] == "e2e_configured"

        peer_pub = PeerE2EBook(PEER, clock=clock).public_key_b64()
        result = android_bridge.register_peer_e2e_key(PEER, peer_pub)
        assert result["ok"] is True and result["reason"] == "ok"
        assert result["transport_mode"] == "e2e_configured"
        assert peer_pub not in repr(result)
    finally:
        _bridge_reset()


def test_transport_mode_unavailable_when_crypto_unavailable(monkeypatch):
    _bridge_reset()

    def _boom():
        raise ValueError("e2e_unavailable")

    monkeypatch.setattr(peer_e2e_module, "_load_crypto", _boom)
    book = PeerE2EBook(OWNER, clock=FakeClock())
    assert book.available() is False
    try:
        android_bridge._PEER_E2E_BOOK = book
        status = android_bridge.peer_e2e_status()
        assert status["configured"] is True
        assert status["available"] is False
        assert status["transport_mode"] == "unavailable"
    finally:
        _bridge_reset()


def test_transport_mode_register_exception_overrides_unavailable(monkeypatch):
    _bridge_reset()
    book = PeerE2EBook(OWNER, clock=FakeClock())

    def _raise(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(book, "register_peer", _raise)
    try:
        android_bridge._PEER_E2E_BOOK = book
        result = android_bridge.register_peer_e2e_key(PEER, "whatever")
        assert result["ok"] is False and result["reason"] == "failed"
        assert result["configured"] is True
        assert result["transport_mode"] == "unavailable"
    finally:
        _bridge_reset()


def test_panel_flat_shape_unchanged_no_transport_mode():
    _bridge_reset()
    expected_keys = {
        "ok", "reason", "configured", "available", "local_jumi",
        "local_fingerprint", "public_key_b64", "peer_count",
        "peers_text", "touch_target_dp",
    }
    try:
        flat = android_bridge.peer_e2e_panel_status()
        assert flat == {
            "ok": False,
            "reason": "no_peer_e2e_book",
            "configured": False,
            "available": False,
            "local_jumi": "",
            "local_fingerprint": "",
            "public_key_b64": "",
            "peer_count": 0,
            "peers_text": "",
            "touch_target_dp": 48,
        }
        assert "transport_mode" not in flat
        book = PeerE2EBook(OWNER, clock=FakeClock())
        android_bridge._PEER_E2E_BOOK = book
        flat2 = android_bridge.peer_e2e_panel_status()
        assert set(flat2) == expected_keys
        assert "transport_mode" not in flat2
        assert flat2["configured"] is True and flat2["available"] is True
        assert flat2["local_jumi"] == OWNER
        assert flat2["public_key_b64"] == book.public_key_b64()
    finally:
        _bridge_reset()


# -- manifest, source contracts, audit, invariants -------------------------


def test_manifest_no_deep_link_and_qr_not_exported():
    manifest = _read(MAIN + "/AndroidManifest.xml")
    assert ".QrScanActivity" in manifest
    idx = manifest.index(".QrScanActivity")
    assert 'android:exported="false"' in manifest[idx:idx + 200]
    assert "android.intent.action.VIEW" not in manifest
    assert "BROWSABLE" not in manifest
    assert "android:scheme" not in manifest


def test_source_contracts_slice90():
    orch = _read(PY + "/orchestrator.py")
    assert '"e2e": 0' in orch
    assert '"e2e": 1' in orch
    assert "type(e2e_marker) is int" in orch
    bridge = _read(PY + "/android_bridge.py")
    assert '"transport_mode": "plain_legacy"' in bridge
    assert '"e2e_configured"' in bridge
    panel = bridge[
        bridge.index("def _peer_e2e_panel_flat"):
        bridge.index("def peer_e2e_panel_status")
    ]
    assert "transport_mode" not in panel


def test_slice90_audit_records_scope_and_limits():
    audit = _read(AUDIT)
    section = audit[audit.rindex("## Slice 90"):]
    for needle in (
        '"e2e": 0',
        "transport_mode",
        "plain_legacy",
        "e2e_configured",
        "unavailable",
        "_peer_e2e_panel_flat",
        "QrScanActivity",
        'android:exported="false"',
        "no VIEW/BROWSABLE/scheme",
        "NONE integrated",
        "byte-identical",
        "explicit plain",
        "Cloud relay",
        "Keystore",
        "no two-phone",
    ):
        assert needle in section, needle


def test_invariants_unchanged_slice90_and_workflow_order():
    colors = _read(COLORS)
    assert '<color name="jumi_text_muted">#FF8D8D9A</color>' in colors
    assert '<color name="jumi_text_secondary">#FFA1A1AA</color>' in colors
    main = _read(MAINACTIVITY)
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == 347634
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (_root() / MAIN / "assets/third_party_notices.md").read_bytes()
    assert asset == raw
    workflow = _read(WORKFLOW)
    i89 = _discovered_test_names().index("test_beast_slice89.py")
    i90 = _discovered_test_names().index("test_beast_slice90.py")
    assert i89 < i90

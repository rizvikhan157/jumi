"""Slice 64 tests: LAN/QR transport + phone encryption + slot hardening.

On top of slice 63 (347b80a572b14c2052c2c8fa2dd51f90f576e345, parent
d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 751 passed / 68
files baseline. Slice 64 closes the remaining non-Pixel code gaps by
reusing proven licensed open source, wrapping - never weakening -
the shipped guards:

  * Jumi Network transport beyond manual handoff: `lan_pairing.py`
    (CPython stdlib http.server/http.client, PSF-2.0, no new server
    dependency) carries the already-signed slice-58 envelopes over
    the local LAN. The handler does no gate logic: POST /v1/invite
    delegates to accept_pairing_invite and POST /v1/envelope to
    import_shared_envelope, so PairingBook HMAC verification then
    Permission Gateway / ledger re-checks decide every access.
    Personal memory never traverses (sync scope stays project),
    revoke is immediate through the existing cascade, replies are
    whitelist-only and bodies are capped fail-closed. Plain HTTP on
    a trusted LAN only: integrity is the pairing HMAC, there is no
    transport confidentiality - stated, not hidden. QR pairing uses
    ZXing core 3.5.3 (Apache-2.0) plus platform Camera2; scanning
    only fills the envelope field, gates still decide. Cloud relay
    is NOT built (account/server commitments outside local-first);
    the blocker is reported, not invented.
  * Phone-active encryption-at-rest: the slice-63 AES-256-GCM seam
    now ships in the APK via the Chaquopy cryptography 42.0.8 wheel
    closure (cffi 1.17.1, chaquopy-libffi 3.3, pycparser 2.22; pip
    closure 25 -> 29). Both Kotlin hosts pass the app-private key
    file; the bridge probes `_aes_gcm_available()` and degrades to
    plain honestly (snapshot_encrypted=False) if the wheel cannot
    load, while direct explicit-key callers keep fail-closed. No
    homebrew crypto. CI CPython keeps cryptography 44.0.3.
  * English ASR stays gated after the recheck: the licensed-source
    sherpa-onnx whisper small.en fp32 tarball is 635693775 bytes
    compressed, so EN stays excluded; Bangla/wake-word untouched.
  * Jumi^2 slot load-path hardening only: opt-in expected size /
    sha256 / GGUF-header expectations fail closed; defaults keep
    exact slice-17 behaviour; the real slot stays empty
    (loaded=False), MODEL_SLOT and the frozen three-key wire are
    unchanged, snapshot v2 still reads v1.

Pixel proof stays deferred by Rizvi's order: no device claim here.
"""

import ast
import hashlib
import http.client
import json
import os
import sqlite3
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
from jumi_runtime import lan_pairing  # noqa: E402
from jumi_runtime.lan_pairing import (  # noqa: E402
    LanPairingServer,
    lan_status,
    make_handler,
    send_pairing_invite,
    send_shared_envelope,
)
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.on_device_llm import (  # noqa: E402
    ModelManifest,
    OnDeviceLLM,
    file_sha256,
    has_gguf_header,
    manifest_from_file,
)
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.router import MODEL_SLOT  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    make_shared_books,
)

HEAD63 = "347b80a572b14c2052c2c8fa2dd51f90f576e345"
PARENT62 = "d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "7c5bea82a0135191ca41fcbad0291531e955c0bb3e6e1afb1ebd3585c78fb7d3"
NOTICES_BYTES = 346030
OWNER64 = "jumi-a64"
PEER64 = "jumi-b64"
PROJECT64 = "proj-64"
SENTINEL64 = "SENTINEL-PERSONAL-64-do-not-leak"
KEY64 = bytes(range(32))
KEY64_WRONG = bytes(reversed(range(32)))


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


def _bridge_reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()
    android_bridge._OWNER = "local"


def _device(owner, clock):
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


def _install_bridge_books(owner, clock):
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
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


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import_direct(dev, text):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    assert ok is True and reason == "ok", (reason, meta)
    return meta


def _drive_to_space(a, b, project=PROJECT64):
    fid_a = a.orch.start_shared_project(project, b.owner)
    assert fid_a
    _import_direct(b, _make(a, "invite", fid_a))
    _import_direct(b, _make(a, "check", fid_a))
    assert a.orch.check_shared_project(fid_a) is True
    run_b = b.flow.find_run(project, a.owner, b.owner)
    assert run_b is not None
    assert b.orch.approve_shared_project(run_b.flow_id, b.owner) is True
    _import_direct(a, _make(b, "approve", run_b.flow_id))
    assert a.orch.create_shared_space(fid_a) is True
    _import_direct(b, _make(a, "create", fid_a))
    return fid_a, run_b.flow_id


def _grant_both(a, b, fid_a, fid_b, project=PROJECT64):
    gid_ab = a.ledger.grant(
        a.owner, b.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ab
    meta = _import_direct(b, _make(a, "grant", fid_a, grant_id=gid_ab))
    mirror_ab = meta["grant_id"]
    gid_ba = b.ledger.grant(
        b.owner, a.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ba
    meta = _import_direct(a, _make(b, "grant", fid_b, grant_id=gid_ba))
    mirror_ba = meta["grant_id"]
    return gid_ab, mirror_ab, gid_ba, mirror_ba


def _project_texts(dev, requester, project=PROJECT64):
    rows = dev.scoped.recall(
        requester, scope=MemoryScope.PROJECT, project_id=project
    )
    return [r.text for r in rows]


def _personal_texts(dev, requester):
    rows = dev.scoped.recall(requester, scope=MemoryScope.PERSONAL)
    return [r.text for r in rows]


def _raw(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        raw = resp.read()
        return resp.status, (json.loads(raw.decode("utf-8")) if raw else {})
    finally:
        conn.close()


# -- LAN unit: status, delegation, whitelist, fail-closed inputs ----------------


def test_lan_unit_status_delegation_and_whitelist():
    seen = []

    def accept_invite(text):
        seen.append(("invite", text))
        return {
            "ok": True, "reason": "ok", "pairing_id": "pair-lan",
            "kind": "pair_accept", "envelope": "ACCEPT-ENV",
            "secret": "must-not-cross", "envelope_text_private": "LEAK",
        }

    def import_envelope(text):
        seen.append(("envelope", text))
        return {"ok": False, "reason": "sync_denied", "kind": "sync",
                "secret": "must-not-cross"}

    with LanPairingServer("127.0.0.1", 0, accept_invite, import_envelope) as srv:
        assert srv.port > 0
        code, resp = lan_status(srv.url)
        assert code == 200 and resp["ok"] is True
        assert resp["service"] == "jumi-lan" and resp["running"] is True
        code, resp = send_pairing_invite(srv.url, "INVITE-TEXT")
        assert code == 200 and resp["ok"] is True
        assert resp["envelope"] == "ACCEPT-ENV"
        assert resp["kind"] == "pair_accept"
        assert "secret" not in resp
        assert "envelope_text_private" not in resp
        assert "must-not-cross" not in repr(resp)
        code, resp = send_shared_envelope(srv.url, "SYNC-TEXT")
        assert code == 403 and resp["ok"] is False
        assert resp["reason"] == "sync_denied"
        assert seen == [("invite", "INVITE-TEXT"), ("envelope", "SYNC-TEXT")]
        code, resp = _raw(srv.port, "GET", "/v1/nope")
        assert code == 404 and resp == {"ok": False, "reason": "not_found"}


def test_lan_unit_bad_requests_fail_closed():
    def accept_invite(text):
        return {"ok": True, "reason": "ok", "envelope": "E"}

    def import_envelope(text):
        return {"ok": True, "reason": "ok"}

    with LanPairingServer("127.0.0.1", 0, accept_invite, import_envelope) as srv:
        code, resp = _raw(srv.port, "POST", "/v1/envelope", b"\xff\xfe")
        assert code == 400 and resp["reason"] == "bad_encoding"
        code, resp = _raw(srv.port, "POST", "/v1/envelope", b"   ")
        assert code == 400 and resp["reason"] == "empty"
        code, resp = _raw(srv.port, "POST", "/v1/nope", b"{}")
        assert code == 404 and resp["reason"] == "not_found"
        code, resp = _raw(
            srv.port, "POST", "/v1/envelope", b"{}",
            {"Content-Length": "999999"},
        )
        assert code == 413 and resp["reason"] == "too_large"
        code, resp = _raw(
            srv.port, "POST", "/v1/envelope", b"{}",
            {"Content-Length": "abc"},
        )
        assert code == 400 and resp["reason"] == "bad_length"
    # Handler faults and non-dict replies fail closed at 500 "failed".
    def boom(text):
        raise RuntimeError("boom64")

    with LanPairingServer("127.0.0.1", 0, boom, lambda t: ["x"]) as srv:
        code, resp = send_pairing_invite(srv.url, "X")
        assert code == 500 and resp == {"ok": False, "reason": "failed"}
        code, resp = send_shared_envelope(srv.url, "X")
        assert code == 500 and resp == {"ok": False, "reason": "failed"}
    # URL parsing: https is refused explicitly, bare host:port works,
    # and a dead peer reports unreachable (never a fake ok).
    try:
        lan_pairing._parse_base("https://127.0.0.1:9")
    except ValueError as exc:
        assert str(exc) == "lan_https_unsupported"
    else:
        raise AssertionError("https must be refused")
    assert lan_pairing._parse_base("127.0.0.1:4567") == ("127.0.0.1", 4567)
    code, resp = lan_status("https://127.0.0.1:9", timeout=2)
    assert code == 0 and resp["reason"] == "lan_https_unsupported"
    code, resp = lan_status("", timeout=2)
    assert code == 0 and resp["reason"] == "bad_url"
    handler_cls = make_handler(accept_invite, import_envelope)
    assert handler_cls is not None


def test_lan_unit_stdlib_only_no_new_dependency():
    tree = ast.parse((_runtime() / "lan_pairing.py").read_text())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            roots.add((node.module or "").split(".")[0])
    stdlib = sys.stdlib_module_names
    assert roots, "lan_pairing must import something"
    for r in roots:
        assert r in stdlib or r == "jumi_runtime", r
    src = (_runtime() / "lan_pairing.py").read_text()
    assert "import http.client" in src
    assert "from http.server import" in src
    for token in ("POST /v1/invite", "POST /v1/envelope", "GET  /v1/status",
                  "Cloud relay intentionally not built"):
        assert token in src, token


# -- two-device LAN proof --------------------------------------------------------


def test_lan_two_device_handshake_sync_revoke_personal_block():
    clock_a, clock_b = FakeClock(), FakeClock()
    a = _device(OWNER64, clock_a)
    b = _device(PEER64, clock_b)
    replies = []

    def accept_invite(text):
        acc, reason, pid = b.orch.accept_pairing_invite(
            text, nonce="nonce-b64-fixed"
        )
        resp = {
            "ok": acc is not None, "reason": reason, "pairing_id": pid,
            "kind": "pair_accept", "envelope": acc or "",
            "secret": "must-not-cross",
        }
        replies.append(resp)
        return resp

    def import_envelope(text):
        ok, reason, meta = b.orch.import_shared_envelope(text)
        resp = {"ok": ok, "reason": reason}
        for k in ("kind", "flow_id", "project_id", "state",
                  "grant_present", "entry_id", "grant_id",
                  "pairing_id", "envelope", "consumed"):
            if k in meta:
                resp[k] = meta[k]
        replies.append(resp)
        return resp

    with LanPairingServer("127.0.0.1", 0, accept_invite, import_envelope) as srv:
        # Pairing handshake A -> B over the LAN.
        invite, reason, pid = a.orch.create_pairing_invite(
            b.owner, pairing_id="pair-lan64", nonce="nonce-a64-fixed"
        )
        assert reason == "ok" and pid == "pair-lan64" and invite
        code, resp = send_pairing_invite(srv.url, invite)
        assert code == 200 and resp["ok"] is True
        assert resp["kind"] == "pair_accept" and resp["envelope"]
        assert "secret" not in resp
        assert "must-not-cross" not in repr(resp)
        confirm, reason, pid = a.orch.confirm_pairing(resp["envelope"])
        assert reason == "ok" and confirm
        code, resp = send_shared_envelope(srv.url, confirm)
        assert code == 200 and resp["ok"] is True
        assert a.book.find_pairing(a.owner, b.owner).state == "paired"
        assert b.book.find_pairing(b.owner, a.owner).state == "paired"

        # Project setup (direct imports, slice-58 proven), then the
        # sync itself travels over the LAN.
        fid_a, fid_b = _drive_to_space(a, b)
        gid_ab, mirror_ab, _gid_ba, _mirror_ba = _grant_both(a, b, fid_a, fid_b)
        personal_eid = a.scoped.remember(
            a.owner, SENTINEL64 + " body", MemoryScope.PERSONAL
        )
        assert personal_eid > 0
        eid = a.orch.sync_shared_project("lan sync note 64", fid_a)
        assert eid > 0
        env = _make(a, "sync", fid_a, entry_id=eid)
        code, resp = send_shared_envelope(srv.url, env)
        assert code == 200 and resp["ok"] is True and resp["kind"] == "sync"
        assert "lan sync note 64" in _project_texts(b, PEER64)
        # Personal memory stays blocked: the sentinel never crosses.
        assert SENTINEL64 not in _project_texts(b, PEER64)
        assert SENTINEL64 not in _personal_texts(b, PEER64)
        assert SENTINEL64 not in repr(resp)

        # Revoke propagates over the LAN and the next sync fails.
        assert a.ledger.revoke(gid_ab, OWNER64) is True
        env = _make(a, "revoke_grant", fid_a, grant_id=gid_ab)
        code, resp = send_shared_envelope(srv.url, env)
        assert code == 200 and resp["ok"] is True
        assert resp["kind"] == "revoke_grant"
        mirror = b.ledger.get_grant(mirror_ab)
        assert mirror is not None and mirror.revoked is True
        # The A->B sync above rides on B's grant to A; revoking A's
        # grant to B closes the B->A direction (slice-58 semantics):
        # the next LAN request in that direction must fail.
        assert b.orch.sync_shared_project(
            "after revoke lan note", fid_b) == -1
        own_b = b.scoped.remember(
            PEER64, "after revoke lan note", MemoryScope.PROJECT,
            project_id=PROJECT64, participants=(OWNER64, PEER64),
        )
        assert own_b > 0
        env_b = _make(b, "sync", fid_b, entry_id=own_b)

        def import_on_a(text):
            ok2, reason2, meta2 = a.orch.import_shared_envelope(text)
            resp2 = {"ok": ok2, "reason": reason2}
            if "kind" in meta2:
                resp2["kind"] = meta2["kind"]
            return resp2

        with LanPairingServer(
            "127.0.0.1", 0,
            lambda t: {"ok": False, "reason": "failed"}, import_on_a,
        ) as srv_a:
            code, resp = send_shared_envelope(srv_a.url, env_b)
        assert code == 403 and resp["ok"] is False
        assert resp["reason"] == "sync_denied"
        assert "after revoke lan note" not in _project_texts(a, OWNER64)
        for r in replies:
            # Handler-side dicts pre-whitelist; client replies above
            # (status 200/403 bodies) were asserted secret-free.
            assert SENTINEL64 not in repr(r)


# -- bridge LAN surfaces ---------------------------------------------------------


def test_bridge_lan_surfaces_and_handshake_over_lan():
    _bridge_reset()
    clock = FakeClock()
    try:
        # Nothing installed: every LAN surface fails closed, never raises.
        r = android_bridge.stop_lan_pairing()
        assert r["ok"] is False and r["reason"] == "not_running"
        assert r["state"] == "not_running"
        r = android_bridge.lan_pairing_status()
        assert r["ok"] is False and r["reason"] == "not_running"
        r = android_bridge.start_lan_pairing("127.0.0.1", 0)
        assert r["ok"] is False and r["reason"] == "no_shared_books"
        r = android_bridge.send_lan_pairing_invite("http://127.0.0.1:1", "")
        assert r["ok"] is False and r["reason"] == "empty_envelope"
        r = android_bridge.send_lan_envelope(None, "  ")
        assert r["ok"] is False and r["reason"] == "empty_envelope"
        r = android_bridge.lan_pairing_peer_status("https://127.0.0.1:9")
        assert r["ok"] is False and r["reason"] == "lan_https_unsupported"

        dev_a = _install_bridge_books(OWNER64, FakeClock())
        dev_b = _install_bridge_books(PEER64, FakeClock())
        r = android_bridge.start_lan_pairing("127.0.0.1", 99999)
        assert r["ok"] is False and r["reason"] == "bad_port"
        _reinstall_bridge(dev_b, PEER64)
        r = android_bridge.start_lan_pairing("127.0.0.1", 0)
        assert r["ok"] is True and r["state"] == "running"
        url = r["envelope"]
        assert url.startswith("http://127.0.0.1:")
        r = android_bridge.start_lan_pairing("127.0.0.1", 0)
        assert r["ok"] is False and r["reason"] == "already_running"
        r = android_bridge.lan_pairing_status()
        assert r["ok"] is True and r["state"] == "running"
        assert r["envelope"] == url
        r = android_bridge.lan_pairing_peer_status(url)
        assert r["ok"] is True and r["reason"] == "ok"

        # Full pairing handshake through the bridge LAN surfaces:
        # A creates the invite, B's LAN server accepts it, A confirms,
        # and the confirm travels back over the LAN envelope route.
        _reinstall_bridge(dev_a, OWNER64)
        inv = android_bridge.create_pairing_invite(
            PEER64, pairing_id="pair-bridge64", nonce="nonce-a64-bridge"
        )
        assert inv["ok"] is True and inv["envelope"]
        _reinstall_bridge(dev_b, PEER64)
        sent = android_bridge.send_lan_pairing_invite(url, inv["envelope"])
        assert sent["ok"] is True and sent["kind"] == "pair_accept"
        assert sent["envelope"]
        _reinstall_bridge(dev_a, OWNER64)
        conf = android_bridge.confirm_pairing(sent["envelope"])
        assert conf["ok"] is True and conf["envelope"]
        _reinstall_bridge(dev_b, PEER64)
        sent = android_bridge.send_lan_envelope(url, conf["envelope"])
        assert sent["ok"] is True and sent["kind"] == "pair_confirm"
        assert dev_a[3].find_pairing(OWNER64, PEER64).state == "paired"
        assert dev_b[3].find_pairing(PEER64, OWNER64).state == "paired"

        r = android_bridge.stop_lan_pairing()
        assert r["ok"] is True and r["state"] == "stopped"
        r = android_bridge.lan_pairing_status()
        assert r["ok"] is False and r["reason"] == "not_running"
        r = android_bridge.lan_pairing_peer_status(url)
        assert r["ok"] is False and r["reason"] == "unreachable"
        # close_storage stops a running LAN server too.
        r = android_bridge.start_lan_pairing("127.0.0.1", 0)
        assert r["ok"] is True
        android_bridge.close_storage()
        assert android_bridge._LAN_SERVER is None
        r = android_bridge.lan_pairing_status()
        assert r["ok"] is False and r["reason"] == "not_running"
    finally:
        _bridge_reset()


# -- phone encryption: probe degrade + explicit-key fail-closed ------------------


def _raw_payload(path):
    conn = sqlite3.connect(path)
    try:
        row = conn.execute(
            "SELECT payload FROM shared_books WHERE id = 1").fetchone()
        return row[0] if row else ""
    finally:
        conn.close()


def test_bridge_encryption_probe_degrades_to_plain_honestly():
    orig_probe = android_bridge._aes_gcm_available
    with tempfile.TemporaryDirectory() as td:
        android_bridge.close_storage()
        try:
            android_bridge._aes_gcm_available = lambda: False
            key_path = os.path.join(td, "probe64.key")
            shared_path = os.path.join(td, "probe64.db")
            assert android_bridge.configure_storage(
                os.path.join(td, "mem64.db"),
                os.path.join(td, "vault64.db"),
                OWNER64, 500, shared_path, key_path) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is False
            assert not os.path.exists(key_path)
            android_bridge.close_storage()
            # Probe true (the shipped wheel / CI cryptography): the
            # slice-63 key-file behaviour applies exactly as before.
            android_bridge._aes_gcm_available = lambda: True
            assert android_bridge.configure_storage(
                os.path.join(td, "mem64.db"),
                os.path.join(td, "vault64.db"),
                OWNER64, 500, shared_path, key_path) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is True
            assert os.path.exists(key_path)
            assert (os.stat(key_path).st_mode & 0o777) == 0o600
            android_bridge.close_storage()  # flush the encrypted save
            assert "jumi_enc" in _raw_payload(shared_path)
            assert "AES-256-GCM" in _raw_payload(shared_path)
        finally:
            android_bridge._aes_gcm_available = orig_probe
            _bridge_reset()


def test_explicit_key_store_still_fails_closed():
    clock = FakeClock()
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "explicit64.db")
        scoped, ledger, flow = make_shared_books(clock=clock)
        store = SqliteSharedBookStore(path, clock=clock, encryption_key=KEY64)
        assert store.is_encrypted() is True
        assert store.save(scoped, ledger, flow) is True
        store.close()
        for bad_key in (KEY64_WRONG, None):
            bad = SqliteSharedBookStore(path, clock=clock, encryption_key=bad_key)
            try:
                bad.load()
            except ValueError as exc:
                assert str(exc) == "bad_shared_books_snapshot"
            else:
                raise AssertionError("explicit-key store must fail closed")
            finally:
                bad.close()


# -- Jumi^2 slot load-path hardening (opt-in, slot still empty) -------------------


def _tracking_runner(calls):
    def run(prompt):
        calls.append(prompt)
        return "reply:" + prompt

    return run


def test_model_hardening_opt_in_size_sha_gguf(tmp_path):
    data = b"GGUF" + b"\x00" * 96 + b"jumi64fake"
    model = tmp_path / "jumi64.gguf"
    model.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    assert file_sha256(str(model)) == sha
    assert has_gguf_header(str(model)) is True
    assert has_gguf_header(str(tmp_path / "missing.gguf")) is False

    calls = []
    slot = OnDeviceLLM(
        manifest_from_file("jumi-1", str(model)),
        runner=_tracking_runner(calls),
        expected_size_bytes=len(data), expected_sha256=sha,
        require_gguf_header=True,
    )
    assert slot.loaded is True
    assert slot.status()["reason"] == "ok"
    p = slot.propose("hi64", [{"name": "rm_rf"}])
    assert p.kind == "answer" and p.answer == "reply:hi64"
    assert calls == ["hi64"]

    def rejected(**kw):
        c = []
        s = OnDeviceLLM(
            manifest_from_file("jumi-1", str(model)),
            runner=_tracking_runner(c), **kw)
        assert s.loaded is False
        assert s.status()["loaded"] is False
        assert s.status()["reason"] == "not_loaded"
        p2 = s.propose("hi64", [{"name": "anything"}])
        assert p2.kind == "answer" and p2.answer == ""
        assert c == [], "runner must not run when integrity fails"

    rejected(expected_size_bytes=len(data) + 1, expected_sha256=sha,
             require_gguf_header=True)
    rejected(expected_size_bytes=len(data), expected_sha256="0" * 64,
             require_gguf_header=True)
    upper = OnDeviceLLM(
        manifest_from_file("jumi-1", str(model)),
        runner=_tracking_runner([]),
        expected_size_bytes=len(data), expected_sha256=sha.upper(),
        require_gguf_header=True,
    )
    assert upper.loaded is True  # case forgiving, value strict
    rejected(expected_size_bytes=len(data),
             expected_sha256=hashlib.sha256(b"other64").hexdigest(),
             require_gguf_header=True)
    # Non-GGUF bytes with correct size/sha: rejected only when the
    # GGUF requirement is opted in; legacy default stays loaded.
    plain = tmp_path / "plain64.bin"
    pdata = b"NOPE" + b"\x01" * 96
    plain.write_bytes(pdata)
    psha = hashlib.sha256(pdata).hexdigest()
    assert has_gguf_header(str(plain)) is False
    gated = OnDeviceLLM(
        manifest_from_file("jumi-1", str(plain)),
        runner=_tracking_runner([]),
        expected_size_bytes=len(pdata), expected_sha256=psha,
        require_gguf_header=True,
    )
    assert gated.loaded is False
    legacy = OnDeviceLLM(
        manifest_from_file("jumi-1", str(plain)),
        runner=_tracking_runner([]),
    )
    assert legacy.loaded is True
    # Missing / empty files fail closed even with matching expectations.
    missing = OnDeviceLLM(
        manifest_from_file("jumi-1", str(tmp_path / "gone.gguf")),
        runner=_tracking_runner([]),
        expected_size_bytes=len(data), expected_sha256=sha,
        require_gguf_header=True,
    )
    assert missing.loaded is False
    empty = tmp_path / "empty.gguf"
    empty.write_bytes(b"")
    empty_slot = OnDeviceLLM(
        manifest_from_file("jumi-1", str(empty)),
        runner=_tracking_runner([]),
        expected_sha256=hashlib.sha256(b"").hexdigest(),
    )
    assert empty_slot.loaded is False
    # The real shipped slot is still empty and unchanged.
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    shipped = OnDeviceLLM(ModelManifest(
        "jumi-1", "/nonexistent64/models/jumi-1.gguf", "Q4_K_M", "NNAPI"))
    assert shipped.loaded is False
    assert shipped.status()["loaded"] is False


# -- source guards: QR/Kotlin/gradle/manifest wiring ------------------------------


def test_source_guards_qr_lan_encryption_wiring_slice64():
    root = _root()
    gradle = (root / "platform/android-voice/app/build.gradle.kts").read_text()
    for needle in (
        'install("cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl")',
        'install("cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl")',
        'install("chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl")',
        'install("pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl")',
        "efca75f2ad2b0e29e2c6994316af98b59fc8f28161065e599a816678f061258e",
        "87f4d395d14d77f3cbe65a3468904b35214bd68c8c34233bc0fc6422a4c0052b",
        'implementation("com.google.zxing:core:3.5.3")',
        "ca1349214a356cd7958651b2d5a0e1f3811a9c4b",
    ):
        assert needle in gradle, needle
    manifest = (root / "platform/android-voice/app/src/main/AndroidManifest.xml").read_text()
    for needle in (
        "android.permission.INTERNET",
        "android.permission.CAMERA",
        'android.hardware.camera" android:required="false"',
        'android:name=".QrScanActivity"',
    ):
        assert needle in manifest, needle
    qr_pairing = (_voice() / "QrPairing.kt").read_text()
    for needle in ("object QrPairing", "BarcodeFormat.QR_CODE",
                   "QRCodeReader", "fun encode", "fun decode"):
        assert needle in qr_pairing, needle
    qr_scan = (_voice() / "QrScanActivity.kt").read_text()
    for needle in ("class QrScanActivity", "EXTRA_TEXT",
                   "CameraDevice", "ImageReader"):
        assert needle in qr_scan, needle
    hosts = _hosts()
    bridge_iface = (_voice() / "JumiCoreBridge.kt").read_text()
    for label, text in hosts.items():
        for needle in ("startLanPairing", "stopLanPairing",
                       "lanPairingStatus", "sendLanPairingInvite",
                       "sendLanEnvelope", 'sharedCall("start_lan_pairing"',
                       "jumi-shared-books.key"):
            assert needle in text, (label, needle)
    for needle in ("fun startLanPairing", "fun stopLanPairing",
                   "fun lanPairingStatus", "fun sendLanPairingInvite",
                   "fun sendLanEnvelope"):
        assert needle in bridge_iface, needle
    shared_act = (_voice() / "SharedProjectsActivity.kt").read_text()
    for needle in ("startLanPairing", "lanPairingStatus", "stopLanPairing",
                   "sendLanPairingInvite", "sendLanEnvelope",
                   "QrScanActivity", "QrPairing.encode", "REQUEST_QR_SCAN"):
        assert needle in shared_act, needle
    bridge_src = (_runtime() / "android_bridge.py").read_text()
    for needle in ("from .lan_pairing import", "def start_lan_pairing",
                   "def stop_lan_pairing", "def lan_pairing_status",
                   "def send_lan_pairing_invite", "def send_lan_envelope",
                   "def lan_pairing_peer_status", "def _aes_gcm_available"):
        assert needle in bridge_src, needle
    fetch = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert "635693775" in fetch
    assert "small.en" in fetch


# -- docs / CI / notices slice-64 records ------------------------------------------


def test_docs_ci_notices_slice64():
    root = _root()
    audit = (root / "docs" / "OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 64"):]
    for needle in (HEAD63, PARENT62, MAIN_HEAD, "751 passed / 68 files",
                   "cryptography 42.0.8", "ZXing core 3.5.3",
                   "http.server", "635693775", "loaded=False",
                   "Cloud relay NOT built", "test_beast_slice64.py"):
        assert needle in sec, needle
    inv = (root / "docs" / "DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 64 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    for needle in (HEAD63, MAIN_HEAD, "751 passed / 68 files",
                   "cryptography==42.0.8", "cffi==1.17.1",
                   "chaquopy-libffi==3.3", "pycparser==2.22",
                   "ZXing core 3.5.3", "635693775", "loaded=False",
                   "Cloud relay NOT built", "test_beast_slice64.py"):
        assert needle in rec, needle
    arch = (root / "docs" / "ARCHITECTURE.md").read_text()
    asec = arch[arch.index("## 10. Slice 64"):]
    aflat = _norm(asec)  # arch wraps the 751/68 baseline across lines
    for needle in (HEAD63, MAIN_HEAD, "751 passed / 68 files",
                   "ZXing core", "lan_pairing.py", "635693775",
                   "snapshot_encrypted=False", "loaded=False",
                   "Cloud relay was NOT built"):
        assert needle in aflat, needle
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "cryptography==44.0.3" in workflow
    order = [_discovered_test_names().index(n) for n in (
        "test_beast_slice63.py", "test_beast_slice64.py",
        "test_architecture.py")]
    assert len(set(order)) == len(order), order
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/"
            "third_party_notices.md").read_bytes() == data
    notices = data.decode("utf-8")
    for needle in ("cryptography 42.0.8", "ZXing core 3.5.3"):
        assert needle in notices, needle
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    # Frozen three-key wire dict still exact through the bridge.
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER64
    try:
        android_bridge.set_model(ScriptedProvider([
            Proposal(kind="answer", answer="wire64 ok")]))
        out = android_bridge.handle("hello jumi64", False)
        assert set(out) == {"spoken", "status", "pending_token"}
        assert "start_lan_pairing" not in out["spoken"]
    finally:
        android_bridge.set_model(None)
        _bridge_reset()

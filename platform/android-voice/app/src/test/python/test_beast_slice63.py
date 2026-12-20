"""Slice 63 tests: always-on gateway + encryption seam + real buttons.

On top of slice 62 (d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c, parent
e1e7f4e4ce5ac17e576f193ae2af2531fc890f26), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 739 passed / 67 files
baseline. Slice 63 makes the shipped configuration always-on: the
Permission Gateway is installed by default with only a visible
explicit opt-out (`permission_gateway=False`, reported, never silent).
Patch D keeps legacy ledger-only flows working: an auto-created or
bridge mirror-mode gateway (attach_to_books=False) never attaches into
the books, while a host-supplied gateway keeps full slice-62 book
enforcement. Ledger project grants mirror into gateway rows for the
permission UI and revoke here cascades back to the ledger.

Encryption-at-rest is the CPython/CI seam only: AES-256-GCM via
`cryptography` 44.0.3 (Apache-2.0 OR BSD-3-Clause), plain v1/v2
readable and migratable, wrong key fail-closed with a generic error.
Shipped Android hosts pass NO key path (no Chaquopy Android wheel for
cryptography), so on-device snapshot_encrypted=False is reported
honestly - encryption on device is never claimed. Permission Allow
once/session/timed/Deny/Revoke and Memory Inspect/Delete-first/Export
buttons are real in both Kotlin hosts; Deny creates nothing; there is
no Memory edit button because the store has no edit API. Frozen
three-key wire dict and empty Jumi^2 slot (loaded=False) unchanged.
Pixel proof deferred by Rizvi order; not device-verified.
"""

import base64
import hashlib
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

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.memory import LongTermMemory, MemoryScope  # noqa: E402
from jumi_runtime.model import Proposal  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.on_device_llm import ModelManifest, OnDeviceLLM  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402
from jumi_runtime.router import MODEL_SLOT  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    _validate_encryption_key,
    decrypt_snapshot_payload,
    encrypt_snapshot_payload,
    export_shared_books,
    make_shared_books,
)

HEAD62 = "d7709f4d77c9bb7624d6ef405bcb9364aff1bb0c"
PARENT61 = "e1e7f4e4ce5ac17e576f193ae2af2531fc890f26"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397
OWNER63 = "owner63"
PEER63 = "peer63"
PROJ63 = "proj-63"
FILE63 = "alpha63.txt"
SENTINEL63 = "SENTINEL-PRIVATE-63-do-not-leak"
KEY63 = bytes(range(32))
KEY63_WRONG = bytes(reversed(range(32)))


class FakeClock:
    def __init__(self, t=1000.0):
        self.t = float(t)

    def __call__(self):
        return self.t


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


def _java():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _norm(t):
    return " ".join(t.split())


def _bridge_cleanup():
    try:
        android_bridge.close_storage()
    finally:
        android_bridge._OWNER = "local"
        android_bridge._MEMORY = None


def _status_keys_ok(status):
    assert set(status) == {
        "installed", "opt_out", "snapshot_encrypted",
        "grants", "active", "revoked", "audit_entries",
    }


# -- always-on default + visible opt-out ---------------------------------------


def test_always_on_default_installed_objects_and_sqlite_no_key():
    clock = FakeClock()
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER63
    try:
        scoped, ledger, flow = make_shared_books(clock=clock)
        assert android_bridge.configure_shared_books(
            scoped, ledger, flow) is True
        status = android_bridge.permission_gateway_status()
        _status_keys_ok(status)
        assert status["installed"] is True
        assert status["opt_out"] is False
        assert status["snapshot_encrypted"] is False
        gw = android_bridge._PERMISSION_GATEWAY
        assert gw is not None
        # Patch D mirror mode: installed and reported, never attached.
        assert gw.attach_to_books is False
        assert getattr(scoped, "_permission_gateway", None) is None
        assert getattr(flow, "_permission_gateway", None) is None
        grants = android_bridge.permission_gateway_grants()
        assert grants["installed"] is True
        assert grants["opt_out"] is False
        assert grants["snapshot_encrypted"] is False
    finally:
        _bridge_cleanup()
    # Shipped sqlite shape with no key: still always-on, honestly plain.
    with tempfile.TemporaryDirectory() as td:
        android_bridge._OWNER = OWNER63
        try:
            path = os.path.join(td, "books63.db")
            assert android_bridge.configure_shared_books(
                sqlite_path=path, clock=FakeClock()) is True
            status = android_bridge.permission_gateway_status()
            _status_keys_ok(status)
            assert status["installed"] is True
            assert status["opt_out"] is False
            assert status["snapshot_encrypted"] is False
        finally:
            _bridge_cleanup()


def test_visible_opt_out_reported_and_orchestrator_sources():
    clock = FakeClock()
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER63
    try:
        scoped, ledger, flow = make_shared_books(clock=clock)
        assert android_bridge.configure_shared_books(
            scoped, ledger, flow, permission_gateway=False) is True
        status = android_bridge.permission_gateway_status()
        _status_keys_ok(status)
        assert status["installed"] is False
        assert status["opt_out"] is True
        grants = android_bridge.permission_gateway_grants()
        assert grants["installed"] is False
        assert grants["opt_out"] is True
        denied = android_bridge.grant_permission_gateway(
            PEER63, "peer", "file", FILE63, ("read",), by=OWNER63)
        assert denied["ok"] is False and denied["reason"] == "no_gateway"
    finally:
        _bridge_cleanup()
    with tempfile.TemporaryDirectory() as td:
        android_bridge._OWNER = OWNER63
        try:
            assert android_bridge.configure_shared_books(
                sqlite_path=os.path.join(td, "opt63.db"),
                clock=FakeClock(), permission_gateway=False) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is False
            assert status["opt_out"] is True
        finally:
            _bridge_cleanup()
    # Orchestrator: default auto (mirror mode), explicit False is opt_out.
    auto = Orchestrator(owner=OWNER63, clock=clock)
    assert auto.permission_gateway is not None
    assert auto.permission_gateway_source == "auto"
    assert auto.permission_gateway_opt_out is False
    assert auto.permission_gateway.attach_to_books is False
    assert getattr(auto.scoped_memory, "_permission_gateway", None) is None
    assert getattr(auto.shared_project_flow, "_permission_gateway", None) is None
    opted = Orchestrator(owner=OWNER63, clock=clock, permission_gateway=False)
    assert opted.permission_gateway is None
    assert opted.permission_gateway_source == "opt_out"
    assert opted.permission_gateway_opt_out is True


# -- Patch D: legacy ledger-only flows + supplied enforcement ------------------


def test_patchd_legacy_ledger_only_orchestrator_flows_intact():
    orch = Orchestrator(owner="rizvi63-jumi", clock=FakeClock())
    assert orch.permission_gateway_source == "auto"
    fid = orch.start_shared_project(PROJ63, PEER63)
    assert fid
    assert orch.check_shared_project(fid) is True
    assert orch.approve_shared_project(fid, PEER63) is True
    assert orch.create_shared_space(fid) is True
    assert orch.sync_shared_project("owner note too early63") == -1
    assert orch.network_ledger.grant(
        "rizvi63-jumi", PEER63, ResourceKind.PROJECT, PROJ63,
        ("read", "write")) != ""
    assert orch.network_ledger.grant(
        PEER63, "rizvi63-jumi", ResourceKind.PROJECT, PROJ63,
        ("read", "write")) != ""
    entry = orch.sync_shared_project("owner sync63 body")
    assert entry > 0
    peer_entry = orch.sync_shared_project("peer sync63 body", by=PEER63)
    assert peer_entry > 0
    rows = orch.recall_scoped(
        requester=PEER63, scope="project", project_id=PROJ63)
    texts = [e.text for e in rows]
    assert "owner sync63 body" in texts
    assert "peer sync63 body" in texts
    assert orch.revoke_shared_project(fid) is True
    assert orch.sync_shared_project("late sync63 body") == -1


def test_supplied_gateway_still_enforces_books_slice62():
    clock = FakeClock()
    scoped, ledger, flow = make_shared_books(clock=clock)
    gw = PermissionGateway(OWNER63, ledger=ledger, clock=clock)
    scoped.set_permission_gateway(gw)
    flow.set_permission_gateway(gw)
    fid = flow.start(PROJ63, OWNER63, PEER63)
    assert fid and flow.check_permission(fid) is True
    assert flow.approve(fid, PEER63) is True
    assert flow.create_shared_space(fid, OWNER63) is True
    assert ledger.grant(OWNER63, PEER63, ResourceKind.PROJECT, PROJ63,
                        ("write",)) != ""
    # Ledger write alone is NOT enough once a gateway is attached.
    assert flow.sync(fid, PEER63, "denied63 body", confirmed=True) == -1
    gid = gw.grant(OWNER63, PEER63, "peer", "memory", "",
                   capabilities=("write",), memory_scope="project",
                   project_id=PROJ63)
    assert gid
    assert flow.sync(fid, PEER63, "allowed63 body", confirmed=True) > 0


# -- bridge mirror + revoke cascade + owner bind -------------------------------


def _bridge_flow_ready():
    started = android_bridge.start_shared_project(PROJ63, PEER63)
    assert started["ok"] is True, started
    fid = started["flow_id"]
    assert android_bridge.check_shared_project(fid)["ok"] is True
    assert android_bridge.approve_shared_project(fid, by=PEER63)["ok"] is True
    assert android_bridge.create_shared_space(fid)["ok"] is True
    return fid


def test_bridge_mirror_grant_and_revoke_immediacy():
    clock = FakeClock()
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER63
    try:
        scoped, ledger, flow = make_shared_books(clock=clock)
        assert android_bridge.configure_shared_books(
            scoped, ledger, flow) is True
        fid = _bridge_flow_ready()
        granted = android_bridge.grant_shared_project(
            fid, actions=("write",))
        assert granted["ok"] is True, granted
        panel = android_bridge.permission_gateway_grants()
        assert panel["installed"] is True
        assert PEER63 in panel["grants_text"]
        assert PROJ63 in panel["grants_text"]
        assert "memory,project" in panel["grants_text"] or \
            "memory,,read+write" in panel["grants_text"]
        # The mirrored row is the one the UI lists for this peer/project.
        mirror_id = ""
        for line in panel["grants_text"].split(";"):
            parts = line.split(",")
            if len(parts) >= 9 and parts[1] == PEER63 and parts[8] == PROJ63:
                mirror_id = parts[0]
        assert mirror_id.startswith("gw-"), panel["grants_text"]
        synced = android_bridge.sync_shared_project(
            "mirror63 sync body", fid, by=PEER63)
        assert synced["ok"] is True and synced["entry_id"] > 0, synced
        revoked = android_bridge.revoke_permission_grant(
            mirror_id, by=OWNER63)
        assert revoked["ok"] is True, revoked
        # Cascade: the ledger counterpart is gone, next sync denied.
        active = [
            g for g in ledger.grants_for(
                kind="project", resource_id=PROJ63, active_only=True)
            if g.grantee == PEER63
        ]
        assert active == []
        denied = android_bridge.sync_shared_project(
            "after revoke63 body", fid, by=PEER63)
        assert denied["ok"] is False and denied["entry_id"] == -1
    finally:
        _bridge_cleanup()


def test_bridge_owner_bind_after_configure_empty_gateway():
    clock = FakeClock()
    android_bridge.close_storage()
    # Stale owner at configure time (the slice-58 order), fixed after.
    android_bridge._OWNER = "local"
    try:
        scoped, ledger, flow = make_shared_books(clock=clock)
        assert android_bridge.configure_shared_books(
            scoped, ledger, flow) is True
        android_bridge._OWNER = OWNER63
        fid = _bridge_flow_ready()
        assert android_bridge.grant_shared_project(
            fid, actions=("write",))["ok"] is True
        gw = android_bridge._PERMISSION_GATEWAY
        assert gw is not None and gw.owner_id == OWNER63
        panel = android_bridge.permission_gateway_grants()
        assert PEER63 in panel["grants_text"]
        assert android_bridge.sync_shared_project(
            "bound63 sync body", fid, by=PEER63)["ok"] is True
    finally:
        _bridge_cleanup()


# -- encryption seam (CPython/CI only) ------------------------------------------


def test_encryption_roundtrip_wrong_key_and_no_key_fail_closed():
    plain = json.dumps({"version": 2, "marker": SENTINEL63}, sort_keys=True)
    enc = encrypt_snapshot_payload(plain, KEY63)
    assert SENTINEL63 not in enc
    env = json.loads(enc)
    assert env["jumi_enc"] == 1 and env["alg"] == "AES-256-GCM"
    assert len(base64.b64decode(env["nonce"])) == 12
    assert decrypt_snapshot_payload(enc, KEY63) == plain
    # Plain payloads pass through with or without a key (v1/v2 readable).
    assert decrypt_snapshot_payload(plain, KEY63) == plain
    assert decrypt_snapshot_payload(plain, None) == plain
    for bad_key in (KEY63_WRONG, None):
        try:
            decrypt_snapshot_payload(enc, bad_key)
        except ValueError as exc:
            assert str(exc) == "bad_shared_books_snapshot"
            assert SENTINEL63 not in str(exc)
        else:
            raise AssertionError("wrong/no key must fail closed")
    # Tampered ciphertext fails closed the same generic way.
    tampered = dict(env)
    ct = bytearray(base64.b64decode(env["ct"]))
    ct[0] ^= 1
    tampered["ct"] = base64.b64encode(bytes(ct)).decode("ascii")
    try:
        decrypt_snapshot_payload(json.dumps(tampered), KEY63)
    except ValueError as exc:
        assert str(exc) == "bad_shared_books_snapshot"
    else:
        raise AssertionError("tampered envelope must fail closed")
    try:
        _validate_encryption_key(b"short63")
    except ValueError as exc:
        assert str(exc) == "bad_encryption_key"
    else:
        raise AssertionError("short key must be rejected")


def _raw_payload(path):
    conn = sqlite3.connect(path)
    try:
        row = conn.execute(
            "SELECT payload FROM shared_books WHERE id = 1").fetchone()
        return row[0] if row else ""
    finally:
        conn.close()


def test_sqlite_encrypted_store_roundtrip_plain_and_v1_migration():
    clock = FakeClock()
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "enc63.db")
        scoped, ledger, flow = make_shared_books(clock=clock)
        eid = scoped.remember(
            OWNER63, SENTINEL63 + " body63", MemoryScope.PROJECT,
            project_id=PROJ63, participants=(OWNER63, PEER63))
        assert eid > 0
        plain_store = SqliteSharedBookStore(path, clock=clock)
        assert plain_store.is_encrypted() is False
        assert plain_store.save(scoped, ledger, flow) is True
        plain_store.close()
        assert SENTINEL63 in _raw_payload(path)  # honest plain pre-key
        # Keyed store reads the plain v2 snapshot, migrates on save.
        keyed = SqliteSharedBookStore(path, clock=clock, encryption_key=KEY63)
        assert keyed.is_encrypted() is True
        loaded = keyed.load()
        assert loaded is not None
        assert loaded[0].entry_by_id(eid) is not None
        assert keyed.save(loaded[0], loaded[1], loaded[2]) is True
        keyed.close()
        raw = _raw_payload(path)
        assert SENTINEL63 not in raw
        assert "jumi_enc" in raw and "AES-256-GCM" in raw
        # Wrong key / no key against the envelope: fail closed.
        for store_key in (KEY63_WRONG, None):
            bad = SqliteSharedBookStore(
                path, clock=clock, encryption_key=store_key)
            try:
                bad.load()
            except ValueError as exc:
                assert str(exc) == "bad_shared_books_snapshot"
                assert SENTINEL63 not in str(exc)
            else:
                raise AssertionError("envelope must fail closed")
            finally:
                bad.close()
        reopened = SqliteSharedBookStore(
            path, clock=clock, encryption_key=KEY63)
        assert reopened.load()[0].entry_by_id(eid) is not None
        reopened.close()
        # A plain v1 snapshot (no pairing section) loads and migrates.
        v1_path = os.path.join(td, "v163.db")
        scoped2, ledger2, flow2 = make_shared_books(clock=clock)
        state = export_shared_books(scoped2, ledger2, flow2)
        v1 = {k: v for k, v in state.items() if k != "pairing_book"}
        v1["version"] = 1
        seed = SqliteSharedBookStore(v1_path, clock=clock)
        seed._db.execute(
            "INSERT OR REPLACE INTO shared_books (id, payload) VALUES (1, ?)",
            (json.dumps(v1, sort_keys=True),))
        seed._db.commit()
        seed.close()
        migr = SqliteSharedBookStore(
            v1_path, clock=clock, encryption_key=KEY63)
        assert migr.load() is not None
        trip = migr.load()
        assert migr.save(trip[0], trip[1], trip[2]) is True
        migr.close()
        assert "jumi_enc" in _raw_payload(v1_path)


def test_configure_storage_key_file_encrypted_and_bare_plain():
    with tempfile.TemporaryDirectory() as td:
        android_bridge.close_storage()
        try:
            key_path = os.path.join(td, "books63.key")
            shared_path = os.path.join(td, "books63.db")
            assert android_bridge.configure_storage(
                os.path.join(td, "mem63.db"),
                os.path.join(td, "vault63.db"),
                OWNER63, 500, shared_path, key_path) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is True
            assert os.path.exists(key_path)
            assert (os.stat(key_path).st_mode & 0o777) == 0o600
            raw = _raw_payload(shared_path)
            assert "jumi_enc" in raw and "AES-256-GCM" in raw
            created = android_bridge.grant_permission_gateway(
                PEER63, "peer", "file", FILE63, ("read",), by=OWNER63)
            assert created["ok"] is True
            android_bridge.close_storage()
            # Same key file: encrypted snapshot + gateway grant restored.
            assert android_bridge.configure_storage(
                os.path.join(td, "mem63.db"),
                os.path.join(td, "vault63.db"),
                OWNER63, 500, shared_path, key_path) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is True
            assert status["active"] >= 1
        finally:
            _bridge_cleanup()
        # No key path (the shipped Android shape): installed, plain.
        android_bridge.close_storage()
        try:
            plain_path = os.path.join(td, "plain63.db")
            assert android_bridge.configure_storage(
                os.path.join(td, "mem63b.db"),
                os.path.join(td, "vault63b.db"),
                OWNER63, 500, plain_path) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is False
        finally:
            _bridge_cleanup()


# -- owner memory surfaces ------------------------------------------------------


def test_memory_owner_surfaces_inspect_export_forget_no_edit():
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER63
    mem = LongTermMemory()
    android_bridge._MEMORY = mem
    try:
        a = mem.remember(OWNER63, "mem63 alpha", source="chat")
        b = mem.remember(OWNER63, "mem63 bravo", source="note")
        mem.remember(PEER63, "peer63 secret body", source="chat")
        assert a > 0 and b > 0
        seen = android_bridge.memory_inspect()
        assert seen["ok"] is True and seen["count"] == 2
        assert f"{a}|chat|mem63 alpha" in seen["entries_text"]
        assert f"{b}|note|mem63 bravo" in seen["entries_text"]
        assert "peer63 secret body" not in seen["entries_text"]
        exported = android_bridge.memory_export_text()
        assert exported["ok"] is True
        assert "mem63 alpha" in exported["export_text"]
        assert "mem63 bravo" in exported["export_text"]
        assert "peer63 secret body" not in exported["export_text"]
        bad = android_bridge.memory_forget("bogus63")
        assert bad["ok"] is False and bad["reason"] == "bad_entry_id"
        missing = android_bridge.memory_forget(99999)
        assert missing["ok"] is False and missing["reason"] == "not_forgotten"
        gone = android_bridge.memory_forget(a)
        assert gone["ok"] is True and gone["reason"] == "forgotten"
        after = android_bridge.memory_inspect()
        assert after["count"] == 1
        assert "mem63 alpha" not in after["entries_text"]
        # No store: honest no_memory, never an invented empty success.
        android_bridge._MEMORY = None
        none_seen = android_bridge.memory_inspect()
        assert none_seen["ok"] is False and none_seen["reason"] == "no_memory"
        none_forget = android_bridge.memory_forget(b)
        assert none_forget["ok"] is False and none_forget["reason"] == "no_memory"
        # Honesty guard: no edit surface exists (no store edit API).
        bridge_text = (_runtime() / "android_bridge.py").read_text()
        assert "def memory_edit" not in bridge_text
    finally:
        _bridge_cleanup()


# -- Kotlin parity + Deny creates nothing + no-key shipped hosts ---------------


def test_kotlin_parity_and_deny_creates_nothing():
    chaq = (_java() / "ChaquopyVoiceTransport.kt").read_text()
    runtime = (_java() / "JumiRuntime.kt").read_text()
    core = (_java() / "JumiCoreBridge.kt").read_text()
    main = (_java() / "MainActivity.kt").read_text()
    strings = (
        _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    ).read_text()
    for text in (chaq, runtime):
        assert "PermissionGatewayTransport" in text
        assert "MemoryPanelTransport" in text
        for token in (
            "permissionGatewayStatus", "permissionGatewayGrants",
            "grantPermissionGateway", "revokePermissionGrant",
            "memoryInspect", "memoryExport", "memoryForget",
        ):
            assert token in text, token
        # Slice 64 supersedes the slice-63 no-key claim: both hosts now
        # pass the app-private key file path (6th configure arg).
        assert "sharedEncryptionKeyPath" not in text
        assert "encryptionKeyPath" not in text
        assert "jumi-shared-books.key" in text
        assert "configure_storage" in text
    assert "snapshot_encrypted=False" in chaq
    assert "jumi-shared-books.key" in runtime  # slice 64: key path now passed
    assert "Gateway stays always-on" in runtime
    for token in (
        "interface PermissionGatewayTransport",
        "interface MemoryPanelTransport",
        "fun permissionGatewayStatus()", "fun grantPermissionGateway(",
        "fun revokePermissionGrant(", "fun memoryInspect()",
        "fun memoryExport()", "fun memoryForget(",
    ):
        assert token in core, token
    # Real buttons with real handlers; Deny body creates nothing.
    for token in (
        'onAllowTemplate("once", null)',
        'onAllowTemplate("session", null)',
        'onAllowTemplate("timed", 300)',
        "onDenyTemplate()", "onRevokeTemplate()",
        "onMemoryInspect()", "onMemoryDeleteFirst()", "onMemoryExport()",
    ):
        assert token in main, token
    deny = main[main.index("private fun onDenyTemplate()"):
                main.index("private fun onRevokeTemplate()")]
    assert "grantPermissionGateway" not in deny
    assert ".grant(" not in deny
    allow = main[main.index("private fun onAllowTemplate("):
                 main.index("private fun onDenyTemplate()")]
    assert "grantPermissionGateway" in allow
    assert '"peer-device"' in allow and '"home"' in allow
    assert "memory_edit" not in main
    assert "R.string.memory_edit" not in main
    assert "89" not in main.replace("1989", "")
    for name in (
        "perm_allow_once", "perm_allow_session", "perm_allow_timed",
        "perm_deny", "perm_revoke", "perm_refresh",
        "memory_inspect_button", "memory_delete_first_button",
        "memory_export_button",
    ):
        assert f'name="{name}"' in strings, name
    assert 'name="memory_edit' not in strings


# -- docs / CI / frozen invariants ----------------------------------------------


def test_docs_ci_notices_and_frozen_invariants_slice63():
    root = _root()
    audit = (root / "docs" / "OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 63"):]
    for needle in (HEAD62, PARENT61, MAIN_HEAD, "739 passed / 67 files",
                   "cryptography", "44.0.3", "Apache-2.0 OR BSD-3-Clause",
                   "snapshot_encrypted=False", "loaded=False",
                   "test_beast_slice63.py", "Patch D", "mirror"):
        assert needle in sec, needle
    inv = (root / "docs" / "DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 63 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    for needle in (HEAD62, MAIN_HEAD, "739 passed / 67 files",
                   "cryptography", "44.0.3", "Apache-2.0 OR BSD-3-Clause",
                   "snapshot_encrypted=False", "loaded=False",
                   "test_beast_slice63.py", "test-only"):
        assert needle in rec, needle
    assert "slice57" in rec and "slice58" in rec and "slice61" in rec
    arch = (root / "docs" / "ARCHITECTURE.md").read_text()
    asec = arch[arch.index("## 9. Slice 63"):]
    for needle in (HEAD62, MAIN_HEAD, "739 passed / 67 files",
                   "cryptography", "snapshot_encrypted=False",
                   "Patch D", "loaded=False"):
        assert needle in asec, needle
    # CI: cryptography pinned CI-only, slice63 right after slice62.
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "cryptography==44.0.3" in workflow
    order = [_discovered_test_names().index(n) for n in (
        "test_beast_slice62.py", "test_beast_slice63.py",
        "test_architecture.py")]
    assert len(set(order)) == len(order), order
    gradle = (
        root / "platform/android-voice/app/build.gradle.kts").read_text()
    assert "cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl" in gradle  # slice 64: Chaquopy wheel ships
    # Notices byte-identical; frozen slot and wire unchanged.
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/"
            "third_party_notices.md").read_bytes() == data
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    llm = OnDeviceLLM(ModelManifest(
        "jumi-1", "/nonexistent63/models/jumi-1.gguf", "Q4_K_M", "NNAPI"))
    assert llm.loaded is False
    manifest = (root / "platform/android-voice/app/src/main/"
                "AndroidManifest.xml").read_text()
    assert "android.permission.INTERNET" in manifest  # slice 64 LAN
    assert "android.permission.CAMERA" in manifest  # slice 64 QR scan
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True).stdout.splitlines()
    for p_ in tracked:
        assert not p_.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p_
    # Frozen three-key wire dict still exact through the bridge.
    android_bridge.close_storage()
    android_bridge._OWNER = OWNER63
    try:
        android_bridge.set_model(ScriptedProvider([
            Proposal(kind="answer", answer="wire63 ok")]))
        out = android_bridge.handle("hello jumi63", False)
        assert set(out) == {"spoken", "status", "pending_token"}
    finally:
        android_bridge.set_model(None)
        _bridge_cleanup()

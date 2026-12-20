"""Relay-token threading + snapshot Keystore bridge seam tests.

Remaining-work episode on top of 132b3cd (feat only):

A) Kotlin relay-token threading: the v3 bearer token now travels
   Kotlin host -> Python bridge -> relay client. At rest it is
   AES-256-GCM encrypted under an AndroidKeyStore key
   (RelayTokenStore, alias jumi_relay_token_v1) in the existing
   jumi_relay prefs; the panel field is a password field, cleared
   after save, and the value never reaches logs/status/chat.
   Empty token stays fail-closed against protocol v3.

B) Snapshot encryption bridge: when the Chaquopy cryptography
   wheel cannot load on a device/build, the Kotlin
   AndroidKeyStore AES-GCM bridge (SnapshotKeystoreBridge) takes
   over the same slice-63 envelope. A supplied-but-unusable or
   failing bridge refuses saves (False, nothing written) - never
   a silent plaintext write from an engaged encrypted store.
   On-device snapshot_encrypted=True proof still needs a real
   phone; these tests prove the seam with a fake bridge only.

C) Relay v3 live deploy was NOT done in this episode (no wrangler
auth on the Computer, token-to-phone delivery is an owner step,
and deploying v3 before the owner's installed app carries a
token would break token-less clients). See the episode report.
"""

import base64
import inspect
import os
import sqlite3
import sys
import tempfile
from pathlib import Path


def _discovered_test_names():
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))


sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.shared_books import (  # noqa: E402
    SqliteSharedBookStore,
    make_shared_books,
)


def _read(rel: str) -> str:
    # parents: [0]=python [1]=test [2]=src [3]=app
    root = Path(__file__).resolve().parents[3]
    return (root / rel).read_text(encoding="utf-8")


def _kotlin(name: str) -> str:
    return _read(f"src/main/java/dev/jumi/voice/{name}")


class FakeSnapshotBridge:
    """Simulates SnapshotKeystoreBridge (Kotlin) in Python."""

    def __init__(self, key=None, available=True, fail=False):
        self.key = key if key is not None else os.urandom(32)
        self.available = available
        self.fail = fail

    def snapshot_bridge_available(self):
        return self.available

    def snapshot_encrypt_b64(self, nonce_b64, plain_b64):
        if self.fail:
            raise RuntimeError("bridge boom")
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        return base64.b64encode(
            AESGCM(self.key).encrypt(
                base64.b64decode(nonce_b64),
                base64.b64decode(plain_b64),
                None,
            )
        ).decode("ascii")

    def snapshot_decrypt_b64(self, nonce_b64, ct_b64):
        if self.fail:
            raise RuntimeError("bridge boom")
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        return base64.b64encode(
            AESGCM(self.key).decrypt(
                base64.b64decode(nonce_b64),
                base64.b64decode(ct_b64),
                None,
            )
        ).decode("ascii")


def _raw_row(path):
    db = sqlite3.connect(path)
    try:
        row = db.execute(
            "SELECT payload FROM shared_books WHERE id = 1"
        ).fetchone()
        return None if row is None else row[0]
    finally:
        db.close()


# -- A: Kotlin threading shape --------------------------------------------


def test_kotlin_relay_token_threading_shape():
    core = _kotlin("JumiCoreBridge.kt")
    assert "relayToken: String = \"\"" in core
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        host = _kotlin(name)
        assert "relayToken: String," in host, name
        assert 'relayCall("configure_relay_endpoint", endpoint, relayToken)' in host, name
        assert "RelayTokenStore.load(context.applicationContext)" in host, name
        assert "SnapshotKeystoreBridge()" in host, name
    main = _kotlin("MainActivity.kt")
    start = main.index("private fun saveRelayEndpoint")
    body = main[start:start + 1700]
    assert "RelayTokenStore.save(this, enteredToken)" in body
    assert "RelayTokenStore.load(this)" in body
    assert "effective, effectiveToken" in body
    # Password field, cleared after save, added to the panel rows.
    assert "TYPE_TEXT_VARIATION_PASSWORD" in main
    assert "relayTokenInput.text.clear()" in main
    assert "rows.addView(relayTokenInput)" in main
    strings = _read("src/main/res/values/strings.xml")
    assert "relay_token_hint" in strings


def test_token_and_bridge_kotlin_never_log_values():
    for name in ("RelayTokenStore.kt", "SnapshotKeystoreBridge.kt"):
        src = _kotlin(name)
        assert "Log." not in src, name
        assert "println" not in src, name
    store = _kotlin("RelayTokenStore.kt")
    assert 'KEY_ALIAS = "jumi_relay_token_v1"' in store
    assert "token_enc" in store
    bridge = _kotlin("SnapshotKeystoreBridge.kt")
    assert 'keyAlias: String = "jumi_snapshot_v1"' in bridge
    assert "fun snapshot_bridge_available()" in bridge
    assert "fun snapshot_encrypt_b64(" in bridge
    assert "fun snapshot_decrypt_b64(" in bridge


def test_configure_storage_signature_order():
    params = list(inspect.signature(android_bridge.configure_storage).parameters)
    assert params.index("relay_token") == params.index("local_photos_dir") + 1
    assert params.index("snapshot_bridge") == params.index("relay_token") + 1


def test_relay_token_threaded_but_never_echoed():
    android_bridge.close_storage()
    try:
        assert android_bridge.configure_storage(
            relay_endpoint="https://jumi-relay.rizvikhan157.workers.dev",
            relay_token="test-token-value-123",
        ) is True
        status = android_bridge.relay_status()
        assert status["token_configured"] is True
        assert "test-token-value-123" not in repr(status)
        configured = android_bridge.configure_relay_endpoint(
            "https://jumi-relay.rizvikhan157.workers.dev",
            "second-token-value-456",
        )
        assert configured["ok"] is True
        assert "second-token-value-456" not in repr(configured)
        # Empty token stays fail-closed shape-wise: not configured.
        cleared = android_bridge.configure_relay_endpoint(
            "https://jumi-relay.rizvikhan157.workers.dev", ""
        )
        assert cleared["token_configured"] is False
    finally:
        android_bridge.close_storage()


# -- B: snapshot bridge seam ----------------------------------------------


def test_snapshot_bridge_store_roundtrip_and_envelope():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books.db")
        bridge = FakeSnapshotBridge()
        store = SqliteSharedBookStore(path, snapshot_bridge=bridge)
        try:
            assert store.is_encrypted() is True
            triple = make_shared_books()
            assert store.save(triple[0], triple[1], triple[2]) is True
            raw = _raw_row(path)
            assert raw is not None
            assert '"jumi_enc"' in raw and "AES-256-GCM" in raw
            reopened = SqliteSharedBookStore(path, snapshot_bridge=bridge)
            try:
                assert reopened.load() is not None
            finally:
                reopened.close()
        finally:
            store.close()


def test_snapshot_bridge_wrong_key_fails_closed():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books.db")
        bridge = FakeSnapshotBridge()
        store = SqliteSharedBookStore(path, snapshot_bridge=bridge)
        try:
            triple = make_shared_books()
            assert store.save(triple[0], triple[1], triple[2]) is True
        finally:
            store.close()
        wrong = FakeSnapshotBridge()
        bad = SqliteSharedBookStore(path, snapshot_bridge=wrong)
        try:
            raised = False
            try:
                bad.load()
            except ValueError:
                raised = True
            assert raised is True
        finally:
            bad.close()


def test_snapshot_bridge_failure_refuses_save_writes_nothing():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books.db")
        failing = FakeSnapshotBridge(fail=True)
        store = SqliteSharedBookStore(path, snapshot_bridge=failing)
        try:
            assert store.is_encrypted() is True
            triple = make_shared_books()
            assert store.save(triple[0], triple[1], triple[2]) is False
            assert _raw_row(path) is None
        finally:
            store.close()
        unusable = FakeSnapshotBridge(available=False)
        dead = SqliteSharedBookStore(path, snapshot_bridge=unusable)
        try:
            assert dead.is_encrypted() is False
            triple = make_shared_books()
            assert dead.save(triple[0], triple[1], triple[2]) is False
            assert _raw_row(path) is None
        finally:
            dead.close()


def test_plain_legacy_snapshot_readable_by_bridge_store():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "books.db")
        plain = SqliteSharedBookStore(path)
        try:
            assert plain.is_encrypted() is False
            triple = make_shared_books()
            assert plain.save(triple[0], triple[1], triple[2]) is True
            assert '"jumi_enc"' not in (_raw_row(path) or "")
        finally:
            plain.close()
        bridged = SqliteSharedBookStore(
            path, snapshot_bridge=FakeSnapshotBridge()
        )
        try:
            assert bridged.load() is not None
            triple = make_shared_books()
            assert bridged.save(triple[0], triple[1], triple[2]) is True
            assert '"jumi_enc"' in (_raw_row(path) or "")
        finally:
            bridged.close()


def test_configure_storage_uses_bridge_when_wheel_missing():
    original_probe = android_bridge._aes_gcm_available
    android_bridge._aes_gcm_available = lambda: False
    android_bridge.close_storage()
    try:
        with tempfile.TemporaryDirectory() as td:
            key_path = os.path.join(td, "books.key")
            shared_path = os.path.join(td, "books.db")
            assert android_bridge.configure_storage(
                os.path.join(td, "mem.db"),
                os.path.join(td, "vault.db"),
                "local", 500, shared_path, key_path,
                snapshot_bridge=FakeSnapshotBridge(),
            ) is True
            status = android_bridge.permission_gateway_status()
            assert status["installed"] is True
            assert status["snapshot_encrypted"] is True
            # Bridge path: the cryptography key file is not created.
            assert not os.path.exists(key_path)
            raw = _raw_row(shared_path)
            assert raw is not None and '"jumi_enc"' in raw
    finally:
        android_bridge._aes_gcm_available = original_probe
        android_bridge.close_storage()

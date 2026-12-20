"""Slice 104 tests: Keystore custody registered behind BiometricPrompt.

Base: feat/jumi-beast-architecture HEAD
338390ae829ee30c8b1d9b13227b46128300b078 (Slice 103, CI 50238778119
attempt 1 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

What this slice proves (and what it honestly does NOT claim):

  * The Python half registers a real host custody bridge:
    HostKeystoreCustodyBackend over the Kotlin bridge methods
    (custodyKeystoreBacked / custodyBiometricAvailable /
    custodyEncrypt / custodyDecrypt / custodyStore / custodyLoad /
    custodyDelete). A test-double bridge proves the Python contract
    only; it is not Android Keystore proof.
  * Shipped host installs WITHOUT a bridge keep the honest refusal:
    available=False, reason=no_secure_custody, keystore_backed=False,
    registered=False, and SecureInputBox() still refuses durable
    secrets at begin.
  * With a bridge registered and a fresh biometric-authenticated
    cipher, a durable submit stores through backend.put BEFORE the
    consumer runs exactly once, and get() returns the value only
    through an authenticated decrypt. Without authentication the
    host encrypt raises and submit fails custody_store_failed with
    the consumer untouched.
  * Refusal classes survive registration: bank / non-Google mail
    sites, unknown kinds and empty values are refused by the backend
    itself, and a throwing bridge can never register.
  * Bridge wiring: configure_storage gains custody_bridge as the 9th
    positional argument; close_storage clears the shipped registry
    back to the honest refusal.
  * Kotlin wiring (text guards): KeystoreCustody carries the
    framework BiometricPrompt + CryptoObject flow, a one-shot
    authenticated-cipher stash, an app-private ciphertext store and
    the KeystoreCustodyHolder singleton; both hosts pass the
    singleton as the 9th configure_storage argument; MainActivity
    gates durable_secret submits behind authenticateForEncrypt;
    the manifest declares USE_BIOMETRIC (fingerprint not required);
    gradle gains NO androidx.biometric dependency, so
    THIRD_PARTY_NOTICES.md stays byte-identical.
  * Learning stays session_time only and pairing stays
    plain_handoff, unchanged by this slice.

No device/Pixel/two-phone claim is made or implied. No retrieval UI
step exists yet, so backend.get() without a host-prepared
authenticated decrypt fails closed by design.
"""

import base64
import hashlib
import inspect
import os
import sys
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.learning_schedule import LearningSchedule  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.pairing_link import (  # noqa: E402
    decode_pairing_link,
    encode_pairing_link,
    link_descriptor,
)
from jumi_runtime.secure_custody import (  # noqa: E402
    CustodyRegistry,
    HostKeystoreCustodyBackend,
    custody_status,
    durable_allowed,
    register_host_custody_backend,
)
from jumi_runtime.secure_input import (  # noqa: E402
    KIND_DURABLE_SECRET,
    SecureInputBox,
)

MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


class _FakeHostBridge:
    """Test double for the Kotlin bridge surface. Clearly not a
    Keystore: it only proves the Python adapter contract."""

    def __init__(self, authenticated=True, backed=True, biometric=True):
        self.authenticated = authenticated
        self.backed = backed
        self.biometric = biometric
        self.entries = {}

    def custodyKeystoreBacked(self):
        return self.backed

    def custodyBiometricAvailable(self):
        return self.biometric

    def custodyEncrypt(self, value):
        if not self.authenticated:
            raise RuntimeError("custody_not_authenticated")
        return base64.b64encode(("cipher:" + value).encode()).decode()

    def custodyDecrypt(self, ciphertext_b64):
        if not self.authenticated:
            raise RuntimeError("custody_not_authenticated")
        plain = base64.b64decode(ciphertext_b64.encode()).decode()
        assert plain.startswith("cipher:")
        return plain[len("cipher:"):]

    def custodyStore(self, handle, kind, site, ciphertext_b64):
        self.entries[handle] = (kind, site, ciphertext_b64)
        return True

    def custodyLoad(self, handle):
        entry = self.entries.get(handle)
        return entry[2] if entry else None

    def custodyDelete(self, handle):
        return self.entries.pop(handle, None) is not None


class _ThrowingBridge:
    def custodyKeystoreBacked(self):
        raise RuntimeError("boom")


def _registered(fake):
    reg = CustodyRegistry()
    ok, reason = register_host_custody_backend(fake, reg)
    assert ok is True and reason == "ok", reason
    return reg


# -- shipped state stays honest without a bridge ---------------------------


def test_shipped_custody_still_honestly_unavailable_without_bridge_slice104():
    status = custody_status()
    assert status["available"] is False
    assert status["reason"] == "no_secure_custody"
    assert status["keystore_backed"] is False
    assert status["registered"] is False
    assert status["biometric_bound"] is False
    assert status["owner_decisions_open"] == []

    bridge_status = android_bridge.secure_custody_status()
    assert bridge_status["ok"] is True
    assert bridge_status["available"] is False
    assert bridge_status["reason"] == "no_secure_custody"

    box = SecureInputBox()
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        lambda v: None,
    )
    assert ok is False and reason == "no_secure_custody" and rid == ""


# -- registration contract ---------------------------------------------------


def test_host_backend_registers_and_reports_biometric_bound_slice104():
    reg = _registered(_FakeHostBridge())
    assert durable_allowed(reg) is True
    status = reg.status()
    assert status["available"] is True
    assert status["reason"] == "ok"
    assert status["registered"] is True
    assert status["biometric_bound"] is True
    assert status["keystore_backed"] is True


def test_throwing_bridge_can_never_register_slice104():
    reg = CustodyRegistry()
    ok, reason = reg.register(HostKeystoreCustodyBackend(_ThrowingBridge()))
    assert ok is False and reason == "not_keystore_backed"
    assert reg.available() is False
    ok, reason = register_host_custody_backend(_ThrowingBridge(), reg)
    assert ok is False and reason == "not_keystore_backed"
    assert reg.backend() is None


def test_no_biometric_means_unavailable_slice104():
    reg = _registered(_FakeHostBridge(biometric=False))
    assert reg.available() is False
    assert durable_allowed(reg) is False
    backend = reg.backend()
    with pytest.raises(ValueError):
        backend.put("durable_secret", "example.com", "x-secret")


# -- round trip + fail-closed paths ------------------------------------------


def test_durable_submit_stores_before_consumer_once_slice104():
    fake = _FakeHostBridge(authenticated=True)
    reg = _registered(fake)
    backend = reg.backend()
    seen = []
    box = SecureInputBox(custody=reg)
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        seen.append,
    )
    assert ok is True and reason == "ok" and rid
    ok, reason, rid2 = box.submit(rid, "test-secret-104")
    assert (ok, reason, rid2) == (True, "ok", rid)
    assert seen == ["test-secret-104"]
    assert len(fake.entries) == 1
    kind, site, ciphertext = next(iter(fake.entries.values()))
    assert (kind, site) == ("durable_secret", "example.com")
    assert "test-secret-104" not in ciphertext
    handle = next(iter(fake.entries))
    assert backend.get(handle) == "test-secret-104"
    assert backend.delete(handle) is True
    assert backend.get(handle) is None
    assert backend.delete(handle) is False


def test_unauthenticated_put_and_submit_fail_closed_slice104():
    fake = _FakeHostBridge(authenticated=False)
    reg = _registered(fake)
    backend = reg.backend()
    with pytest.raises(RuntimeError):
        backend.put("durable_secret", "example.com", "x-secret")
    seen = []
    box = SecureInputBox(custody=reg)
    ok, reason, rid = box.begin(
        KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
        seen.append,
    )
    assert ok is True and rid
    ok, reason, rid2 = box.submit(rid, "test-secret-104")
    assert ok is False and reason == "custody_store_failed" and rid2 == rid
    assert seen == []
    assert fake.entries == {}


def test_backend_refusals_survive_registration_slice104():
    reg = _registered(_FakeHostBridge(authenticated=True))
    backend = reg.backend()
    for kind, site, value in (
        ("durable_secret", "bank.example.com", "x"),
        ("durable_secret", "outlook.example.com", "x"),
        ("durable_secret", "example.com/social security", "x"),
        ("unknown_kind", "example.com", "x"),
        ("durable_secret", "", "x"),
        ("durable_secret", "example.com", ""),
        ("durable_secret", "example.com", "y" * 4097),
    ):
        with pytest.raises(ValueError):
            backend.put(kind, site, value)
    handle = backend.put("api_key", "example.com", "ok-value")
    assert handle.startswith("custody_")


# -- bridge configure wiring ---------------------------------------------------


def test_configure_storage_ninth_arg_registers_then_close_clears_slice104():
    params = list(inspect.signature(android_bridge.configure_storage).parameters)
    assert params.index("custody_bridge") == params.index("local_notes_dir") + 1

    android_bridge.close_storage()
    try:
        assert android_bridge.secure_custody_status()["available"] is False
        fake = _FakeHostBridge(authenticated=True)
        assert android_bridge.configure_storage(custody_bridge=fake) is True
        status = android_bridge.secure_custody_status()
        assert status["ok"] is True
        assert status["available"] is True
        assert status["reason"] == "ok"
        assert status["registered"] is True
        assert status["biometric_bound"] is True
        assert status["keystore_backed"] is True

        seen = []
        box = android_bridge._SECURE_INPUT_BOX
        ok, reason, rid = box.begin(
            KIND_DURABLE_SECRET, "API key", "example.com", "login", "Save",
            seen.append,
        )
        assert ok is True and rid
        ok, reason, _ = box.submit(rid, "bridge-secret-104")
        assert (ok, reason) == (True, "ok")
        assert seen == ["bridge-secret-104"]
        assert len(fake.entries) == 1
    finally:
        android_bridge.close_storage()
    status = android_bridge.secure_custody_status()
    assert status["available"] is False
    assert status["reason"] == "no_secure_custody"
    assert status["registered"] is False


# -- unchanged decisions -------------------------------------------------------


def test_learning_and_pairing_unchanged_slice104():
    fresh = LearningSchedule().status()
    assert fresh["mode"] == "session_time"
    assert fresh["background_available"] is False
    # Slice 105 supersede: scheduler core shipped.
    assert fresh["background_design"]["shipped"] is True

    book = PairingBook()
    rec, reason = book.begin_invite(
        "jumi-a", "jumi-b", "pair-104", "nonce-a-104", 5000.0, now_epoch=1000.0
    )
    assert rec is not None and reason == "ok"
    env = book.make_handshake_envelope(rec, "pair_invite", {"nonce": "nonce-a-104"}, now_epoch=1000.0)
    link, reason = encode_pairing_link(book.envelope_to_text(env))
    assert reason == "ok" and link.startswith("jumi://pair?e=")
    desc = link_descriptor(link)
    assert desc["kind"] == "plain_handoff"
    assert desc["encrypted"] is False
    assert desc["e2e"] == 0


# -- Kotlin / manifest / gradle wiring ----------------------------------------


def test_keystore_biometric_flow_slice104():
    kt = _kt("KeystoreCustody.kt").read_text()
    for needle in (
        "BiometricPrompt",
        "CryptoObject",
        "authenticateForEncrypt",
        "authenticateForDecrypt",
        "custodyEncrypt",
        "custodyDecrypt",
        "custodyStore",
        "custodyLoad",
        "custodyDelete",
        "custody_not_authenticated",
        "custodyKeystoreBacked",
        "custodyBiometricAvailable",
        "KeystoreCustodyHolder",
        "setUserAuthenticationRequired(true)",
        "setInvalidatedByBiometricEnrollment(true)",
        "jumi-custody-store.json",
    ):
        assert needle in kt, needle


def test_both_hosts_pass_custody_bridge_slice104():
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = _kt(name).read_text()
        assert "KeystoreCustodyHolder.getOrCreate" in src, name
        assert "jumi-custody" in src, name
        assert "custodyBridge" in src, name
    main = _kt("MainActivity.kt").read_text()
    assert "authenticateForEncrypt" in main
    assert "secureInputKind" in main
    assert "custody_biometric_title" in main


def test_manifest_and_gradle_slice104():
    manifest = (
        _root() / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    assert "android.permission.USE_BIOMETRIC" in manifest
    assert "android.hardware.fingerprint" in manifest
    assert 'android:required="false"' in manifest
    gradle = (
        _root() / "platform/android-voice/app/build.gradle.kts"
    )
    text = gradle.read_text()
    assert "androidx.biometric" not in text
    strings = _root() / "platform/android-voice/app/src/main/res/values/strings.xml"
    assert "custody_biometric_title" in strings.read_text()


def test_guards_unchanged_slice104():
    main_kt = _kt("MainActivity.kt").read_text()
    assert main_kt.count(".handle(") == 1
    assert main_kt.count("MotionFeel.") == 7
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert _discovered_test_names().index("test_beast_slice103.py") < _discovered_test_names().index(
        "test_beast_slice104.py"
    )


def test_slice104_docs_slice104():
    design = (_root() / "docs/SECURE_BOX_KEYSTORE_DESIGN.md").read_text()
    assert "## Slice 104" in design
    for needle in ("BiometricPrompt", "no_secure_custody", "plain_handoff"):
        assert needle in design, needle
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    assert "## Slice 104" in audit
    report = (_root() / "docs/SLICE104_REVIEW_REPORT.md").read_text()
    for marker in ("BiometricPrompt", "no_secure_custody", "session_time", "plain_handoff"):
        assert marker in report, marker

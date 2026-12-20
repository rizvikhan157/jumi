"""Slice 136: built-in default Cloudflare relay endpoint seated in hosts.

Python RelayTransport() with no endpoint must stay fail-closed; the
Kotlin hosts supply the deployed free Worker as the default, owner
prefs override, and the stdlib poster sends an explicit User-Agent
(Cloudflare edge blocks the default Python-urllib UA with 1010).
"""
import os, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from pathlib import Path

from jumi_runtime.relay_transport import RelayTransport, urllib_poster

ENDPOINT = "https://jumi-relay.rizvikhan157.workers.dev"
VALID_PACKET = {
    "jumi_e2e": 1, "v": 1, "alg": "X25519+AES-256-GCM",
    "msg_id": "msg-136", "nonce": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    "ct": "aGVsbG8tdGVzdA==", "peer_pub_fp": "fp-test-136",
}


def _app():
    return Path(__file__).resolve().parents[3]


def _read(rel):
    return (_app() / rel).read_text(encoding="utf-8")


def test_python_default_stays_fail_closed_without_endpoint():
    transport = RelayTransport()
    assert transport.status()["configured"] is False
    assert transport.send_envelope(dict(VALID_PACKET)) == (False, "relay_not_configured")


def test_urllib_poster_sends_explicit_user_agent():
    captured = {}

    class FakeResponse:
        status = 202
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(request, timeout=None):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse()

    orig = urllib.request.urlopen
    urllib.request.urlopen = fake_urlopen
    try:
        status = urllib_poster(ENDPOINT, {"kind": "jumi_e2e_envelope", "packet": dict(VALID_PACKET)})
    finally:
        urllib.request.urlopen = orig
    assert status == 202
    req = captured["request"]
    assert req.get_header("User-agent") == "JumiRelay/1.0"
    assert req.get_header("Content-type") == "application/json"
    assert req.full_url == ENDPOINT


def test_kotlin_hosts_fall_back_to_builtin_default():
    core = _read("src/main/java/dev/jumi/voice/JumiCoreBridge.kt")
    assert f'const val DEFAULT_RELAY_ENDPOINT = "{ENDPOINT}"' in core
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        host = _read(f"src/main/java/dev/jumi/voice/{name}")
        assert "jumi_relay" in host
        assert '.getString("endpoint", "").orEmpty().ifBlank { DEFAULT_RELAY_ENDPOINT }' in host
        assert "DEFAULT_RELAY_ENDPOINT\n        }" in host or "DEFAULT_RELAY_ENDPOINT\n            }" in host


def test_main_activity_blank_save_restores_default():
    main = _read("src/main/java/dev/jumi/voice/MainActivity.kt")
    start = main.index("private fun saveRelayEndpoint")
    body = main[start:start + 1700]
    assert "trimmed.ifBlank { DEFAULT_RELAY_ENDPOINT }" in body
    assert 'prefs.edit().remove("endpoint")' in body
    # Relay v3: the token threads alongside the endpoint now.
    assert "effective, effectiveToken" in body
    assert "RelayTokenStore.save(this, enteredToken)" in body
    assert "RelayTokenStore.load(this)" in body


def test_strings_honestly_name_builtin_relay():
    strings = _read("src/main/res/values/strings.xml")
    assert "built-in relay is used unless you save your own address" in strings
    assert "No server is set up by the app" not in strings


def test_worker_source_is_opaque_only_and_secret_free():
    repo = _app().parents[2]
    worker = (repo / "tools" / "cloudflare-relay" / "worker.js").read_text(encoding="utf-8")
    assert "jumi_e2e_envelope" in worker
    assert "X25519+AES-256-GCM" in worker
    assert "envelope_not_opaque" in worker
    assert "202" in worker
    # v3: bearer-token auth is required, but the token value is a
    # Worker secret read from env - never a literal in this source.
    assert "env.RELAY_TOKEN" in worker
    assert "relay_token_not_configured" in worker
    assert "api.cloudflare.com" not in worker

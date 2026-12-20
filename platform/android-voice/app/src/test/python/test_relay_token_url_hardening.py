"""Gemini audit hardening (20 Dec 2026), code-side only.

Covers: tools.validate_https_url empty-userinfo '@' refusal and
fail-closed DNS resolution checks; plugins GitHub source extra-path
refusal; relay protocol v3 bearer-token threading through
RelayTransport and the android bridge (token value never echoed);
and text guards for the worker/wrangler/SECURITY/README surface.
No network, no device, no live-relay claim: the shipped worker is
exercised by tools/cloudflare-relay/worker.test.mjs in CI.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime import tools  # noqa: E402
from jumi_runtime.plugins import GitHubCandidateSource  # noqa: E402
from jumi_runtime.relay_transport import (  # noqa: E402
    RelayTransport,
    validate_relay_config,
)
from jumi_runtime.security import PermissionDenied  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[6]
TOKEN = "test-token-value-0123456789"


def _packet(**overrides):
    packet = {
        "jumi_e2e": 1,
        "v": 1,
        "alg": "X25519+AES-256-GCM",
        "msg_id": "msg-hardening-1",
        "nonce": "AAAAAAAAAAAAAAAAAAAAAA==",
        "ct": "Y2lwaGVydGV4dA==",
        "peer_pub_fp": "senderfp1",
    }
    packet.update(overrides)
    return packet


# --- tools.validate_https_url: '@' userinfo + DNS ----------------------


def test_empty_username_at_is_refused():
    for url in (
        "https://@example.com/page",
        "https://user@example.com/page",
        "https://user:pass@example.com/page",
        "https://:pass@example.com/page",
    ):
        with pytest.raises(PermissionDenied):
            tools.validate_https_url(url)


def test_hostname_resolving_private_is_refused(monkeypatch):
    monkeypatch.setattr(tools, "_resolve_host_ips", lambda host: ["10.0.0.5"])
    with pytest.raises(PermissionDenied):
        tools.validate_https_url("https://sneaky.example.com/page")
    monkeypatch.setattr(tools, "_resolve_host_ips", lambda host: ["127.0.0.1"])
    with pytest.raises(PermissionDenied):
        tools.validate_https_url("https://sneaky.example.com/page")
    monkeypatch.setattr(
        tools, "_resolve_host_ips", lambda host: ["93.184.216.34", "192.168.1.9"]
    )
    with pytest.raises(PermissionDenied):
        tools.validate_https_url("https://mixed.example.com/page")


def test_unresolvable_or_empty_dns_fails_closed(monkeypatch):
    def boom(host):
        raise OSError("nxdomain")

    monkeypatch.setattr(tools, "_resolve_host_ips", boom)
    with pytest.raises(PermissionDenied):
        tools.validate_https_url("https://missing.example.com/page")
    monkeypatch.setattr(tools, "_resolve_host_ips", lambda host: [])
    with pytest.raises(PermissionDenied):
        tools.validate_https_url("https://missing.example.com/page")


def test_public_resolution_passes(monkeypatch):
    monkeypatch.setattr(tools, "_resolve_host_ips", lambda host: ["93.184.216.34"])
    assert tools.validate_https_url("https://example.com/page") == "example.com"


# --- plugins: GitHub extra path segments --------------------------------


def test_github_candidate_extra_path_refused_before_network():
    source = GitHubCandidateSource()
    for url in (
        "https://github.com/owner/repo/extra/path",
        "https://github.com/owner/repo/tree/main",
        "https://github.com/owner",
        "https://github.com/",
    ):
        enriched = source.fetch({"source_url": url, "name": "x"})
        assert enriched["fetch_error"] == "bad_source_url", url


# --- relay token threading ----------------------------------------------


def test_token_threaded_to_poster_fetcher_deleter():
    calls = []

    def poster(endpoint, payload, token=""):
        calls.append(("post", token))
        return 202

    def fetcher(endpoint, fp, token=""):
        calls.append(("get", token))
        return {"ok": True, "packets": []}

    def deleter(endpoint, fp, msg_id, token=""):
        calls.append(("delete", token))
        return 200

    relay = RelayTransport(
        "https://relay.example.com/hook",
        poster=poster, fetcher=fetcher, deleter=deleter, token=TOKEN,
    )
    assert relay.status()["token_configured"] is True
    assert relay.status()["auth"] == "bearer_token"
    assert TOKEN not in str(relay.status())
    assert relay.send_envelope(_packet()) == (True, "ok")
    assert relay.poll_envelopes("senderfp1") == ([], "ok")
    assert relay.ack_envelope("senderfp1", "msg-hardening-1") == (True, "ok")
    assert calls == [("post", TOKEN), ("get", TOKEN), ("delete", TOKEN)]


def test_old_style_fakes_without_token_param_still_work():
    def poster(endpoint, payload):
        return 202

    relay = RelayTransport(
        "https://relay.example.com/hook", poster=poster, token=TOKEN
    )
    assert relay.send_envelope(_packet()) == (True, "ok")


def test_bad_token_refused_and_never_stored():
    relay = RelayTransport(poster=lambda ep, payload, token="": 202)
    assert relay.configure(
        "https://relay.example.com/hook", "has whitespace"
    ) == (False, "relay_token_refused")
    assert relay.status()["configured"] is False  # nothing half-applied
    assert relay.configure("https://relay.example.com/hook", TOKEN) == (True, "ok")
    # A refused reconfigure keeps the working endpoint+token pair.
    assert relay.configure(
        "https://relay.example.com/hook", "bad\ttoken"
    ) == (False, "relay_token_refused")
    assert relay.status()["token_configured"] is True
    assert TOKEN not in str(relay.status())


def test_validate_relay_config_reports_token_shape_only():
    good = validate_relay_config("https://relay.example.com/hook", TOKEN)
    assert good["valid"] is True and good["token_set"] is True
    assert good["token_valid"] is True
    assert TOKEN not in str(good)
    bad = validate_relay_config("https://relay.example.com/hook", "a b")
    assert bad["token_valid"] is False and bad["token_set"] is True


def test_poll_maps_worker_auth_reasons():
    def fetcher(endpoint, fp, token=""):
        return {"ok": False, "reason": "unauthorized"}

    relay = RelayTransport(
        "https://relay.example.com/hook", fetcher=fetcher, token=TOKEN
    )
    assert relay.poll_envelopes("senderfp1") == ([], "relay_unauthorized")


# --- worker / repo surface guards ---------------------------------------


def test_worker_v3_guards_present():
    worker = (
        REPO_ROOT / "tools" / "cloudflare-relay" / "worker.js"
    ).read_text(encoding="utf-8")
    assert "RELAY_TOKEN" in worker
    assert "unauthorized" in worker
    assert "relay_token_not_configured" in worker
    assert "duplicate_msg_id" in worker
    assert "jumi_e2e_envelope_mailbox_v3" in worker
    assert "list_complete" in worker  # cursor pagination walked
    assert "getReader" in worker  # real streamed byte cap, not header-only


def test_wrangler_and_security_files_present():
    relay_dir = REPO_ROOT / "tools" / "cloudflare-relay"
    wrangler = (relay_dir / "wrangler.toml").read_text(encoding="utf-8")
    assert 'binding = "MAILBOX"' in wrangler
    assert "RELAY_TOKEN" in wrangler
    assert (relay_dir / "package.json").exists()
    assert (relay_dir / "worker.test.mjs").exists()
    security = (REPO_ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "RELAY_TOKEN" in security


def test_readme_no_longer_claims_private():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Private mirror" not in readme
    assert "public" in readme.lower()

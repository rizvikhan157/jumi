"""Slice 108 tests: everything except Pixel proof, made ready-to-enable.

Base: feat/jumi-beast-architecture HEAD
ff7f7d9828494069a05c6de1668013b440360e38 (Slice 107, CI 50267014265
attempt 1 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

Owner order (18 Dec 2026): "pixel prove bade baki gulo kore fel plz"
- do everything remaining except Pixel proof. This slice installs
only the smallest safe ready-to-enable steps:

  * search-web: owner-configured validated https template/provider
    (config-gated tool, CONFIRM/EXTERNAL policy, browser.open skill,
    gateway browser/execute scope, evidence verifier). Unconfigured
    stays exactly fail-closed: no tool registered, no network call,
    search_provider_not_selected. No provider/URL/key invented.
  * relay: dry-run endpoint validation preview only; transport stays
    fail-closed relay_not_configured and pairing plain_handoff until
    the owner supplies a real https endpoint. No server provisioned.
  * describe-photo: typed ready contract added, still fail-closed
    vision_tool_not_available; metadata is never a description.
  * broader photo access: left confined by owner choice (no picker,
    no MediaStore, no broad permission in this slice).
  * licensed EN ASR: no licensed asset path exists in the repo (the
    bundled notices record the English whisper asset as an
    unverified exception, excluded since slice 11); documented, not
    claimed.
  * MCP / rust-libp2p / LiteRT-LM: candidate audit only, nothing
    integrated (see SLICE108_REVIEW_REPORT.md).
  * Jumi2 model slot: already integrity-bound and honest; no
    training, no weights, no installed-model claim in this slice.

All new code is original Jumi code; nothing is copied from any
upstream project and THIRD_PARTY_NOTICES.md is unchanged.
"""

import base64
import hashlib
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
from jumi_runtime.on_device_llm import ModelManifest, OnDeviceLLM  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.policy import CONFIRM, EXTERNAL, ToolPolicyTable  # noqa: E402
from jumi_runtime.relay_transport import (  # noqa: E402
    RelayTransport,
    validate_relay_config,
)
from jumi_runtime.search_web import (  # noqa: E402
    SearchWebProvider,
    parse_search_links,
    query_digest,
    validate_search_query,
    validate_search_template,
)
from jumi_runtime.security import Outcome, PermissionDenied, Status  # noqa: E402
from jumi_runtime.skill_manifest import required_permission_for  # noqa: E402
from jumi_runtime.skills import SENSITIVE_PERMISSIONS, default_skills  # noqa: E402
from jumi_runtime.specialist_executor import (  # noqa: E402
    DESCRIBE_PHOTO_CONTRACT,
    ROLE_TOOLS,
    TASK_TOOL,
    UNMAPPED_TASK_REASONS,
    SpecialistExecutor,
    describe_photo_contract,
)
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import ConfinedPhotoReader, validate_tool_args  # noqa: E402

NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
BASE_HEAD = "ff7f7d9828494069a05c6de1668013b440360e38"
GOOD_TEMPLATE = "https://search.example.com/find?q={query}"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


class _FakeFetcher:
    def __init__(self, page="", error=None):
        self.page = page
        self.error = error
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if self.error is not None:
            raise self.error
        return self.page


def _page(*links):
    anchors = "".join(
        '<a href="%s">%s</a>' % (url, title) for url, title in links
    )
    return "<html><body>%s</body></html>" % anchors


class _FakeOrchestrator:
    """Minimal executor double: records calls, optionally configured."""

    def __init__(self, outcome=None, search_provider=None):
        self.calls = []
        self.outcome = outcome or Outcome(Status.SUCCEEDED, "done")
        self.search_provider = search_provider

    def execute_verified(self, tool, args):
        self.calls.append((tool, dict(args)))
        return self.outcome


# ---------------------------------------------------------------------
# Search template/query validation: fail-closed, no invented provider
# ---------------------------------------------------------------------


def test_search_template_validation():
    assert validate_search_template(GOOD_TEMPLATE) == GOOD_TEMPLATE
    assert validate_search_template(" %s " % GOOD_TEMPLATE) == GOOD_TEMPLATE
    for bad in (
        "",
        None,
        42,
        "http://search.example.com/find?q={query}",          # not https
        "https://search.example.com/find?q=plain",           # no placeholder
        "https://search.example.com/{query}?again={query}",  # two placeholders
        "https://search.example.com/find?q={query}&x={other}",  # other braces
        "https://{query}.example.com/find",                  # placeholder in host
        "https://user:pw@search.example.com/find?q={query}",  # credentials
        "https://127.0.0.1/find?q={query}",                  # loopback host
        "https://10.0.0.5/find?q={query}",                   # private host
        "https://search.example.com:8443/find?q={query}",    # non-443 port
        "https://search.example.com/find?q={query} extra",   # space/control shape
        "https://search.example.com/" + "x" * 600 + "?q={query}",  # too long
    ):
        with pytest.raises(ValueError):
            validate_search_template(bad)


def test_search_query_validation():
    assert validate_search_query(" dhaka weather ") == "dhaka weather"
    for bad in ("", "   ", None, 7, "x" * 201, "bad\x01query"):
        with pytest.raises(PermissionDenied):
            validate_search_query(bad)


def test_unconfigured_provider_never_fetches():
    fetcher = _FakeFetcher(_page(("https://example.com/a", "A")))
    provider = SearchWebProvider(fetcher=fetcher)
    assert provider.configured is False
    assert provider.status()["configured"] is False
    with pytest.raises(PermissionDenied):
        provider.search("anything")
    assert fetcher.calls == []  # no network call, ever, while unconfigured
    # An invalid template at construction also stays unconfigured.
    assert SearchWebProvider("http://x.example/{query}").configured is False


def test_configured_search_quotes_bounds_and_audits_metadata_only():
    fetcher = _FakeFetcher(_page(
        ("https://example.com/one", "One Result"),
        ("https://example.com/two", "Two &amp; More"),
    ))
    provider = SearchWebProvider(GOOD_TEMPLATE, fetcher=fetcher)
    out = provider.search("dhaka weather&news today")
    assert fetcher.calls == [
        "https://search.example.com/find?q=dhaka+weather%26news+today"
    ]
    assert out.startswith("2 web result(s) via search.example.com:")
    assert "One Result <https://example.com/one>" in out
    assert "Two & More <https://example.com/two>" in out
    # Audit is metadata only: digest + count + host, never the query.
    rows = provider.audit()
    assert len(rows) == 1
    assert rows[0]["query_sha256"] == query_digest("dhaka weather&news today")
    assert rows[0]["count"] == 2 and rows[0]["host"] == "search.example.com"
    assert "dhaka" not in str(rows)
    # Cache serves the verifier without a second fetch.
    assert provider.cached("dhaka weather&news today") == out
    assert len(fetcher.calls) == 1
    # Template value itself is never echoed by status.
    assert GOOD_TEMPLATE not in str(provider.status())


def test_search_parse_bounds_and_failures():
    links = [("https://example.com/%d" % i, "T%d" % i) for i in range(8)]
    links.append(("https://example.com/0", "duplicate"))
    links.append(("javascript:alert(1)", "bad scheme"))
    links.append(("mailto:a@example.com", "mail"))
    results = parse_search_links(_page(*links))
    assert len(results) == 5  # hard cap
    assert [r["url"] for r in results] == [
        "https://example.com/%d" % i for i in range(5)
    ]
    # Zero results is an honest formatted string, not an error.
    empty = SearchWebProvider(GOOD_TEMPLATE, fetcher=_FakeFetcher("<html/>"))
    assert empty.search("nothing here") == "0 web results via search.example.com"
    # Fetch faults and non-string pages fail closed.
    boom = SearchWebProvider(
        GOOD_TEMPLATE, fetcher=_FakeFetcher(error=OSError("down")))
    with pytest.raises(PermissionDenied):
        boom.search("q")
    weird = SearchWebProvider(GOOD_TEMPLATE, fetcher=lambda url: b"bytes")
    with pytest.raises(PermissionDenied):
        weird.search("q")
    # Reconfigure with a bad template keeps the working config.
    provider = SearchWebProvider(GOOD_TEMPLATE, fetcher=_FakeFetcher("<html/>"))
    ok, reason = provider.configure("http://bad.example/{query}")
    assert (ok, reason) == (False, "search_template_refused")
    assert provider.configured is True


# ---------------------------------------------------------------------
# Registry/policy/skill/gateway wiring
# ---------------------------------------------------------------------


def test_search_tool_registration_is_config_gated():
    plain = build_typed_registry()
    assert plain.get("browser_search_web") is None
    assert plain.validate_args("browser_search_web", {"query": "x"}) == (
        "tool_not_allowlisted")
    unconfigured = build_typed_registry(
        search_provider=SearchWebProvider(fetcher=_FakeFetcher("")))
    assert unconfigured.get("browser_search_web") is None
    configured = build_typed_registry(search_provider=SearchWebProvider(
        GOOD_TEMPLATE, fetcher=_FakeFetcher("<html/>")))
    typed = configured.typed("browser_search_web")
    assert typed is not None and typed.spec.risky is True
    assert validate_tool_args("browser_search_web", {"query": "x"}) is None
    assert validate_tool_args("browser_search_web", {}).startswith("missing_args")
    assert validate_tool_args(
        "browser_search_web", {"query": "x", "url": "https://e.example"}
    ).startswith("unexpected_args")


def test_search_policy_skill_and_manifest_rows():
    policy = ToolPolicyTable.builtin().get("browser_search_web")
    assert policy.decision == CONFIRM and policy.category == EXTERNAL
    mapped, permission = required_permission_for("browser_search_web")
    assert mapped is True and permission == "browser.open"
    both = build_typed_registry(search_provider=SearchWebProvider(
        GOOD_TEMPLATE, fetcher=_FakeFetcher("<html/>")))
    skills = {s.name: s for s in default_skills(both.names())}
    assert "browser_search_web" in skills["browser_open"].tools
    assert skills["browser_open"].permissions == ("browser.open",)
    # The broad sensitive library permission stays denied everywhere.
    assert "photos.read" in SENSITIVE_PERMISSIONS
    assert "photos.read" not in skills["browser_open"].permissions


def test_orchestrator_search_gate_then_verified_confirm():
    fetcher = _FakeFetcher(_page(("https://example.com/a", "Alpha")))
    orch = Orchestrator(search_provider=SearchWebProvider(
        GOOD_TEMPLATE, fetcher=fetcher))
    out = orch.execute_verified("browser_search_web", {"query": "alpha news"})
    assert out.status == Status.NEEDS_CONFIRMATION, out
    assert fetcher.calls == []  # confirmation gate stops before the network
    token = orch._defer("browser_search_web", {"query": "alpha news"})
    turn = orch.confirm(token)
    assert turn.status == Status.SUCCEEDED.value and turn.verified is True, turn
    # Fetched once by the handler; the verifier read the cache, no refetch.
    assert len(fetcher.calls) == 1
    scope = orch._tool_scope("browser_search_web", {"query": "secret words"})
    assert scope["resource"] == "browser" and scope["capability"] == "execute"
    assert scope["resource_id"] == "search.example.com"  # host only, never query


def test_search_verifier_rejects_tampered_payload():
    provider = SearchWebProvider(
        GOOD_TEMPLATE,
        fetcher=_FakeFetcher(_page(("https://example.com/a", "Alpha"))),
    )
    reg = build_typed_registry(search_provider=provider)
    checker = reg.verifiers()["browser_search_web"]
    real = provider.search("alpha news")
    good = checker({"query": "alpha news"}, Outcome(Status.SUCCEEDED, "ok", payload=real))
    assert good.status == Status.SUCCEEDED
    forged = checker(
        {"query": "alpha news"}, Outcome(Status.SUCCEEDED, "ok", payload="forged results"))
    assert forged.status == Status.FAILED
    stranger = checker(
        {"query": "never searched"}, Outcome(Status.SUCCEEDED, "ok", payload=real))
    assert stranger.status == Status.FAILED  # no cache entry, no blessing


# ---------------------------------------------------------------------
# Specialist executor: dynamic mapping only when configured
# ---------------------------------------------------------------------


def test_specialist_search_web_dynamic_mapping():
    assert "search-web" not in TASK_TOOL  # mapping is provider-conditional
    assert ROLE_TOOLS["browser"] == frozenset(
        {"browser_open_url", "browser_search_web"})
    assert UNMAPPED_TASK_REASONS["search-web"] == "search_provider_not_selected"

    plain = _FakeOrchestrator()
    out = SpecialistExecutor(orchestrator=plain)(
        {"role": "browser", "task": "search-web", "instruction": "x",
         "query": "news"})
    assert out["status"] == "tool_unmapped" and plain.calls == []

    configured = _FakeOrchestrator(search_provider=SearchWebProvider(
        GOOD_TEMPLATE, fetcher=_FakeFetcher("<html/>")))
    ex = SpecialistExecutor(orchestrator=configured)
    out = ex({"role": "browser", "task": "search-web",
              "instruction": "ignored text", "query": "dhaka news"})
    assert out["tool"] == "browser_search_web" and out["status"] == "succeeded", out
    assert configured.calls[-1] == ("browser_search_web", {"query": "dhaka news"})
    # Instruction-text fallback when no structured query field arrives.
    out = ex({"role": "browser", "task": "search-web",
              "instruction": "fallback query"})
    assert configured.calls[-1] == ("browser_search_web", {"query": "fallback query"})
    # Wrong role can never reach the search tool.
    out = ex({"role": "photo", "task": "search-web", "query": "news"})
    assert out["status"] == "tool_unmapped" and out["tool"] == ""


# ---------------------------------------------------------------------
# Describe-photo: typed contract, still fail-closed, metadata != vision
# ---------------------------------------------------------------------


def test_describe_photo_contract_stays_fail_closed(tmp_path):
    contract = describe_photo_contract()
    assert contract == DESCRIBE_PHOTO_CONTRACT
    assert contract["status"] == "vision_tool_not_available"
    assert contract["metadata_is_description"] is False
    assert UNMAPPED_TASK_REASONS["describe-photo"] == "vision_tool_not_available"

    photos = tmp_path / "jumi-photos"
    photos.mkdir()
    (photos / "cat.jpg").write_bytes(b"\xff\xd8\xff" + b"\x00" * 32)
    reader = ConfinedPhotoReader(str(photos))
    metadata = reader.photo_info("cat.jpg")
    # Metadata is a name/format/size/hash string - never a description.
    assert metadata.startswith("cat.jpg (jpeg,")
    assert metadata != contract["output"]
    for word in ("shows", "depicts", "description"):
        assert word not in metadata.lower()

    fake = _FakeOrchestrator()
    out = SpecialistExecutor(orchestrator=fake)(
        {"role": "photo", "task": "describe-photo", "instruction": "cat.jpg"})
    assert out["status"] == "tool_unmapped" and fake.calls == []


# ---------------------------------------------------------------------
# Relay: preview validation only; still fail-closed until configured
# ---------------------------------------------------------------------


def _packet(**overrides):
    packet = {
        "jumi_e2e": 1,
        "v": 1,
        "alg": "X25519+AES-256-GCM",
        "msg_id": "m1",
        "nonce": base64.b64encode(b"n" * 12).decode("ascii"),
        "ct": base64.b64encode(b"c" * 16).decode("ascii"),
        "peer_pub_fp": "fp",
    }
    packet.update(overrides)
    return packet


def test_relay_config_preview_configures_nothing():
    good = validate_relay_config("https://relay.example.com/hook")
    assert good == {"ok": True, "valid": True, "configured": False,
                    "reason": "ok", "token_set": False, "token_valid": True}
    for bad in ("", None, "http://relay.example.com/hook",
                "https://user:pw@relay.example.com/hook", "not a url"):
        result = validate_relay_config(bad)
        assert result["valid"] is False and result["reason"] == (
            "relay_endpoint_refused")
    sent = []
    transport = RelayTransport(
        poster=lambda ep, payload: sent.append((ep, payload)) or 200)
    assert transport.status()["configured"] is False
    assert transport.send_envelope(_packet()) == (False, "relay_not_configured")
    assert sent == []  # preview/unconfigured never touches the network
    # Once configured, only the opaque envelope goes out.
    assert transport.configure("https://relay.example.com/hook") == (True, "ok")
    assert transport.send_envelope(_packet(text="plaintext")) == (
        False, "envelope_not_opaque")
    assert sent == []
    assert transport.send_envelope(_packet()) == (True, "ok")
    assert sent[0][1]["kind"] == "jumi_e2e_envelope"
    assert "text" not in sent[0][1]["packet"]


# ---------------------------------------------------------------------
# Model slot + EN ASR + notices: honest later-scope evidence
# ---------------------------------------------------------------------


def test_model_slot_honest_without_weights():
    slot = OnDeviceLLM(ModelManifest("jumi-1", "/nonexistent/jumi2.gguf",
                                     "Q4_K_M", "NNAPI"))
    status = slot.status()
    assert status["loaded"] is False and status["valid"] is True
    assert slot.propose("hello", []).answer == ""


def test_english_asr_has_no_licensed_asset_path():
    notices = (
        _root() / "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ).read_text(encoding="utf-8")
    assert "English ASR whisper small.en" in notices
    assert "unverified (exception)" in notices
    assert "must not ship in a public APK until resolved" in notices
    en_assets = (
        _root() / "platform/android-voice/app/src/main/assets/asr/en"
    )
    assert not en_assets.exists()  # no asset is bundled or fetchable here


def test_notices_and_workflow_unchanged_shape():
    notices = _root() / "THIRD_PARTY_NOTICES.md"
    data = notices.read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    workflow = (
        _root() / ".github/workflows/android-build.yml"
    ).read_text(encoding="utf-8")
    assert "test_beast_slice108.py" in _discovered_test_names()
    assert "test_beast_slice107.py" in _discovered_test_names()


def test_slice108_report_labels_candidates_honestly():
    report = (
        _root() / "docs/SLICE108_REVIEW_REPORT.md"
    ).read_text(encoding="utf-8")
    for token in (
        "MCP", "rust-libp2p", "LiteRT-LM", "candidate",
        "search_provider_not_selected", "vision_tool_not_available",
        "plain_handoff", "Photo Picker",
    ):
        assert token in report, token
    assert BASE_HEAD[:7] in report  # based on the live-verified HEAD


# ---------------------------------------------------------------------
# Bridge surface (last: mutates bridge globals, then restores)
# ---------------------------------------------------------------------


def test_bridge_search_and_relay_preview_surface():
    try:
        status = android_bridge.search_web_status()
        assert status["configured"] is False and status["ok"] is True
        bad = android_bridge.configure_search_web("http://bad.example/{query}")
        assert bad["ok"] is False and bad["reason"] == "search_template_refused"
        assert android_bridge.search_web_status()["configured"] is False
        good = android_bridge.configure_search_web(GOOD_TEMPLATE)
        assert good["ok"] is True and good["configured"] is True
        assert GOOD_TEMPLATE not in str(good)  # template is never echoed
        # A refused reconfigure keeps the working configuration.
        refused = android_bridge.configure_search_web("https://x.example/")
        assert refused["ok"] is False and refused["configured"] is True
        preview = android_bridge.relay_validate_endpoint(
            "https://relay.example.com/hook")
        assert preview["valid"] is True and preview["configured"] is False
        assert android_bridge.relay_status()["configured"] is False
        refused_preview = android_bridge.relay_validate_endpoint(
            "http://relay.example.com/hook")
        assert refused_preview["valid"] is False
        # Every bridge Orchestrator site passes the live provider.
        source = Path(android_bridge.__file__).read_text(encoding="utf-8")
        assert source.count("search_provider=_SEARCH_PROVIDER") == 4
    finally:
        android_bridge.close_storage()
    assert android_bridge.search_web_status()["configured"] is False

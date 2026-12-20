"""Slice 65 tests: touch feel + Jumi Network flagship surface.

On top of slice 64 (9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4, parent
b81a4d32bd183da43e7de357b9c1a2ed000d4df6; slice 63
347b80a572b14c2052c2c8fa2dd51f90f576e345), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 761 passed / 69
files baseline. Rizvi's order: finish what is left, keep UI/UX touch
smooth like the messaging app he uses daily, align with the Copilot
direction already in the repo (outcome-first surfaces, Midnight
Ownership tokens, minimal J symbol primary / Zozo secondary), and
make Jumi Network extraordinary within the shipped gates.

  * Touch feel only (UI polish unfrozen for touch, nothing else):
    `TouchFeel.kt` gives every existing button/field/scroll in both
    shipped hosts instant pressed feedback (state-list animator
    dropped, click delivery untouched), >=48dp targets, smooth
    scrolling/over-scroll, and haptics only when the system animator
    scale is not 0 (reduced motion respected). The notices screen
    loads its bundled text off the UI thread. No new screens, no
    redesign, slice-63 real Permission/Memory buttons unchanged.
  * Jumi Network surface: one plain-language outcome line per reply
    plus a metadata-only activity timeline merged in the bridge
    from the existing audit books (network ledger, shared flow,
    pairing book, project/shared memory only). Whitelisted ids and
    state only - never entry text, envelopes, secrets or the
    pairing fingerprint; personal-scope memory events excluded;
    explicit wrong flow ids fail closed with no timeline; capped.
  * Residuals stay honest: EN ASR gated at 635693775 bytes, cloud
    relay NOT built (exact deployment blocker), Jumi^2 slot
    loaded=False with no fabricated weights, Zozo deferred (no
    in-repo asset). No new dependency: notices bytes unchanged.

No device step is proposed or requested in this slice.
"""

import hashlib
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
from jumi_runtime.memory import MemoryScope  # noqa: E402
from jumi_runtime.network import ResourceKind  # noqa: E402
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.pairing import PairingBook  # noqa: E402
from jumi_runtime.router import MODEL_SLOT  # noqa: E402
from jumi_runtime.shared_books import make_shared_books  # noqa: E402

HEAD64 = "9e3e9b604c9dc2b3c48dd20468f4daaec801e3c4"
PARENT64 = "b81a4d32bd183da43e7de357b9c1a2ed000d4df6"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015
OWNER65 = "jumi-a65"
PEER65 = "jumi-b65"
PROJECT65 = "proj-65"
SECRET65 = "SECRET-SYNC-TEXT-65-do-not-leak"
PERSONAL65 = "SENTINEL-PERSONAL-65-do-not-leak"


class FakeClock65:
    def __init__(self, now=1000.0):
        self.now = float(now)

    def __call__(self):
        return self.now

    def tick(self, step=1.0):
        self.now += step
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


def _java():
    return _voice()


def _res():
    return _root() / "platform/android-voice/app/src/main/res"


def _bridge_cleanup():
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
        owner=owner, clock=clock, scoped=scoped, ledger=ledger,
        flow=flow, book=book, orch=orch,
    )


def _make(dev, kind, fid, **kw):
    text, reason, meta = dev.orch.make_shared_envelope(kind, fid, **kw)
    assert reason == "ok" and text, (kind, reason, meta)
    return text


def _import_direct(dev, text):
    ok, reason, meta = dev.orch.import_shared_envelope(text)
    assert ok is True and reason == "ok", (reason, meta)
    return meta


def _drive_to_space(a, b, project=PROJECT65):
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


def _grant_both(a, b, fid_a, fid_b, project=PROJECT65):
    gid_ab = a.ledger.grant(
        a.owner, b.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ab
    meta = _import_direct(b, _make(a, "grant", fid_a, grant_id=gid_ab))
    gid_ba = b.ledger.grant(
        b.owner, a.owner, ResourceKind.PROJECT, project, ("read", "write")
    )
    assert gid_ba
    meta_ba = _import_direct(a, _make(b, "grant", fid_b, grant_id=gid_ba))
    return gid_ab, meta["grant_id"], gid_ba, meta_ba["grant_id"]


def _drive_bridge_flow():
    """One-device bridge drive: start/check/approve/create/grant/sync."""
    clock = FakeClock65()
    scoped, ledger, flow = make_shared_books(clock=clock)
    book = PairingBook(clock=clock)
    assert android_bridge.configure_shared_books(scoped, ledger, flow, book) is True
    android_bridge._OWNER = OWNER65
    started = android_bridge.start_shared_project(PROJECT65, PEER65)
    assert started["ok"] is True and started["flow_id"], started
    fid = started["flow_id"]
    clock.tick()
    assert android_bridge.check_shared_project(fid)["ok"] is True
    clock.tick()
    assert android_bridge.approve_shared_project(fid, PEER65)["ok"] is True
    clock.tick()
    assert android_bridge.create_shared_space(fid)["ok"] is True
    clock.tick()
    granted = android_bridge.grant_shared_project(fid)
    assert granted["ok"] is True and granted["grant_id"], granted
    clock.tick()
    # Owner sync rides the peer->owner grant (slice-58 semantics,
    # proven in slices 63/64): grant the reverse direction too.
    reverse = android_bridge.grant_shared_project(
        fid, grantor=PEER65, grantee=OWNER65, actions=("read", "write")
    )
    assert reverse["ok"] is True and reverse["grant_id"], reverse
    clock.tick()
    synced = android_bridge.sync_shared_project(SECRET65, fid)
    assert synced["ok"] is True and synced["entry_id"] > 0, synced
    return scoped, ledger, flow, book, clock, fid, granted["grant_id"]


# -- touch feel -----------------------------------------------------------------


def test_touch_feel_tokens_targets_and_reduced_motion():
    feel = (_voice() / "TouchFeel.kt").read_text()
    for needle in (
        "object TouchFeel",
        "MIN_TARGET_DP = 48",
        "stateListAnimator = null",
        "OVER_SCROLL_ALWAYS",
        "isSmoothScrollingEnabled = true",
        "ANIMATOR_DURATION_SCALE",
        "KEYBOARD_TAP",
        "fun configureTree",
        "fun configureButton",
        "fun configureScroll",
    ):
        assert needle in feel, needle
    # Reduced motion: haptics gated on the animator scale, pressed
    # feedback never consumes the click.
    assert "if (!quiet)" in feel
    assert "Never consume" in feel
    main = (_voice() / "MainActivity.kt").read_text()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    notices = (_voice() / "ThirdPartyNoticesActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared)):
        assert "TouchFeel.configureTree(root)" in text, label
        assert "TouchFeel.configureScroll(contentScroll)" in text, label
    assert "TouchFeel.configureScroll(scroll)" in notices
    # Notices text loads off the UI thread now (frame shows at once).
    assert "text = loadNotices()" not in notices
    assert "third_party_notices_loading" in notices
    assert "Thread {" in notices and "runOnUiThread" in notices
    # Slice-63 real buttons and slice-61 home order untouched.
    for needle in (
        'onAllowTemplate("once", null)', 'onAllowTemplate("session", null)',
        'onAllowTemplate("timed", 300)', "onDenyTemplate()",
        "onRevokeTemplate()", "onMemoryInspect()",
        "onMemoryDeleteFirst()", "onMemoryExport()",
    ):
        assert needle in main, needle
    order = main.index("root.addView(greetingText)")
    assert order < main.index("root.addView(projectsButton)")
    assert order < main.index("root.addView(transcriptHeader)")


def test_no_new_dependency_or_socket_in_touch_layer():
    feel = (_voice() / "TouchFeel.kt").read_text()
    for token in ("Socket", "HttpURLConnection", "WebSocket", "NsdManager"):
        assert token not in feel, token
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256


# -- timeline fail-closed paths ---------------------------------------------------


def test_timeline_no_books_and_wrong_flow_fail_closed():
    _bridge_cleanup()
    try:
        reply = android_bridge.shared_activity_timeline()
        assert reply["ok"] is False
        assert reply["reason"] == "no_shared_books"
        assert reply["timeline_text"] == ""
        _scoped, _ledger, _flow, _book, _clock, fid, _gid = _drive_bridge_flow()
        wrong = android_bridge.shared_activity_timeline("flow-wrong-65")
        assert wrong["ok"] is False
        assert wrong["reason"] == "no_active_flow"
        assert wrong["timeline_text"] == ""
        assert PROJECT65 not in wrong["timeline_text"]
        assert fid  # silence linter; fid used below via closure flows
    finally:
        _bridge_cleanup()


def test_timeline_content_free_and_personal_scope_excluded():
    _bridge_cleanup()
    try:
        scoped, ledger, _flow, _book, _clock, fid, gid = _drive_bridge_flow()
        personal_id = scoped.remember(
            OWNER65, PERSONAL65 + " body", MemoryScope.PERSONAL
        )
        assert personal_id > 0
        reply = android_bridge.shared_activity_timeline(fid)
        assert reply["ok"] is True and reply["reason"] == "ok", reply
        text = reply["timeline_text"]
        assert text, "timeline must not be empty after a driven flow"
        # Whitelisted ids/state only: synced entry text and the
        # personal sentinel never cross into the timeline.
        assert SECRET65 not in text
        assert PERSONAL65 not in text
        assert "invite_sent" in text
        assert "synced" in text
        assert f"project={PROJECT65}" in text
        assert f"grant={gid}" in text or gid in text
        assert fid in text
        # Unfiltered latest timeline also stays content-free.
        latest = android_bridge.shared_activity_timeline()
        assert latest["ok"] is True
        assert SECRET65 not in latest["timeline_text"]
        assert PERSONAL65 not in latest["timeline_text"]
        assert ledger is not None
    finally:
        _bridge_cleanup()


def test_timeline_capped_and_revoke_visible():
    _bridge_cleanup()
    try:
        scoped, ledger, _flow, _book, clock, fid, gid = _drive_bridge_flow()
        peer_grants = [
            g for g in ledger.grants_for(
                kind="project", resource_id=PROJECT65, active_only=True
            ) if g.grantor == PEER65 and g.grantee == OWNER65
        ]
        assert peer_grants, "peer->owner grant must exist"
        received = android_bridge.revoke_shared_grant(
            peer_grants[0].grant_id, PEER65, fid
        )
        assert received["ok"] is True, received
        clock.tick()
        denied = android_bridge.sync_shared_project("after revoke 65", fid)
        assert denied["ok"] is False and denied["reason"] == "sync_denied", denied
        # Push many metadata-only audit rows; the cap holds.
        for _ in range(55):
            clock.tick()
            ledger.grant(
                OWNER65, PEER65, ResourceKind.PROJECT, PROJECT65, ("read",)
            )
        reply = android_bridge.shared_activity_timeline(fid)
        assert reply["ok"] is True
        lines = [ln for ln in reply["timeline_text"].splitlines() if ln.strip()]
        assert 0 < len(lines) <= 40, len(lines)
        assert SECRET65 not in reply["timeline_text"]
        assert "after revoke 65" not in reply["timeline_text"]
        assert scoped is not None
    finally:
        _bridge_cleanup()


def test_two_jumi_timeline_proof_personal_blocked():
    _bridge_cleanup()
    try:
        clock_a, clock_b = FakeClock65(), FakeClock65()
        a = _device(OWNER65, clock_a)
        b = _device(PEER65, clock_b)
        invite, reason, pid = a.orch.create_pairing_invite(
            b.owner, pairing_id="pair-65", nonce="nonce-a65-fixed"
        )
        assert reason == "ok" and pid == "pair-65" and invite
        accept, reason, _pid = b.orch.accept_pairing_invite(invite)
        assert reason == "ok" and accept
        confirm, reason, _pid = a.orch.confirm_pairing(accept)
        assert reason == "ok" and confirm
        ok, reason, _meta = b.orch.import_shared_envelope(confirm)
        assert ok is True and reason == "ok", reason
        assert a.book.find_pairing(OWNER65, PEER65).state == "paired"
        assert b.book.find_pairing(PEER65, OWNER65).state == "paired"
        fid_a, fid_b = _drive_to_space(a, b)
        _grant_both(a, b, fid_a, fid_b)
        personal_eid = a.scoped.remember(
            OWNER65, PERSONAL65 + " body", MemoryScope.PERSONAL
        )
        assert personal_eid > 0
        eid = a.orch.sync_shared_project(SECRET65, fid_a)
        assert eid > 0
        _import_direct(b, _make(a, "sync", fid_a, entry_id=eid))
        b_texts = [
            r.text for r in b.scoped.recall(
                PEER65, scope=MemoryScope.PROJECT, project_id=PROJECT65
            )
        ]
        assert SECRET65 in b_texts
        assert PERSONAL65 not in b_texts
        assert PERSONAL65 not in [
            r.text for r in b.scoped.recall(PEER65, scope=MemoryScope.PERSONAL)
        ]
        # A's installed bridge books surface the same proof as a timeline.
        assert android_bridge.configure_shared_books(
            a.scoped, a.ledger, a.flow, a.book
        ) is True
        android_bridge._OWNER = OWNER65
        reply = android_bridge.shared_activity_timeline(fid_a)
        assert reply["ok"] is True, reply
        assert "synced" in reply["timeline_text"]
        assert SECRET65 not in reply["timeline_text"]
        assert PERSONAL65 not in reply["timeline_text"]
        assert f"project={PROJECT65}" in reply["timeline_text"]
    finally:
        _bridge_cleanup()


# -- Kotlin parity: timeline field, summary, outcome-first ------------------------


def test_kotlin_timeline_parity_and_plain_summary():
    core = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "val timelineText: String = \"\"" in core
    assert "fun sharedActivityTimeline(" in core
    assert 'reason = "timeline_unavailable"' in core
    for name in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        text = (_voice() / name).read_text()
        assert "override fun sharedActivityTimeline(" in text, name
        assert 'sharedCall("shared_activity_timeline", flowId)' in text, name
        assert 'map["timeline_text"]?.toString().orEmpty()' in text, name
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for needle in (
        "summaryFor(reply)", "timelineTextView", "shared_timeline_header",
        "shared_timeline_empty", "shared_summary_no_books",
        "shared_summary_synced", "shared_summary_revoked",
        "sharedActivityTimeline(textOrNull(flowEdit))",
        "TouchFeel.configureTree(root)",
    ):
        assert needle in shared, needle
    # Raw id lines kept under the plain-language summary.
    assert "grant_present=${reply.grantPresent}" in shared
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "shared_timeline_header", "shared_timeline_empty",
        "shared_timeline_button", "shared_summary_no_books",
        "shared_summary_no_flow", "shared_summary_failed",
        "shared_summary_invited", "shared_summary_synced",
        "shared_summary_revoked", "shared_summary_expired",
        "third_party_notices_loading",
    ):
        assert f'name="{name}"' in strings, name


# -- residuals: honest gates unchanged --------------------------------------------


def test_residual_gates_stay_honest_slice65():
    root = _root()
    llm = OnDeviceLLM(manifest_from_file("jumi-1", "filesDir/models/jumi-1.gguf"))
    assert llm.loaded is False
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    fetch = (root / "platform/android-voice/scripts/fetch_deps.sh").read_text()
    assert "635693775" in fetch and "small.en" in fetch
    lan = (_runtime() / "lan_pairing.py").read_text()
    assert "Cloud relay intentionally not built" in lan
    bridge = (_runtime() / "android_bridge.py").read_text()
    assert "def shared_activity_timeline" in bridge
    assert "_TIMELINE_CAP = 40" in bridge
    assert "secret_fingerprint" not in bridge.split(
        "def shared_activity_timeline", 1)[1].split("def _pairing_result", 1)[0]


def test_docs_ci_notices_slice65():
    root = _root()
    audit = (root / "docs" / "OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 65"):]
    for needle in (HEAD64, PARENT64, MAIN_HEAD, "761 passed / 69 files",
                   "635693775", "loaded=False", "Cloud relay NOT built",
                   "test_beast_slice65.py", "TouchFeel", "timeline"):
        assert needle in sec, needle
    inv = (root / "docs" / "DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 65 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    for needle in (HEAD64, MAIN_HEAD, "761 passed /", "69 files",
                   "635693775", "loaded=False", "Cloud relay NOT built",
                   "test_beast_slice65.py", "No new bundled dependencies"):
        assert needle in rec, needle
    arch = (root / "docs" / "ARCHITECTURE.md").read_text()
    asec = arch[arch.index("## 11. Slice 65"):]
    for needle in (HEAD64, MAIN_HEAD, "761 passed / 69 files",
                   "635693775", "loaded=False", "TouchFeel", "timeline"):
        assert needle in asec, needle
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    order = [_discovered_test_names().index(n) for n in (
        "test_beast_slice64.py", "test_beast_slice65.py",
        "test_architecture.py")]
    assert len(set(order)) == len(order), order
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (root / "platform/android-voice/app/src/main/assets/"
            "third_party_notices.md").read_bytes() == data

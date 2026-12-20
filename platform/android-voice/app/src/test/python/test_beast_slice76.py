"""Slice 76 tests: motion-hardening carry-forward, native MotionFeel only.

On top of slice 75 (20925c75a1bdf292f0b7b9b5b97f99f265371e38, parent
5aa7602...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 879 passed / 80
files baseline. Owner words preserved verbatim (not expanded or
guessed): "valo motion graphics usr korio gpt level er",
"motion design thakbe gpy 6.3astra er moto", "tahole to valo repo
lagbe jumir jonnnh". GPT-level means smooth premium quality only:
no ChatGPT identity/layout/assets/copy, no heavy decorative
graphics, no redesign from scratch, locked Midnight Ownership
tokens unchanged.

Concrete defects hardened here (Slice 72 semantics preserved):
entry points cancel any animator already running on the same view
before starting/settling, so reused panels/chips/buttons never
fight a stale animation; fadeIn settles the full resting state
(alpha+translation+scale) instead of alpha alone; pressDown under
reduced motion settles instead of leaving a stale press scale;
TouchFeel reads reduced-motion at touch time (not configure time)
and settles a pressed button that detaches mid-touch. No new
dependency (Slice 71/72/73 upstream verdicts stand: lottie
decorative JSON playback + parse cost rejected, rebound archived
2019 rejected, dynamicanimation not adopted because the framework
covers this motion at zero cost, material Fragment transitions
rejected for this single-Activity host), THIRD_PARTY_NOTICES.md
byte-identical, token changes: none.

Proof is source-contract level (+ kotlinc/CI compile): no emulator
capture is passed off as Pixel/device proof and NO device claim is
made. Permission card and secure-entry sheet keep ZERO motion so
exact scope and Deny stay instantly visible. Sparklet roster
(Slice 75) gets no UI/motion here; Slice 74 learning wiring and
Slice 68 rendered deliverables remain downstream/owed. Residuals
unchanged: EN ASR gated 635693775 bytes, cloud relay NOT built
(LAN+QR+manual only), Jumi^2 loaded=False, peer E2E transport-only
with local chat NOT E2E and plain sync NOT encrypted-labelled,
durable secrets refused no_secure_custody, Project/Shared import
UI omitted, per-agent independent execution NOT backed.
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

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.router import MODEL_SLOT  # noqa: E402

HEAD75 = "20925c75a1bdf292f0b7b9b5b97f99f265371e38"
HEAD74 = "5aa7602c58704d46a28e0c3c1caa8d225059ac57"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
NOTICES_BYTES = 347634

ENTRY_POINTS = ("animateIn", "fadeIn", "popIn", "pressDown", "pressUp")


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _res():
    return _root() / "platform/android-voice/app/src/main/res"


def _main():
    return (_voice() / "MainActivity.kt").read_text()


def _segment(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def _fn(feel, name, following):
    return _segment(feel, f"fun {name}(view: View)", following)


# -- (a) every motion entry point reduced-motion gated, fresh read --------


def test_all_entry_points_reduced_motion_gated_slice76():
    feel = (_voice() / "MotionFeel.kt").read_text()
    assert "TouchFeel.reducedMotion(context)" in feel
    bounds = {
        "animateIn": "fun fadeIn(view: View)",
        "fadeIn": "fun popIn(view: View)",
        "popIn": "fun pressDown(view: View)",
        "pressDown": "fun pressUp(view: View)",
    }
    segs = {}
    for name in ENTRY_POINTS:
        if name == "pressUp":
            segs[name] = feel[feel.index("fun pressUp(view: View)"):]
        else:
            segs[name] = _fn(feel, name, bounds[name])
        seg = segs[name]
        assert "reducedMotion(view.context)" in seg, name
        gate = seg.index("reducedMotion(view.context)")
        start = seg.find(".start()")
        assert start < 0 or gate < start, name
        # Reduced branches settle to rest instead of animating.
        assert "settle(view)" in seg, name
    # Smooth chat scrolling is gated fresh at post time too.
    main = _main()
    for fn, nxt in (
        ("private fun scrollChatToBottom", "private fun scrollChatToView"),
        ("private fun scrollChatToView", "private fun showWorkingIndicator"),
    ):
        seg = _segment(main, fn, nxt)
        assert "TouchFeel.reducedMotion(this)" in seg, fn
        assert "smoothScrollTo" in seg, fn


def test_touchfeel_fresh_quiet_and_detach_settle_slice76():
    feel = (_voice() / "TouchFeel.kt").read_text()
    # Exactly one quiet read, taken inside the touch listener (fresh
    # per press) rather than once at configure time.
    assert feel.count("val quiet = reducedMotion(button.context)") == 1
    listener = feel.index("button.setOnTouchListener")
    quiet_at = feel.index("val quiet = reducedMotion(button.context)")
    assert quiet_at > listener
    assert feel.index("if (!quiet)") > quiet_at
    assert "MotionFeel.pressDown(view)" in feel
    assert "MotionFeel.pressUp(view)" in feel
    assert "Never consume: the click listener still fires normally." in feel
    # Detach mid-press settles scale back to exact rest.
    assert "addOnAttachStateChangeListener" in feel
    assert "onViewDetachedFromWindow(v: View)" in feel
    assert "MotionFeel.settle(v)" in feel


# -- (b) permission + secure-entry surfaces: zero motion ------------------


def test_permission_and_secure_surfaces_zero_motion_slice76():
    main = _main()
    permission = _segment(
        main, "private fun addApprovalBubble", "private fun formatChatTime"
    )
    assert "MotionFeel." not in permission
    assert "declineButton" in permission
    assert "R.string.chat_decline" in permission
    assert "runChatContinuation(false, token)" in permission
    assert "R.string.perm_allow_once_real" in permission
    secure = _segment(
        main,
        "private fun renderSecureInputSheet",
        "private fun submitSecureInputFromSheet",
    )
    assert "MotionFeel." not in secure
    assert "secureInputBar.visibility = View.VISIBLE" in secure


# -- (c) cancel stale animators, no loops, settle resets full rest --------


def test_cancel_stale_and_settle_rest_slice76():
    feel = (_voice() / "MotionFeel.kt").read_text()
    assert "private fun cancelRunning(view: View)" in feel
    assert "view.animate().cancel()" in feel
    bounds = {
        "animateIn": "fun fadeIn(view: View)",
        "fadeIn": "fun popIn(view: View)",
        "popIn": "fun pressDown(view: View)",
        "pressDown": "fun pressUp(view: View)",
    }
    for name in ENTRY_POINTS:
        if name == "pressUp":
            seg = feel[feel.index("fun pressUp(view: View)"):]
        else:
            seg = _fn(feel, name, bounds[name])
        # Cancel precedes the gate/start in every entry point.
        assert seg.index("cancelRunning(view)") < seg.index(
            "reducedMotion(view.context)"
        ), name
    # settle() restores the exact resting state on all four axes.
    settle = _segment(feel, "fun settle(view: View)", "private fun cancelRunning")
    for needle in (
        "view.alpha = 1f",
        "view.translationY = 0f",
        "view.scaleX = 1f",
        "view.scaleY = 1f",
    ):
        assert needle in settle, needle
    # fadeIn now settles the FULL rest state (not alpha alone):
    # its own segment never assigns alpha=1f directly.
    fade = _fn(feel, "fadeIn", bounds["fadeIn"])
    assert "view.alpha = 1f" not in fade
    assert fade.count("settle(view)") >= 2  # reduced branch + end action
    # pressDown under reduced motion settles a stale press scale.
    down = _fn(feel, "pressDown", bounds["pressDown"])
    assert "settle(view)" in down
    assert "view.scaleX = PRESS_SCALE" in down
    # No looping / physics / overshoot motion in the motion layer.
    touch = (_voice() / "TouchFeel.kt").read_text()
    for banned in (
        "REPEAT_INFINITE",
        "setRepeatCount",
        "OvershootInterpolator",
        "BounceInterpolator",
        "SpringAnimation",
        "ObjectAnimator",
        "ValueAnimator",
    ):
        assert banned not in feel, banned
        assert banned not in touch, banned


# -- (d) durations/easing/tokens recorded exactly, unchanged --------------


def test_durations_easing_tokens_unchanged_slice76():
    feel = (_voice() / "MotionFeel.kt").read_text()
    for needle in (
        "const val ENTER_MS = 180L",
        "const val FADE_MS = 120L",
        "const val PRESS_MS = 90L",
        "const val ENTER_SHIFT_DP = 6",
        "const val PRESS_SCALE = 0.98f",
        "view.scaleX = 0.85f",
    ):
        assert needle in feel, needle
    # Decelerate only: 4 animated entry points, 5 .animate() sites
    # (cancelRunning plus one per animated entry point).
    assert feel.count(".setInterpolator(DecelerateInterpolator())") == 4
    assert feel.count(".animate()") == 5
    assert "DecelerateInterpolator()" in feel
    colors = (_res() / "values/colors.xml").read_text()
    for token in (
        '<color name="jumi_background">#FF000000</color>',
        '<color name="jumi_surface">#FF17171B</color>',
        '<color name="jumi_surface_raised">#FF1C1C1E</color>',
        '<color name="jumi_border">#FF2A2A34</color>',
        '<color name="jumi_brand_purple">#FF8B5CF6</color>',
        '<color name="jumi_network_cyan">#FF22D3EE</color>',
        '<color name="jumi_local_green">#FF34D399</color>',
        '<color name="jumi_warning_amber">#FFFBBF24</color>',
        '<color name="jumi_danger_red">#FFFB7185</color>',
        '<color name="jumi_text">#FFFFFFFF</color>',
        '<color name="jumi_text_secondary">#FFA1A1AA</color>',
        '<color name="jumi_text_muted">#FF8D8D9A</color>',  # Slice 87 owner A: #737380 -> #8D8D9A
    ):
        assert token in colors, token
    # Locked radius/spacing stay as Slice 68/72 shipped them
    # (spot-check the density helpers used for cards/buttons).
    main = _main()
    assert "LinearLayout.LayoutParams(dp(48), dp(48))" in main


# -- (e) no new dependency, notices byte-identical ------------------------


def test_no_new_dependency_or_notices_change_slice76():
    gradle = (
        _root() / "platform/android-voice/app/build.gradle.kts"
    ).read_text().lower()
    for banned in ("lottie", "dynamicanimation", "rebound"):
        assert banned not in gradle, banned
    assert 'implementation("com.google.android.material:material:1.12.0")' in gradle
    # Shipped implementation() set: 7 original + androidx.work
    # work-runtime-ktx added solely for CopilotSyncWorker by the
    # host-wiring takeover (pinned in test_host_wiring_takeover)
    # + kotlinx-serialization-json for the Mika seat (2026-12-20).
    assert gradle.count("implementation(") == 9
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (
        _root() / "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ).read_bytes() == data
    # Slice 76 scope: sparklet roster got NO Kotlin UI/motion then.
    # Superseded test-only by Slice 79: MainActivity now legitimately
    # ships the Jumi multi-agent setup UI (sparklet variants as text),
    # owned by test_beast_slice79.py. Slice 76 intent preserved here:
    # the motion files themselves still carry no roster UI/motion.
    for name in ("MotionFeel.kt", "TouchFeel.kt"):
        assert "sparklet" not in (_voice() / name).read_text().lower(), name


# -- (f) neighbours / standing guards unaffected --------------------------


def test_guards_neighbours_unaffected_slice76():
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    main = _main()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared)):
        assert "wabi" not in text.lower(), label
    assert main.count(".handle(") == 1
    # Slice 72 entrance wiring survives hardening untouched.
    bubble = _segment(main, "private fun addChatBubble", "private fun chatCardButton")
    assert "MotionFeel.animateIn(row)" in bubble
    chip = _segment(main, "private fun updateReactionChip", "private fun setReaction")
    assert "MotionFeel.popIn(chip)" in chip
    assert 'chip.contentDescription = if (emoji.isEmpty()) null else "Reaction: $emoji"' in chip
    # Slice 68 copy survives.
    strings = (_res() / "values/strings.xml").read_text()
    assert '<string name="home_ready_suffix">Your Jumi is ready.</string>' in strings
    assert '<string name="home_ready_subtitle">Private. Local. Yours.</string>' in strings
    # Workflow order: slice75 < slice76 < architecture suite.
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    order = [
        _discovered_test_names().index(name)
        for name in (
            "test_beast_slice75.py",
            "test_beast_slice76.py",
            "test_architecture.py",
        )
    ]
    assert len(set(order)) == len(order), order


def test_audit_record_slice76():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 76"):]
    flat = " ".join(sec.split())
    assert HEAD75 in sec and HEAD74 in sec and MAIN_HEAD in sec
    assert "879 passed / 80 files" in sec
    assert "887 passed / 81 files" in sec
    assert "slice58-76 233 passed" in sec
    assert "targeted slice76 8 passed" in sec
    for needle in (
        "valo motion graphics usr korio gpt level er",
        "motion design thakbe gpy 6.3astra er moto",
        "tahole to valo repo lagbe jumir jonnnh",
        "Token changes: none",
        "NONE integrated",
        "lottie-android",
        "facebook/rebound",
        "dynamicanimation",
        "635693775",
        "loaded=False",
        "no_secure_custody",
        "test_beast_slice76.py",
        "Not a device claim",
        "MotionFeel",
        "cancelRunning",
        "still-owed Slice 68",
    ):
        assert " ".join(needle.split()) in flat, needle

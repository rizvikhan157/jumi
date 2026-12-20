"""Slice 72 tests: premium pass - subtle native motion, real values only.

On top of slice 71 (62aff318d0025c7e6fafe31477a9d3a5e32ae567, parent
a314fd2...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 843 passed / 76
files baseline. Owner orders preserved verbatim in the audit record:
"motion design thakbe gpy 6.3astra er moto" and "tahole to valo repo
lagbe jumir jonnnh" (not expanded or guessed). Accepted direction
stands (Midnight Ownership, Zozo companion, purple/cyan system); no
redesign from scratch, no decorative screens.

Motion is framework-native (MotionFeel over ViewPropertyAnimator):
short decelerating fade/settle entrances that always return views to
their exact resting state, alpha-only fades for panels/menus, a subtle
press scale in TouchFeel, and one reaction-chip pop. Reduced motion
(system animator scale 0, the signal TouchFeel already honours)
disables every animation. Permission cards and the secure-entry
sheet get NO entrance motion, so exact action/resource/scope and
Deny stay instantly visible. No motion repo is integrated: the
upstream audit (see docs/OPEN_SOURCE_REUSE_AUDIT.md, Slice 72) rejects
each candidate for a recorded reason and the framework APIs already
in the closure cover the shipped motion with zero APK-size cost.

No design-token value changes in this slice. Accessibility evidence
here is source-contract level (48dp targets, weight-based rows that
cannot clip at 320dp, content descriptions, no text under 12sp);
rendered screenshot/screen-reader proof on a device is still owed
and is NOT claimed. Residuals unchanged: EN ASR gated 635693775
bytes, cloud relay NOT built (LAN+QR+manual only), Jumi^2
loaded=False, peer E2E transport-only, local chat NOT E2E, durable
secrets refused no_secure_custody, Project/Shared import UI omitted.
"""

import hashlib
import re
import sys
import os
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

HEAD71 = "62aff318d0025c7e6fafe31477a9d3a5e32ae567"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "cd90868c86a24120fbbae39d1f691c69ba5096c40a848a6c341dc2c142c410a0"
NOTICES_BYTES = 353397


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


def test_motionfeel_native_contract_slice72():
    feel = (_voice() / "MotionFeel.kt").read_text()
    assert "object MotionFeel" in feel
    # Bounded, token-consistent durations; tiny visual-only shifts.
    assert "const val ENTER_MS = 180L" in feel
    assert "const val FADE_MS = 120L" in feel
    assert "const val PRESS_MS = 90L" in feel
    assert "const val ENTER_SHIFT_DP = 6" in feel
    assert "const val PRESS_SCALE = 0.98f" in feel
    for needle in (
        "TouchFeel.reducedMotion(context)",
        "DecelerateInterpolator()",
        ".alpha(1f)",
        "settle(view)",
        "view.alpha = 1f",
        "view.translationY = 0f",
        "view.scaleX = 1f",
        "view.scaleY = 1f",
    ):
        assert needle in feel, needle
    # Reduced motion settles instantly instead of animating.
    assert feel.count("reducedMotion(view.context)") >= 4
    # No looping, spring-overshoot or physics motion anywhere.
    for banned in (
        "REPEAT_INFINITE",
        "setRepeatCount",
        "OvershootInterpolator",
        "SpringAnimation",
        "ObjectAnimator",
    ):
        assert banned not in feel, banned


def test_touchfeel_press_feedback_slice72():
    feel = (_voice() / "TouchFeel.kt").read_text()
    assert "MIN_TARGET_DP = 48" in feel
    assert "button.stateListAnimator = null" in feel
    # Press scale rides the existing touch listener, never consumes.
    assert "MotionFeel.pressDown(view)" in feel
    assert "MotionFeel.pressUp(view)" in feel
    assert "Never consume: the click listener still fires normally." in feel
    # Haptics stay gated by the reduced-motion signal.
    assert "val quiet = reducedMotion(button.context)" in feel
    assert "if (!quiet)" in feel


def test_entrance_wiring_and_security_exclusions_slice72():
    main = _main()
    bubble = _segment(
        main, "private fun addChatBubble", "private fun chatCardButton"
    )
    assert "MotionFeel.animateIn(row)" in bubble
    assert "chatColumn.addView(row)" in bubble
    assert "service_unavailable" not in bubble

    receipt = _segment(
        main,
        "private fun showOutcomeReceiptIfAny",
        "private fun scrollChatToBottom",
    )
    assert "MotionFeel.animateIn(card)" in receipt

    working = _segment(
        main,
        "private fun showWorkingIndicator",
        "private fun hideWorkingIndicator",
    )
    assert "MotionFeel.fadeIn(row)" in working

    menu = _segment(
        main,
        "private fun insertMenuView",
        "private fun toggleMessageMenu",
    )
    assert "MotionFeel.fadeIn(menu)" in menu

    home = _segment(main, "private fun toggleHome", "private fun showHomeSection")
    assert "MotionFeel.fadeIn(homeSectionBody)" in home

    details = _segment(main, "private fun showDetails()", "private fun hideDetails")
    assert "MotionFeel.fadeIn(detailsPanel)" in details

    # Permission card: NO entrance motion at all - exact action,
    # resource, scope, purpose, duration and Deny stay instantly
    # visible. Deny remains a plain, always-present button.
    permission = _segment(
        main,
        "private fun addApprovalBubble",
        "private fun formatChatTime",
    )
    assert "MotionFeel." not in permission
    assert "declineButton" in permission
    assert "R.string.chat_decline" in permission
    assert "runChatContinuation(false, token)" in permission
    assert "R.string.perm_allow_once_real" in permission

    # Secure-entry sheet: NO entrance motion either.
    secure = _segment(
        main,
        "private fun renderSecureInputSheet",
        "private fun submitSecureInputFromSheet",
    )
    assert "MotionFeel." not in secure
    assert "secureInputBar.visibility = View.VISIBLE" in secure


def test_reaction_chip_label_and_pop_slice72():
    main = _main()
    chip = _segment(
        main,
        "private fun updateReactionChip",
        "private fun setReaction",
    )
    assert 'chip.contentDescription = if (emoji.isEmpty()) null else "Reaction: $emoji"' in chip
    assert "MotionFeel.popIn(chip)" in chip
    assert chip.index("MotionFeel.popIn(chip)") > chip.index("View.VISIBLE")


def test_tokens_and_notices_unchanged_slice72():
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
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (
        _root() / "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ).read_bytes() == data


def test_no_new_dependency_slice72():
    gradle = (
        _root()
        / "platform/android-voice/app/build.gradle.kts"
    ).read_text().lower()
    for banned in ("lottie", "dynamicanimation", "rebound"):
        assert banned not in gradle, banned
    assert 'implementation("com.google.android.material:material:1.12.0")' in gradle


def test_accessibility_320dp_contract_slice72():
    main = _main()
    # Icon-only / symbol controls keep spoken labels.
    for needle in (
        "R.string.chat_plus_desc",
        "R.string.chat_bubble_actions_desc",
        "R.string.secure_entry_desc",
        "R.string.privacy_pulse_detail_header",
        "R.string.app_name",
    ):
        assert needle in main, needle
    # 48dp fixed squares for the round controls (plus, overflow).
    # Slice 140 bump: +2 picker/member avatar 48dp squares -> 5 (Slice 138: +1 -> 3).
    assert main.count("LinearLayout.LayoutParams(dp(48), dp(48))") == 8  # Product Recovery: +mic, call icon, send icon
    # Shortcut rows and the chat input are weight-based, so nothing
    # clips at 320dp: rows share width, input takes the remainder.
    home = _segment(
        main, "private fun buildHomeSection", "private fun showDetails()"
    )
    assert "LinearLayout.LayoutParams(\n                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f" in home
    assert "shortcutRow1.addView(permissionsCard)" in home
    assert "shortcutRow1.addView(networkCard)" in home
    assert "shortcutRow2.addView(memoryCard)" in home
    # No fixed width beyond the 56dp avatar anywhere in the host.
    widths = [int(w) for w in re.findall(r"LayoutParams\(dp\((\d+)\)", main)]
    assert widths and max(widths) <= 56, widths
    # No text below 12sp in the host (timestamps included).
    sizes = [float(v) for v in re.findall(r"textSize = (\d+(?:\.\d+)?)f", main)]
    assert sizes and min(sizes) >= 12.0
    # Secure field and buttons keep 48dp heights.
    assert main.count("minimumHeight = dp(48)") >= 3


def test_audit_and_ci_slice72():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 72"):]
    assert HEAD71 in sec and MAIN_HEAD in sec
    assert "843 passed / 76 files" in sec
    for token in (
        "motion design thakbe gpy 6.3astra er moto",
        "tahole to valo repo lagbe jumir jonnnh",
        "lottie-android",
        "facebook/rebound",
        "dynamicanimation",
        "material-components",
        "Token changes: none",
        "635693775",
        "loaded=False",
        "test_beast_slice72.py",
        "Not a device claim",
        "Reduced motion",
        "MotionFeel",
    ):
        assert token in sec, token
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    order = [
        _discovered_test_names().index(name)
        for name in (
            "test_beast_slice71.py",
            "test_beast_slice72.py",
            "test_architecture.py",
        )
    ]
    assert len(set(order)) == len(order), order


def test_guards_residuals_slice72():
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    main = _main()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared)):
        assert "wabi" not in text.lower(), label
    assert main.count(".handle(") == 1
    # Slice 68 facts survive the premium pass untouched.
    strings = (_res() / "values/strings.xml").read_text()
    assert '<string name="home_ready_suffix">Your Jumi is ready.</string>' in strings
    assert '<string name="home_ready_subtitle">Private. Local. Yours.</string>' in strings
    assert '<string name="permissions_header">Privacy</string>' in strings

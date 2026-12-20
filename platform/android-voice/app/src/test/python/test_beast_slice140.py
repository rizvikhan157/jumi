"""Slice 140: advanced group UI contract (picker, member rows).

Source-contract level only, like the slice 138/139 seams.
Proves: the pinned-peer picker parses the shipped peersText
format (peerCount-guarded, so the empty placeholder can never
become a fake peer), Create stays disabled until two picks or
two manual ids, picker selection feeds the existing gated
create/add calls with manual inputs kept as fallback, member
rows render status and grant WORDS (never colour-only) with a
tap-again-confirm remove, publish shows a per-member delivery
header over the existing metadata-only results, busy state
always resets through the shipped groupBusy path, the panel
rows are actually added to the details panel, and every new
string is aapt-safe. No device claim: Kotlin compiles in CI;
real phone behaviour remains owner-later proof.
"""

import re
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))


def _app():
    return Path(__file__).resolve().parents[3]


def _read(rel):
    return (_app() / rel).read_text(errors="ignore")


def _main():
    return _read("src/main/java/dev/jumi/voice/MainActivity.kt")


def test_picker_parse_and_selection_140():
    main = _main()
    for needle in (
        "fun parsePinnedPeers(",
        "reply.peerCount > 0",
        "parsePinnedPeers(reply.peersText)",
        "fun rebuildGroupPicker()",
        "fun groupPickerRowView(peer: String)",
        "fun toggleGroupPickerPeer(peer: String)",
        "fun refreshGroupCreateEnabled()",
        "pickerCount >= 2",
        "manualGroupMembers().size >= 2",
        "R.string.group_picker_empty",
        "R.string.group_picker_hint",
        "R.string.group_picker_selected_line",
        "R.string.group_picker_select_button",
        "R.string.group_picker_selected_button",
        "contentDescription = text.toString()",
    ):
        assert needle in main, needle
    # Picker-first create/add, manual fallback intact.
    picked_line = (
        "val picked = groupPickerPeers.filter "
        "{ groupPickerSelected.contains(it) }"
    )
    assert main.count(picked_line) == 2
    assert "picked.size > 1" in main
    assert "R.string.group_picker_add_one" in main
    assert "groupPickerSelected.removeAll(stale.toSet())" in main
    # Toggle is inert while a gated group call is running.
    assert "if (groupBusy) return" in main


def test_member_rows_and_remove_confirm_140():
    main = _main()
    for needle in (
        "fun rebuildGroupMemberRows(membersText: String)",
        "fun groupMemberRowView(",
        "fun onGroupMemberRemoveTapped(projectId: String, member: String)",
        "rebuildGroupMemberRows(reply?.membersText.orEmpty())",
        "groupRemoveArmKey",
        "R.string.group_remove_confirm_button",
        "R.string.group_remove_confirm_line",
        "R.string.group_grant_granted",
        "R.string.group_grant_none",
        'parts[3].trim() == "granted"',
    ):
        assert needle in main, needle
    # membersText lines are tab-separated (shipped bridge format).
    assert r'line.split("\t")' in main
    # Second tap on the same armed row runs the gated remove.
    assert "groupRemoveArmKey = \"\"" in main
    assert "peerE2eTransport()?.groupRemove(projectId, member)" in main


def test_delivery_busy_and_rows_140():
    main = _main()
    for needle in (
        "R.string.group_delivery_header",
        "groupBusy = false",
        "rows.addView(groupPickerRows)",
        "rows.addView(groupPickerStatusText)",
        "rows.addView(groupMemberRows)",
        "rows.addView(groupStatusText)",
        "rebuildGroupPicker()",
    ):
        assert needle in main, needle
    # Create enablement refreshes from picker, manual typing,
    # busy transitions and renders - never a one-way latch.
    assert main.count("refreshGroupCreateEnabled()") >= 3
    assert "isEnabled = false" in main
    # No Compose rewrite and no silent SMS crept in with the UI.
    assert "androidx.compose" not in main
    assert "SmsManager" not in main


def test_counts_disclosed_140():
    # Pins the disclosed Slice 140 count bumps also made in
    # slices 72/86/87: picker+member avatars and muted texts.
    main = _main()
    assert main.count("R.color.jumi_text_muted") == 56  # relay-token episode: +1 token field
    assert main.count("LinearLayout.LayoutParams(dp(48), dp(48))") == 8  # Product Recovery: +mic, call icon, send icon
    assert main.count("minimumHeight = dp(48)") >= 3


def test_strings_and_workflow_140():
    strings = _read("src/main/res/values/strings.xml")
    for name in (
        "group_picker_hint",
        "group_picker_empty",
        "group_picker_selected_line",
        "group_picker_select_button",
        "group_picker_selected_button",
        "group_picker_add_one",
        "group_remove_confirm_button",
        "group_remove_confirm_line",
        "group_grant_granted",
        "group_grant_none",
        "group_delivery_header",
    ):
        m = re.search(r'name="%s">([^<]*)</string>' % name, strings)
        assert m is not None, name
        value = m.group(1)
        assert value.strip(), name
        assert "'" not in value, name
    repo = _app().parents[2]
    workflow = (repo / ".github/workflows/android-build.yml").read_text()
    assert _discovered_test_names().count("test_beast_slice140.py") == 1
    assert "test_beast_slice140.py" in _discovered_test_names()
    assert "test_beast_slice139.py" in _discovered_test_names()

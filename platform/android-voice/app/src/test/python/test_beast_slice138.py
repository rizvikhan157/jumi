"""Slice 138: on-device phone-number invite (local contacts only).

Proves: number normalization (incl. BD 01 -> +880), dedupe/sort/
search of the local list, bridge clean/share/status shapes, and
the honest boundaries - the share text builder has no number
parameter, no SMS permission or silent send exists anywhere, no
central lookup is claimed, and the Kotlin hosts expose the seam.
All numbers here are fictional test values.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.phone_invite import (  # noqa: E402
    build_share_text,
    clean_contacts,
    invite_capabilities,
    normalize_phone,
    search_contacts,
)

FAKE_BD_LOCAL = "01712-345678"
FAKE_BD_INTL = "+880 1712 345678"
FAKE_BD = "+8801712345678"
FAKE_US = "+1 (555) 010-0199"
FAKE_US_DIGITS = "+15550100199"
VALID_LINK = "jumi://pair-e2e?i=eyJ2IjoxfQ"


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "platform" / "android-voice").exists():
            return parent
    raise AssertionError("repo root not found")


def test_normalize_phone():
    assert normalize_phone(FAKE_BD_LOCAL) == FAKE_BD
    assert normalize_phone(FAKE_BD_INTL) == FAKE_BD
    assert normalize_phone(FAKE_US) == FAKE_US_DIGITS
    assert normalize_phone("8801712345678") == FAKE_BD
    assert normalize_phone("abc") == ""
    assert normalize_phone("123") == ""
    assert normalize_phone("") == ""
    assert normalize_phone(None) == ""
    assert normalize_phone("+88017123456789012345") == ""


def test_clean_contacts_dedupes_and_sorts():
    items = [
        {"name": "Rafi Fake", "number": FAKE_BD_LOCAL},
        {"name": "", "number": FAKE_BD_INTL},
        {"name": "Ana Fake", "phone": FAKE_US},
        {"name": "Bad Row", "number": "nope"},
        "not-a-dict",
        {"number": "5550100"},
    ]
    rows = clean_contacts(items)
    numbers = [r["number"] for r in rows]
    assert numbers.count(FAKE_BD) == 1
    by_number = {r["number"]: r["name"] for r in rows}
    assert by_number[FAKE_BD] == "Rafi Fake"
    assert by_number[FAKE_US_DIGITS] == "Ana Fake"
    assert by_number["5550100"] == ""
    names = [r["name"].lower() for r in rows]
    assert names == sorted(names)
    assert clean_contacts("not-a-list") == []
    capped = clean_contacts(
        [{"name": "N%d" % i, "number": "55501%05d" % i} for i in range(400)]
    )
    assert len(capped) == 300


def test_search_contacts_name_and_digits():
    rows = clean_contacts([
        {"name": "Rafi Fake", "number": FAKE_BD_LOCAL},
        {"name": "Ana Fake", "phone": FAKE_US},
    ])
    assert [r["name"] for r in search_contacts(rows, "rafi")] == ["Rafi Fake"]
    assert [r["name"] for r in search_contacts(rows, "1712345")] == ["Rafi Fake"]
    assert [r["name"] for r in search_contacts(rows, "5550100")] == ["Ana Fake"]
    assert search_contacts(rows, "zzz") == []
    assert len(search_contacts(rows, "")) == 2


def test_share_text_never_carries_a_number():
    text = build_share_text(VALID_LINK, "Rafi Fake")
    assert text is not None
    assert VALID_LINK in text
    assert "Rafi Fake" in text
    for fake in (FAKE_BD, "1712345678", FAKE_US_DIGITS):
        assert fake not in text
    assert build_share_text(VALID_LINK) is not None
    assert build_share_text("https://example.test/invite") is None
    assert build_share_text(VALID_LINK + " extra") is None
    assert build_share_text("") is None
    assert build_share_text(None) is None


def test_capabilities_are_honest():
    caps = invite_capabilities()
    assert caps["local_contacts_only"] is True
    assert caps["central_lookup"] is False
    assert caps["silent_sms"] is False
    assert caps["number_in_payload"] is False
    assert caps["requires_app_on_recipient"] is True
    assert caps["permission"] == "READ_CONTACTS"


def test_bridge_phone_invite_functions():
    items = json.dumps([
        {"name": "Rafi Fake", "number": FAKE_BD_LOCAL},
        {"name": "Ana Fake", "phone": FAKE_US},
        {"name": "Rafi Fake", "number": FAKE_BD_INTL},
    ])
    reply = android_bridge.phone_invite_clean(items, "")
    assert reply["ok"] is True
    assert reply["contact_count"] == 2
    lines = reply["contacts_text"].splitlines()
    assert any("Rafi Fake\t" + FAKE_BD == line for line in lines)
    searched = android_bridge.phone_invite_clean(items, "ana")
    assert searched["contact_count"] == 1
    bad = android_bridge.phone_invite_clean("not json", "")
    assert bad["ok"] is False
    assert bad["reason"] == "bad_items"
    share = android_bridge.phone_invite_share_text(VALID_LINK, "Rafi Fake")
    assert share["ok"] is True
    assert VALID_LINK in share["share_text"]
    assert FAKE_BD not in share["share_text"]
    assert android_bridge.phone_invite_share_text("https://x.test", "")["ok"] is False
    status = android_bridge.phone_invite_status()
    assert status["ok"] is True
    assert status["central_lookup"] is False
    assert status["silent_sms"] is False


def test_android_source_seams_and_no_sms():
    root = _repo_root()
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    assert "android.permission.READ_CONTACTS" in manifest
    assert "SEND_SMS" not in manifest
    main = (
        root
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()
    assert "ContactsContract.CommonDataKinds.Phone.CONTENT_URI" in main
    assert "Manifest.permission.READ_CONTACTS" in main
    assert "Intent.ACTION_SEND" in main
    assert "createChooser" in main
    assert "SmsManager" not in main
    core = (
        root
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/JumiCoreBridge.kt"
    ).read_text()
    assert "fun phoneInviteClean(" in core
    assert "fun phoneInviteShareText(" in core
    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        src = (
            root
            / "platform/android-voice/app/src/main/java/dev/jumi/voice"
        ).joinpath(host).read_text()
        assert "override fun phoneInviteClean(" in src, host
        assert "phone_invite_clean" in src, host
        assert "override fun phoneInviteShareText(" in src, host
    bridge = (
        root
        / "platform/android-voice/app/src/main/python/jumi_runtime/android_bridge.py"
    ).read_text()
    assert "def phone_invite_clean(" in bridge
    assert "def phone_invite_share_text(" in bridge
    assert "def phone_invite_status(" in bridge

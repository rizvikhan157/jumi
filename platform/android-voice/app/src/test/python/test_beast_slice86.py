"""Slice 86 tests: muted-contrast decision preparation + device audit.

On top of slice 85 (7cdb548), feat only; main untouched.
Slice 87 update (owner decision A: "A: #8D8D9A recommended bosao"):
shipped-token guards below are bumped to the applied state -
jumi_text_muted is now #8D8D9A and the 32 live refs use it.
Candidate/old-value ratio math is preserved unchanged as the
historical record; no other guard is weakened.
Proves (as bumped): shipped Text Muted is #8D8D9A; the old
#737380 ratios 4.36/4.03/3.74 fail AA normal text on the
three locked surfaces (pass large-text 3.0); at slice 86 shipped
Kotlin had ZERO R.color.jumi_text_muted refs - all 32 live
muted-style refs used R.color.jumi_muted == #A7A7B3 == Text
Secondary, so live text already rendered AA-passing and the
live defect was semantic collapse (muted == secondary), sizes
12-16sp = normal text; minimal candidate #81818E (+14/channel)
passes locked surfaces thinly, fails user bubble; RECOMMENDED
#8D8D9A (+26/channel) passes all surfaces with margin and stays
below Secondary. Slice 87 ships #8D8D9A (above); #81818E is not
shipped; all other guards unchanged.
No device/Pixel/screenshot claim.
"""
import hashlib
import re
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

NOTICES_SHA256 = "559ff08e0c3ba60a63cf007e88957ae47adf3883f14f49ffe71ac73b5f505fb3"
# Brand Eng1 (20 Dec 2026): Midnight Ownership 2.0 token split -
# surface #17171B / raised+composer #1C1C1E; guards bumped per
# the slice87 precedent.
BACKGROUND, SURFACE, RAISED, BUBBLE = "#000000", "#17171B", "#1C1C1E", "#26262E"
LOCKED = (BACKGROUND, SURFACE, RAISED)
ALLS = LOCKED + (BUBBLE,)
CUR, SEC, PRI = "#737380", "#A1A1AA", "#FFFFFF"
MINC, RECC = "#81818E", "#8D8D9A"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _read(rel):
    return (_root() / rel).read_text()


def _lum(hex_color):
    h = hex_color.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [((c + 0.055) / 1.055) ** 2.4 if c > 0.03928 else c / 12.92
           for c in vals]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(fg, bg):
    a, b = _lum(fg), _lum(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _ch(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _colors():
    xml = _read("platform/android-voice/app/src/main/res/values/colors.xml")
    out = {}
    for name, value in re.findall(r"<color name=\"([^\"]+)\">#FF([0-9A-Fa-f]{6})</color>", xml):
        out[name] = "#" + value.upper()
    return out


def _kotlin_files():
    base = _root() / "platform/android-voice/app/src/main/java"
    return sorted(base.rglob("*.kt"))


def test_shipped_tokens_unchanged_slice86():
    c = _colors()
    assert c["jumi_background"] == BACKGROUND
    assert c["jumi_surface"] == SURFACE
    assert c["jumi_surface_raised"] == RAISED
    assert c["jumi_text_secondary"] == SEC
    assert c["jumi_text"] == PRI
    # Slice 87: owner decision A applied (was CUR / #737380 in slice 86).
    assert c["jumi_text_muted"] == RECC
    assert c["jumi_muted"] == SEC
    assert c["jumi_muted"] == c["jumi_text_secondary"]
    assert c["jumi_text_muted"] != c["jumi_text_secondary"]
    assert c["jumi_text_muted"] != c["jumi_muted"]


def test_current_muted_fails_aa_normal_passes_large():
    # Historical old-value (#737380) math, preserved; shipped token
    # is now #8D8D9A (Slice 87, proved above and in slice87 tests).
    got = [_ratio(CUR, s) for s in LOCKED]
    for want, have in zip((4.49, 3.82, 3.64), got):  # Eng1 token split: surface #17171B, raised #1C1C1E
        assert abs(have - want) < 0.02, (want, have)
        assert have < 4.5
        assert have >= 3.0
    assert _ratio(CUR, BUBBLE) < 3.5


def test_minimal_candidate_thin_margin():
    got = [_ratio(MINC, s) for s in LOCKED]
    # Eng1 token split: minimal candidate passes #17171B surface,
    # thinly fails raised #1C1C1E and the user bubble.
    assert got[0] >= 4.5 and got[1] >= 4.5, got
    assert got[2] < 4.5
    assert _ratio(MINC, BUBBLE) < 4.5
    base = _ch(CUR)
    assert tuple(v - b for v, b in zip(_ch(MINC), base)) == (14, 14, 14)


def test_recommended_candidate_passes_with_margin():
    got = [_ratio(RECC, s) for s in LOCKED]
    assert all(v >= 4.5 for v in got), got
    assert min(got) >= 5.1
    assert _ratio(RECC, BUBBLE) >= 4.5
    base = _ch(CUR)
    assert tuple(v - b for v, b in zip(_ch(RECC), base)) == (26, 26, 26)


def test_candidate_hierarchy_below_secondary():
    assert _lum(RECC) < _lum(SEC)
    assert _lum(MINC) < _lum(SEC)
    assert RECC != SEC and MINC != SEC
    for s in ALLS:
        assert _ratio(RECC, s) < _ratio(SEC, s)
        assert _ratio(SEC, s) < _ratio(PRI, s)
    assert _lum(CUR) < _lum(RECC) < _lum(SEC) < _lum(PRI)


def test_muted_usage_inventory_slice86():
    total = 0
    per_file = {}
    hints = 0
    sizes = []
    for path in _kotlin_files():
        text = path.read_text(errors="ignore")
        # Slice 87: all 32 refs repointed; zero live jumi_muted refs.
        assert "R.color.jumi_muted" not in text, path
        n = text.count("R.color.jumi_text_muted")
        if n:
            per_file[path.name] = n
            total += n
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if "R.color.jumi_text_muted" in line:
                if "Hint" in line:
                    hints += 1
                found = None
                for j in range(max(0, i - 6), min(len(lines), i + 7)):
                    m = re.search(r"textSize\s*=\s*([0-9.]+)f", lines[j])
                    if m:
                        found = float(m.group(1))
                if found is not None:
                    sizes.append(found)
    assert total == 59  # Slice 140 bump -> 58; relay-token episode: +1 token field muted hint -> 59
    assert per_file == {"MainActivity.kt": 56,  # Slice 140: 55; relay-token episode: +1 token field = 56
                         "SharedProjectsActivity.kt": 2,
                         "QrScanActivity.kt": 1}
    assert hints == 4
    assert len(sizes) >= 30
    assert max(sizes) <= 16.0
    assert min(sizes) >= 12.0


def test_live_muted_value_passes_aa_because_alias_is_secondary():
    # Slice 87: jumi_muted definition retained unchanged (== SEC);
    # it now has zero shipped Kotlin refs (inventory test above).
    live = _colors()["jumi_muted"]
    assert live == SEC
    for s in ALLS:
        assert _ratio(live, s) >= 4.5


def test_recommended_candidate_now_shipped_and_audit_records_decision():
    # Slice 87: #8D8D9A shipped ONLY as the colors.xml token (once);
    # minimal #81818E still not shipped; no hardcoded hex in Kotlin.
    colors = _read("platform/android-voice/app/src/main/res/values/colors.xml").lower()
    assert colors.count("8d8d9a") == 1
    assert "737380" not in colors
    assert "81818e" not in colors
    for path in _kotlin_files():
        t = path.read_text(errors="ignore").lower()
        assert "8d8d9a" not in t and "81818e" not in t, path
        assert "737380" not in t, path
    audit = _read("docs/OPEN_SOURCE_REUSE_AUDIT.md")
    section = audit[audit.rindex("## Slice 86"):]
    for needle in ("#8D8D9A", "#81818E", "#737380", "32",
                   "R.color.jumi_text_muted", "system-images",
                   "owner decision", "NONE"):
        assert needle in section, needle


def test_guards_unchanged_slice86():
    main = _read("platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt")
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == 347634
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    workflow = _read(".github/workflows/android-build.yml")
    assert "test_beast_slice86.py" in _discovered_test_names()
    assert "test_beast_slice87.py" in _discovered_test_names()  # Slice 87 wiring

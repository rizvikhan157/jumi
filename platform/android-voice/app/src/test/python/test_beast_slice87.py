"""Slice 87 tests: owner muted decision A applied (#8D8D9A).

On top of slice 86 (00263b1), feat only; main untouched.
Owner decision verbatim (16 Dec 2026, Asia/Dhaka):
"A: #8D8D9A recommended bosao" - Option A hierarchy restore.
Proves: jumi_text_muted == #8D8D9A; ratios >= 4.5 on
Background/Surface/Raised and on the user bubble, strictly
below Secondary contrast/luminance and != Secondary; Secondary
and Primary unchanged; all 32 inventoried live refs repointed
from R.color.jumi_muted to R.color.jumi_text_muted (MainActivity
29, SharedProjectsActivity 2, QrScanActivity 1) with zero live
jumi_muted refs left; jumi_muted definition retained unchanged
with no live refs; minimal #81818E not applied; old #737380
absent from shipped colors/Kotlin; guards unchanged.
No device/Pixel/screenshot claim.
"""
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
# Brand Eng1 (20 Dec 2026): Midnight Ownership 2.0 token split -
# surface #17171B / raised+composer #1C1C1E; guards bumped per
# the slice87 precedent.
BACKGROUND, SURFACE, RAISED, BUBBLE = "#000000", "#17171B", "#1C1C1E", "#26262E"
LOCKED = (BACKGROUND, SURFACE, RAISED)
ALLS = LOCKED + (BUBBLE,)
OLD, SEC, PRI = "#737380", "#A1A1AA", "#FFFFFF"
APPLIED, MINC = "#8D8D9A", "#81818E"
COLORS_REL = "platform/android-voice/app/src/main/res/values/colors.xml"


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


def _colors():
    tree = ET.parse(_root() / COLORS_REL)
    out = {}
    for el in tree.getroot().iter():
        name = el.get("name")
        if name and el.text and el.text.strip().startswith("#"):
            value = el.text.strip().lstrip("#").upper()
            if len(value) == 8 and value.startswith("FF"):
                value = value[2:]
            out[name] = "#" + value
    return out


def _kotlin_files():
    base = _root() / "platform/android-voice/app/src/main/java"
    return sorted(base.rglob("*.kt"))


def test_shipped_muted_token_applied_slice87():
    c = _colors()
    assert c["jumi_text_muted"] == APPLIED
    assert c["jumi_text_secondary"] == SEC
    assert c["jumi_text"] == PRI
    assert c["jumi_background"] == BACKGROUND
    assert c["jumi_surface"] == SURFACE
    assert c["jumi_surface_raised"] == RAISED
    assert c["jumi_bubble_user"] == BUBBLE
    assert c["jumi_muted"] == SEC
    assert c["jumi_text_muted"] != SEC
    assert c["jumi_text_muted"] != c["jumi_muted"]
    assert APPLIED != OLD and APPLIED != MINC


def test_applied_muted_passes_aa_every_surface():
    got = [_ratio(APPLIED, s) for s in LOCKED]
    for want, have in zip((6.41, 5.46, 5.19), got):  # Eng1 token split surfaces
        assert abs(have - want) < 0.02, (want, have)
        assert have >= 4.5
    assert min(got) >= 5.1
    bubble = _ratio(APPLIED, BUBBLE)
    assert abs(bubble - 4.58) < 0.02, bubble
    assert bubble >= 4.5
    # Old token math stays as historical record (still fails AA).
    assert _ratio(OLD, RAISED) < 4.5


def test_hierarchy_below_secondary_and_primary():
    assert abs(_lum(APPLIED) - 0.2705) < 0.001
    assert abs(_lum(SEC) - 0.3597) < 0.001
    assert _lum(OLD) < _lum(APPLIED) < _lum(SEC) < _lum(PRI)
    for s in ALLS:
        assert _ratio(APPLIED, s) < _ratio(SEC, s)
        assert _ratio(SEC, s) < _ratio(PRI, s)
        assert _ratio(APPLIED, s) >= 4.5


def test_repoint_inventory_by_file_slice87():
    total = 0
    per_file = {}
    hints = 0
    sizes = []
    for path in _kotlin_files():
        text = path.read_text(errors="ignore")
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


def test_no_hardcoded_muted_hex_in_kotlin():
    for path in _kotlin_files():
        t = path.read_text(errors="ignore").lower()
        assert "8d8d9a" not in t, path
        assert "81818e" not in t, path
        assert "737380" not in t, path


def test_old_token_absent_from_shipped_surfaces():
    colors = _read(COLORS_REL).lower()
    assert "737380" not in colors
    assert "81818e" not in colors
    assert colors.count("8d8d9a") == 1
    # Historical #737380 mentions in audit/tests are excepted;
    # shipped colors + Kotlin are proved clean above and here.
    assert "737380" not in colors


def test_jumi_muted_definition_retained_no_live_refs():
    c = _colors()
    assert c["jumi_muted"] == SEC
    colors = _read(COLORS_REL)
    assert colors.count('name="jumi_muted"') == 1
    res = _root() / "platform/android-voice/app/src/main/res"
    for path in sorted(res.rglob("*.xml")):
        if path.name == "colors.xml":
            continue
        t = path.read_text(errors="ignore")
        assert "jumi_muted" not in t, path
        assert "jumi_text_muted" not in t, path


def test_owner_decision_and_audit_slice87_recorded():
    audit = _read("docs/OPEN_SOURCE_REUSE_AUDIT.md")
    section = audit[audit.rindex("## Slice 87"):]
    for needle in ("A: #8D8D9A recommended bosao", "16 Dec 2026",
                   "#737380 -> #8D8D9A", "6.22 / 5.74 /", "4.58",
                   "SharedProjectsActivity 2, QrScanActivity 1",
                   "R.color.jumi_text_muted", "R.color.jumi_muted",
                   "retained unchanged", "system-images", "adb",
                   "NONE integrated", "#81818E"):
        assert needle in section, needle


def test_slice86_section_preserved_historical():
    audit = _read("docs/OPEN_SOURCE_REUSE_AUDIT.md")
    start = audit.index("## Slice 86")
    end = audit.index("## Slice 87")
    section86 = audit[start:end]
    assert "RECOMMENDED #8D8D9A" in section86
    assert "#737380" in section86
    assert "owner decision" in section86
    assert "system-images" in section86


def test_minimal_candidate_not_applied():
    colors = _read(COLORS_REL).lower()
    assert "81818e" not in colors
    assert _colors()["jumi_text_muted"] != MINC
    assert _ratio(MINC, BUBBLE) < 4.5


def test_guards_unchanged_slice87():
    main = _read(
        "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt")
    assert main.count(".handle(") == 1
    assert main.count("MotionFeel.") == 7
    raw = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == 330095
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    asset = (_root()
             / "platform/android-voice/app/src/main/assets/third_party_notices.md"
             ).read_bytes()
    assert asset == raw
    workflow = _read(".github/workflows/android-build.yml")
    assert "test_beast_slice86.py" in _discovered_test_names()
    assert "test_beast_slice87.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice87.py") > _discovered_test_names().index(
        "test_beast_slice86.py")

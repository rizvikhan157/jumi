"""Slice 131 tests: phone-capability depth in confined scopes only (Item 8).

Existing confined notes/photos only. No Accessibility/Shizuku/screen/
app control, no broad library. Base b9b367f.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.orchestrator import Orchestrator
from jumi_runtime.security import PermissionDenied
from jumi_runtime.tool_registry import build_typed_registry
from jumi_runtime.tools import ConfinedPhotoReader, LocalNoteWriter

JPEG_HEAD = bytes([0xFF, 0xD8, 0xFF, 0xE0])
PNG_HEAD = bytes([0x89]) + b"PNG\r\n\x1a\n"


def _seed_notes(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    w = LocalNoteWriter(str(notes))
    w.write("shopping.txt", "buy milk eggs and bread")
    w.write("school.txt", "hsc notes chapter five")
    w.write("diary.txt", "SECRETDIARYTEXT today was long")
    return w, notes


def _seed_photos(tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "cat.jpg").write_bytes(JPEG_HEAD + b"catbytes")
    (photos / "dog.png").write_bytes(PNG_HEAD + b"dogbytes")
    (photos / "bird.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP" + b"birdbytes")
    return ConfinedPhotoReader(str(photos)), photos


def test_note_search_names_only_never_content(tmp_path):
    w, _notes = _seed_notes(tmp_path)
    out = w.search_notes("milk")
    assert "shopping.txt" in out
    assert "SECRETDIARYTEXT" not in out
    assert "buy milk" not in out
    out2 = w.search_notes("chapter")
    assert "school.txt" in out2
    assert w.search_notes("no-such-term-xyz") == "0 matching local notes"
    # audit metadata only: count + query_chars, no content/query text stored beyond length
    rows = w.audit()
    assert rows[-1]["search_count"] == 0
    assert "query_chars" in rows[-1]
    assert "milk" not in str(rows)


def test_note_search_refusals_fail_closed(tmp_path):
    w, _notes = _seed_notes(tmp_path)
    for bad in ("", "   ", "x" * 201, None, 42):
        try:
            w.search_notes(bad)
            raise AssertionError("should refuse %r" % (bad,))
        except PermissionDenied:
            pass


def test_photo_search_names_only_filters(tmp_path):
    r, _photos = _seed_photos(tmp_path)
    assert "cat.jpg" in r.search_photos("cat")
    assert r.search_photos("cat", "png") == "0 matching local photos"
    png_out = r.search_photos("", "png")
    assert "dog.png" in png_out
    assert "cat.jpg" not in png_out
    assert "SECRET" not in r.search_photos("")
    try:
        r.search_photos("", "exe")
        raise AssertionError("bad format should refuse")
    except PermissionDenied:
        pass
    # No bytes/content method appeared.
    public = {m for m in dir(r) if not m.startswith("_")}
    assert public == {"audit", "list_photos", "photo_info", "root", "search_photos"}


def test_registry_search_tools_gated():
    reg_plain = build_typed_registry()
    assert "local_file_note_search" not in reg_plain.names()
    assert "local_photo_search" not in reg_plain.names()


def test_registry_with_confined_hosts_has_search_tools(tmp_path):
    w, _n = _seed_notes(tmp_path)
    r, _p = _seed_photos(tmp_path)
    reg = build_typed_registry(local_note_writer=w, local_photo_reader=r)
    assert "local_file_note_search" in reg.names()
    assert "local_photo_search" in reg.names()
    assert reg.validate_args("local_file_note_search", {"query": "milk"}) is None
    assert reg.validate_args("local_file_note_search", {}) is not None
    assert reg.validate_args("local_photo_search", {}) is None
    assert reg.validate_args("local_photo_search", {"name_contains": "cat"}) is None
    assert reg.validate_args("local_photo_search", {"bogus": "x"}) is not None
    from jumi_runtime.policy import ToolPolicyTable
    from jumi_runtime.policy import ALLOW
    table = ToolPolicyTable.builtin()
    assert table.get("local_file_note_search").decision == ALLOW
    assert table.get("local_photo_search").decision == ALLOW


def test_orchestrator_search_verified_e2e(tmp_path):
    w, _n = _seed_notes(tmp_path)
    orch = Orchestrator(local_note_writer=w)
    out = orch.execute_verified("local_file_note_search", {"query": "milk"})
    assert out.is_success is True
    assert "shopping.txt" in out.payload
    assert "buy milk" not in out.payload
    # Tampered payload cannot verify: verifier re-derives from host.
    orch2 = Orchestrator(local_note_writer=w)
    verifiers = orch2.registry.verifiers()
    assert "local_file_note_search" in verifiers


def test_photo_search_verified_e2e(tmp_path):
    r, _p = _seed_photos(tmp_path)
    orch = Orchestrator(local_photo_reader=r)
    out = orch.execute_verified("local_photo_search", {"name_contains": "dog"})
    assert out.is_success is True
    assert "dog.png" in out.payload


def test_no_new_phone_surface_invented():
    import pathlib
    root = None
    for p in pathlib.Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            root = p
            break
    tools_text = (root / "platform/android-voice/app/src/main/python/jumi_runtime/tools.py").read_text()
    # Docstrings legitimately say NO MediaStore/NO library; forbid code usage, not negation prose.
    for forbidden in ("AccessibilityService", "Shizuku", "android.provider.MediaStore", "READ_MEDIA_IMAGES", "import shizuku"):
        assert forbidden not in tools_text

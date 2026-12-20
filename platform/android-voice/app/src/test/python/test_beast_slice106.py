"""Slice 106 tests: confined photo find mapping, search stays gated.

Base: feat/jumi-beast-architecture HEAD
fbc2796078329ade69c2a4c647fcb86e0686400a (Slice 105, CI 50246191647
attempt 1 success). main 5b5c83bf4427126755d8756a6f1edcd2cde2b079
untouched. No device/Pixel/two-phone claim.

Owner order carried from Main (18 Dec 2026): finish the two
code-feasible items Slice 105 left unmapped inside the existing
default-deny gateway. Photo find-photo is installed ONLY as a
confined, host-supplied photos folder (app-private jumi-photos):
bare image names, format-sniffed metadata, metadata-only audit,
no MediaStore, no broad library scan, no photo permission, never
image bytes. describe-photo stays tool_unmapped
(vision_tool_not_available - Jumi2/vision is later owner scope).
search-web stays tool_unmapped (search_provider_not_selected - the
owner chooses a provider/URL template; mapping it to bare-URL
opening would duplicate open-link dishonestly). No new provider,
API key, credential, dependency, Pixel proof, model or relay
server is claimed here.
"""

import hashlib
import inspect
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.policy import ALLOW, ToolPolicyTable  # noqa: E402
from jumi_runtime.security import Outcome, PermissionDenied, Status  # noqa: E402
from jumi_runtime.skill_manifest import required_permission_for  # noqa: E402
from jumi_runtime.skills import SENSITIVE_PERMISSIONS, default_skills  # noqa: E402
from jumi_runtime.specialist_executor import (  # noqa: E402
    ROLE_TOOLS,
    TASK_TOOL,
    UNMAPPED_TASK_REASONS,
    SpecialistExecutor,
)
from jumi_runtime.tool_registry import build_typed_registry  # noqa: E402
from jumi_runtime.tools import ConfinedPhotoReader, validate_tool_args  # noqa: E402

NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015

JPEG_HEAD = bytes([0xFF, 0xD8, 0xFF, 0xE0])
PNG_HEAD = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _kt(name):
    return _root() / f"platform/android-voice/app/src/main/java/dev/jumi/voice/{name}"


class _FakeOrchestrator:
    def __init__(self, outcome=None):
        self.calls = []
        self.outcome = outcome or Outcome(Status.SUCCEEDED, "done")

    def execute_verified(self, tool, args):
        self.calls.append((tool, dict(args)))
        return self.outcome


def _seed(tmp_path):
    """Confined photos folder: two real-header images + decoys."""
    photos = tmp_path / "photos"
    photos.mkdir()
    cat = JPEG_HEAD + b"SECRETIMAGEBYTES" + b"x" * 64
    (photos / "cat.jpg").write_bytes(cat)
    (photos / "dog.png").write_bytes(PNG_HEAD + b"PNGDATA" * 8)
    (photos / "anim.gif").write_bytes(b"GIF89a" + b"g" * 40)
    (photos / "pic.webp").write_bytes(
        b"RIFF" + bytes(4) + b"WEBP" + b"w" * 40)
    (photos / "fake.jpg").write_text("not an image at all")
    (photos / "notes.txt").write_text("hello")
    (photos / "link.jpg").symlink_to(photos / "cat.jpg")
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(JPEG_HEAD + b"outside-bytes")
    (photos / "esc.jpg").symlink_to(outside)
    return photos, cat


# -- confined photo reader -----------------------------------------------------


def test_reader_list_info_metadata_only_slice106(tmp_path):
    photos, cat = _seed(tmp_path)
    reader = ConfinedPhotoReader(str(photos))
    listed = reader.list_photos()
    assert listed == "4 local photo(s): anim.gif, cat.jpg, dog.png, pic.webp", listed

    info = reader.photo_info("cat.jpg")
    digest = hashlib.sha256(cat).hexdigest()[:12]
    assert info == f"cat.jpg (jpeg, {len(cat)} bytes, sha256:{digest})", info
    assert reader.photo_info("dog.png").startswith("dog.png (png, ")
    assert reader.photo_info("anim.gif").startswith("anim.gif (gif, ")
    assert reader.photo_info("pic.webp").startswith("pic.webp (webp, ")
    # Never image bytes/content: the planted marker is in neither the
    # returned string nor any audit row.
    assert "SECRETIMAGEBYTES" not in info
    assert "SECRETIMAGEBYTES" not in str(reader.audit())
    assert {"filename": "cat.jpg", "format": "jpeg", "bytes": len(cat),
            "sha256": digest} in reader.audit()
    # Public surface is metadata-only: no bytes/content method exists.
    public = {m for m in dir(reader) if not m.startswith("_")}
    # Cloud-8 Item 8 supersede: search_photos (names-only, confined) joins;
    # still no bytes/content/describe/library method.
    assert public <= {"audit", "list_photos", "photo_info", "root", "search_photos"}, public


def test_reader_case_and_empty_slice106(tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "UPPER.JPG").write_bytes(JPEG_HEAD + b"z" * 10)
    reader = ConfinedPhotoReader(str(photos))
    assert reader.photo_info("UPPER.JPG").startswith("UPPER.JPG (jpeg, ")
    assert "UPPER.JPG" in reader.list_photos()

    missing = ConfinedPhotoReader(str(tmp_path / "nope"))
    assert missing.list_photos() == "0 local photos"
    with pytest.raises(PermissionDenied):
        missing.photo_info("cat.jpg")


def test_reader_refusals_slice106(tmp_path):
    photos, _cat = _seed(tmp_path)
    reader = ConfinedPhotoReader(str(photos))
    backslash_name = "sub" + chr(92) + "cat.jpg"
    for bad in (
        "../cat.jpg",
        "sub/cat.jpg",
        backslash_name,
        "a..jpg",
        "notes.txt",
        "missing.jpg",
        "fake.jpg",      # extension lies about the magic bytes
        "link.jpg",      # symlink inside the folder
        "esc.jpg",       # symlink escaping the folder
        ".hidden.jpg",
        "",
    ):
        with pytest.raises(PermissionDenied):
            reader.photo_info(bad)
    with pytest.raises(PermissionDenied):
        reader.photo_info(123)  # type: ignore[arg-type]
    # Extension/format mismatch refuses.
    (photos / "wrong.png").write_bytes(JPEG_HEAD + b"q" * 8)
    with pytest.raises(PermissionDenied):
        reader.photo_info("wrong.png")
    # Oversize refuses metadata (sparse file keeps the test cheap).
    big = photos / "big.jpg"
    with open(big, "wb") as fh:
        fh.write(JPEG_HEAD)
        fh.truncate(32 * 1024 * 1024 + 1)
    with pytest.raises(PermissionDenied) as excinfo:
        reader.photo_info("big.jpg")
    assert "exceeds" in str(excinfo.value)


# -- registry / policy / skills --------------------------------------------------


def test_registry_policy_skills_slice106(tmp_path):
    plain = build_typed_registry()
    assert sorted(plain.names()) == ["forbidden_action", "send_note", "word_count"]

    photos, _cat = _seed(tmp_path)
    reader = ConfinedPhotoReader(str(photos))
    reg = build_typed_registry(local_photo_reader=reader)
    for tool in ("local_photo_list", "local_photo_info"):
        typed = reg.get(tool)
        assert typed is not None and typed.risky is False, tool
    assert validate_tool_args("local_photo_list", {}) is None
    assert validate_tool_args("local_photo_info", {"filename": "cat.jpg"}) is None
    assert validate_tool_args("local_photo_info", {}).startswith("missing_args")
    assert validate_tool_args(
        "local_photo_info", {"filename": "cat.jpg", "x": 1}).startswith("unexpected_args")

    table = ToolPolicyTable.builtin()
    for tool in ("local_photo_list", "local_photo_info"):
        assert table.is_declared(tool)
        assert table.get(tool).decision == ALLOW

    skills = {s.name: s for s in default_skills(reg.names())}
    assert "confined_photos" in skills
    assert skills["confined_photos"].tools == ("local_photo_list", "local_photo_info")
    assert skills["confined_photos"].permissions == ("confined_photos.read",)
    # The broad library permission stays sensitive/denied and undeclared.
    assert "photos.read" in SENSITIVE_PERMISSIONS
    assert "photos.read" not in skills["confined_photos"].permissions
    assert required_permission_for("local_photo_info")[1] == "confined_photos.read"
    assert required_permission_for("local_photo_list")[1] == "confined_photos.read"


# -- orchestrator gates + evidence verifier ---------------------------------------


def test_orchestrator_gates_and_verifier_slice106(tmp_path):
    photos, cat = _seed(tmp_path)
    reader = ConfinedPhotoReader(str(photos))
    orch = Orchestrator(local_photo_reader=reader)

    out = orch.execute_verified("local_photo_list", {})
    assert out.status == Status.SUCCEEDED, out
    assert out.payload.startswith("4 local photo(s):"), out.payload

    out = orch.execute_verified("local_photo_info", {"filename": "cat.jpg"})
    assert out.status == Status.SUCCEEDED, out
    digest = hashlib.sha256(cat).hexdigest()[:12]
    assert out.payload == f"cat.jpg (jpeg, {len(cat)} bytes, sha256:{digest})"

    # Traversal never reaches a success - the confined reader refuses.
    out = orch.execute_verified("local_photo_info", {"filename": "../cat.jpg"})
    assert out.status == Status.REFUSED, out

    # A fabricated payload cannot pass the evidence verifiers.
    verifiers = orch.registry.verifiers()
    bad_info = verifiers["local_photo_info"](
        {"filename": "cat.jpg"}, Outcome(Status.SUCCEEDED, "fabricated"))
    assert bad_info.status == Status.FAILED
    bad_list = verifiers["local_photo_list"](
        {}, Outcome(Status.SUCCEEDED, "fabricated"))
    assert bad_list.status == Status.FAILED

    info_scope = orch._tool_scope("local_photo_info", {"filename": "cat.jpg"})
    assert info_scope["resource"] == "file" and info_scope["capability"] == "read"
    assert info_scope["resource_id"] == "cat.jpg"
    list_scope = orch._tool_scope("local_photo_list", {})
    assert list_scope["resource"] == "folder" and list_scope["capability"] == "read"


# -- specialist executor mapping ----------------------------------------------------


def test_specialist_executor_mapping_slice106():
    assert TASK_TOOL["find-photo"] == "local_photo_list"
    assert "describe-photo" not in TASK_TOOL
    assert "search-web" not in TASK_TOOL
    assert ROLE_TOOLS["photo"] == frozenset({"local_photo_list", "local_photo_info", "local_photo_search"})
    assert UNMAPPED_TASK_REASONS == {
        "describe-photo": "vision_tool_not_available",
        "search-web": "search_provider_not_selected",
    }

    fake = _FakeOrchestrator()
    ex = SpecialistExecutor(orchestrator=fake)
    out = ex({"role": "photo", "task": "find-photo", "instruction": "cat"})
    assert out["tool"] == "local_photo_list" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_photo_list", {})

    out = ex({"role": "photo", "task": "find-photo", "instruction": "cat.jpg"})
    assert out["tool"] == "local_photo_info" and out["status"] == "succeeded", out
    assert fake.calls[-1] == ("local_photo_info", {"filename": "cat.jpg"})

    out = ex({"role": "photo", "task": "find-photo", "filename": "dog.png"})
    assert out["tool"] == "local_photo_info", out
    assert fake.calls[-1] == ("local_photo_info", {"filename": "dog.png"})

    out = ex({"role": "photo", "task": "find-photo", "resource_id": "anim.gif",
              "instruction": "x"})
    assert out["tool"] == "local_photo_info", out
    assert fake.calls[-1] == ("local_photo_info", {"filename": "anim.gif"})

    calls_before = list(fake.calls)
    for desc in (
        {"role": "photo", "task": "describe-photo", "instruction": "cat.jpg"},
        {"role": "browser", "task": "search-web", "instruction": "cats"},
        {"role": "voice", "task": "find-photo", "instruction": "cat.jpg"},
    ):
        out = ex(desc)
        assert out["status"] == "tool_unmapped", (desc, out)
        assert out["verified"] is False and out["ok"] is False
    assert fake.calls == calls_before  # orchestrator never approached


def test_specialist_real_orchestrator_slice106(tmp_path):
    photos, _cat = _seed(tmp_path)
    reader = ConfinedPhotoReader(str(photos))
    ex = SpecialistExecutor(orchestrator=Orchestrator(local_photo_reader=reader))
    out = ex({"role": "photo", "task": "find-photo", "instruction": "find"})
    assert out["status"] == "succeeded" and out["verified"] is True, out
    assert out["tool"] == "local_photo_list"
    out = ex({"role": "photo", "task": "find-photo", "instruction": "cat.jpg"})
    assert out["status"] == "succeeded" and out["verified"] is True, out
    assert out["tool"] == "local_photo_info"
    out = ex({"role": "photo", "task": "describe-photo", "instruction": "cat.jpg"})
    assert out["status"] == "tool_unmapped", out


# -- bridge / host wiring ------------------------------------------------------------


def test_bridge_wiring_slice106(tmp_path):
    params = list(inspect.signature(android_bridge.configure_storage).parameters)
    # Slice 106 appends AFTER relay_endpoint: every Slice 105 index holds.
    assert params.index("relay_endpoint") == params.index("browser_opener") + 1
    assert params.index("local_photos_dir") == params.index("relay_endpoint") + 1

    photos, _cat = _seed(tmp_path)
    android_bridge.close_storage()
    try:
        assert android_bridge.configure_storage(
            local_photos_dir=str(photos)) is True
        reader = android_bridge._LOCAL_PHOTO_READER
        assert reader is not None
        assert "cat.jpg" in reader.list_photos()
    finally:
        android_bridge.close_storage()
    assert android_bridge._LOCAL_PHOTO_READER is None

    for host in ("ChaquopyVoiceTransport.kt", "JumiRuntime.kt"):
        assert '"$base/jumi-photos"' in _kt(host).read_text(), host


def test_no_library_permission_or_search_surface_slice106(tmp_path):
    manifest = (
        _root()
        / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    assert "READ_MEDIA" not in manifest
    assert "READ_EXTERNAL_STORAGE" not in manifest

    photos, _cat = _seed(tmp_path)
    reg = build_typed_registry(local_photo_reader=ConfinedPhotoReader(str(photos)))
    # Cloud-8 Item 8 supersede: only the confined names-only photo search exists; no broad/web search surface.
    assert {n for n in reg.names() if "search" in n} == {"local_photo_search"}
    assert not any("describe" in name for name in reg.names())


def test_notices_unchanged_slice106():
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(notices) == NOTICES_BYTES
    assert hashlib.sha256(notices).hexdigest() == NOTICES_SHA256

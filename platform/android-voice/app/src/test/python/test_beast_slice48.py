"""Slice 48 tests: lock-layer audit + scoped memory + Network permission book.

Foundation slice on top of slice 47 (c867936). Guards the two pieces the
read-only lock audit found missing as code (not merely gated):

  * Layer 4 memory scopes - Personal / Project / Shared / Temporary in
    `ScopedMemoryStore`, checked on every recall, RAM only.
  * Layer 5 Jumi Network permission book - `NetworkPermissionLedger`:
    default deny, explicit project/file/calendar grants, auditable,
    revocable, shared-project lifecycle that grants nothing by itself.
    No transport, no sockets, no disk surface.

Also guards the audit/inventory records, the carried slice-44/45/46/47
truths (STL/ABI residual is in the audit text, loaded=False, EN excluded,
notices unchanged) and CI wiring. Not device-verified.
"""

import hashlib
import os
import subprocess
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

from jumi_runtime.memory import (  # noqa: E402
    MemoryScope,
    ScopedMemoryStore,
    build_context,
)
from jumi_runtime.network import (  # noqa: E402
    NetworkPermissionLedger,
    ResourceKind,
)

HEAD47 = "c86793617ebadd8b3fb8558b844a85b4014a7849"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"
LITERTLM_PIN = "61c2248d536c4f7519490df43dae367baf0c38ef"
ORT_PIN = "13c2f68d48ef6df293a54e16dee0622545dbfdd5"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _norm(t):
    return " ".join(t.split())


def _clocked_store(start=1000.0):
    now = [float(start)]
    store = ScopedMemoryStore(clock=lambda: now[0])
    return store, now


def test_scoped_memory_personal_project_shared_visibility():
    store, _now = _clocked_store()
    personal = store.remember("rizvi", "personal diary note", MemoryScope.PERSONAL)
    project = store.remember(
        "rizvi", "project roadmap v1", "project",
        project_id="jumi-launch", participants=("rizvi", "rafi"),
    )
    shared = store.remember(
        "rizvi", "shared launch date", "shared", shared_with=("rafi",),
    )
    assert personal > 0 and project > 0 and shared > 0
    # Owner sees all of their own entries, newest first.
    assert [e.id for e in store.recall("rizvi")] == [shared, project, personal]
    # Participant/grantee sees project + shared, never personal.
    assert [e.id for e in store.recall("rafi")] == [shared, project]
    assert store.recall("rafi", scope=MemoryScope.PERSONAL) == []
    assert [e.id for e in store.recall("rafi", project_id="jumi-launch")] == [project]
    assert store.recall("rafi", project_id="other-project") == []
    assert [e.id for e in store.recall("rafi", scope="shared")] == [shared]
    # A stranger sees nothing at all.
    assert store.recall("eve") == []
    assert store.recall("eve", "roadmap") == []


def test_scoped_memory_temporary_expiry_and_purge():
    store, now = _clocked_store()
    keep = store.remember("rizvi", "keep this fact")
    temp = store.remember("rizvi", "temporary code 42", "temporary", ttl_seconds=30)
    assert keep > 0 and temp > 0
    assert [e.id for e in store.recall("rizvi")] == [temp, keep]
    now[0] += 29
    assert [e.id for e in store.recall("rizvi")] == [temp, keep]
    now[0] += 1  # exactly at expiry: expires_at <= now is gone
    assert [e.id for e in store.recall("rizvi")] == [keep]
    assert store.count("rizvi") == 1
    assert store.count("rizvi", scope=MemoryScope.TEMPORARY) == 0
    assert store.purge_expired() == 0  # already purged by recall


def test_scoped_memory_fail_closed_validation():
    store, _now = _clocked_store()
    # Personal must not smuggle an ACL, project or TTL.
    assert store.remember("rizvi", "x", "personal", shared_with=("rafi",)) == -1
    assert store.remember("rizvi", "x", "personal", project_id="p1") == -1
    assert store.remember("rizvi", "x", "personal", ttl_seconds=10) == -1
    # Project needs id + owner-in-participants, and no shared ACL/TTL.
    assert store.remember("rizvi", "x", "project", participants=("rizvi",)) == -1
    assert store.remember("rizvi", "x", "project", project_id="p1") == -1
    assert store.remember(
        "rizvi", "x", "project", project_id="p1", participants=("rafi",)
    ) == -1
    assert store.remember(
        "rizvi", "x", "project", project_id="p1",
        participants=("rizvi",), shared_with=("rafi",),
    ) == -1
    # Shared needs at least one grantee other than the owner.
    assert store.remember("rizvi", "x", "shared") == -1
    assert store.remember("rizvi", "x", "shared", shared_with=("rizvi",)) == -1
    assert store.remember(
        "rizvi", "x", "shared", shared_with=("rafi",), participants=("rizvi",)
    ) == -1
    # Temporary needs a positive TTL and carries no ACL.
    assert store.remember("rizvi", "x", "temporary") == -1
    assert store.remember("rizvi", "x", "temporary", ttl_seconds=0) == -1
    assert store.remember("rizvi", "x", "temporary", ttl_seconds=-5) == -1
    assert store.remember(
        "rizvi", "x", "temporary", ttl_seconds=5, shared_with=("rafi",)
    ) == -1
    # Unknown scope / empty text / bad owner all fail closed.
    assert store.remember("rizvi", "x", "everywhere") == -1
    assert store.remember("rizvi", "   ") == -1
    assert store.remember("", "x") == -1
    assert store.remember("rizvi", "x" * 1001) == -1
    assert store.count() == 0
    assert store.recall("rizvi", scope="everywhere") == []


def test_scoped_memory_revoke_access_and_owner_only_forget():
    store, _now = _clocked_store()
    shared = store.remember(
        "rizvi", "shared launch date", "shared", shared_with=("rafi", "eve")
    )
    project = store.remember(
        "rizvi", "project roadmap v1", "project",
        project_id="jumi-launch", participants=("rizvi", "rafi"),
    )
    # Grantee loses access the moment the owner revokes it.
    assert store.revoke_access("rizvi", shared, "rafi") is True
    assert [e.id for e in store.recall("rafi")] == [project]
    assert [e.id for e in store.recall("eve")] == [shared]
    assert store.revoke_access("rizvi", project, "rafi") is True
    assert store.recall("rafi") == []
    # Revoke is owner-only, idempotent-false on repeats, never self-revoke.
    assert store.revoke_access("rafi", shared, "eve") is False
    assert store.revoke_access("rizvi", shared, "rafi") is False
    assert store.revoke_access("rizvi", shared, "rizvi") is False
    # Forget is owner-only too: a grantee cannot delete the owner's entry.
    assert store.forget("eve", shared) is False
    assert store.forget("rizvi", shared) is True
    assert store.forget("rizvi", shared) is False
    kinds = [e["kind"] for e in store.audit_events()]
    assert kinds.count("revoke_access") == 2
    assert kinds.count("forget") == 1
    # Audit records are content-free: no entry text anywhere in them
    # (project ids like "jumi-launch" are ids, not content, and may appear).
    assert all("shared launch date" not in str(e)
               and "project roadmap v1" not in str(e)
               for e in store.audit_events())


def test_scoped_memory_build_context_compat_and_no_disk():
    store, _now = _clocked_store()
    store.remember("rizvi", "rizvi personal fact")
    store.remember(
        "rizvi", "shared roadmap fact", "shared", shared_with=("rafi",)
    )
    # Duck-compatible with build_context(memory, owner, query, ...).
    as_owner = build_context(store, "rizvi", "fact")
    assert "rizvi personal fact" in as_owner
    assert "shared roadmap fact" in as_owner
    as_rafi = build_context(store, "rafi", "fact")
    assert "shared roadmap fact" in as_rafi
    assert "rizvi personal fact" not in as_rafi
    assert store.has_disk_surface() is False


def test_network_default_deny_and_explicit_grants():
    ledger = NetworkPermissionLedger(clock=lambda: 500.0)
    # Default = No Access, for every lock resource kind.
    for kind in ("project", "file", "calendar"):
        assert ledger.can_access("rafi-jumi", kind, "anything") is False
    gp = ledger.grant("rizvi-jumi", "rafi-jumi", "project", "jumi-launch")
    gf = ledger.grant("rizvi-jumi", "rafi-jumi", ResourceKind.FILE, "roadmap.pdf")
    gc = ledger.grant(
        "rizvi-jumi", "rafi-jumi", "calendar", "team-cal", actions=("read", "write")
    )
    assert gp and gf and gc
    assert ledger.can_access("rafi-jumi", "project", "jumi-launch") is True
    assert ledger.can_access("rafi-jumi", "file", "roadmap.pdf") is True
    assert ledger.can_access("rafi-jumi", "calendar", "team-cal", "write") is True
    # Action-bound: a read grant never becomes write.
    assert ledger.can_access("rafi-jumi", "project", "jumi-launch", "write") is False
    # Resource- and grantee-bound: nothing leaks sideways.
    assert ledger.can_access("rafi-jumi", "project", "other") is False
    assert ledger.can_access("eve-jumi", "project", "jumi-launch") is False
    assert ledger.can_access("rafi-jumi", "file", "jumi-launch") is False
    grants = ledger.grants_for(grantee="rafi-jumi")
    assert [g.grant_id for g in grants] == [gp, gf, gc]
    assert ledger.grants_for(grantee="eve-jumi") == []


def test_network_grant_expiry_revoke_and_invalid():
    now = [1000.0]
    ledger = NetworkPermissionLedger(clock=lambda: now[0])
    timed = ledger.grant(
        "rizvi-jumi", "rafi-jumi", "file", "draft.pdf", ttl_seconds=60
    )
    assert timed
    assert ledger.can_access("rafi-jumi", "file", "draft.pdf") is True
    now[0] += 60  # exactly at expiry: no longer active
    assert ledger.can_access("rafi-jumi", "file", "draft.pdf") is False
    assert ledger.grants_for(grantee="rafi-jumi", active_only=True) == []
    assert len(ledger.grants_for(grantee="rafi-jumi", active_only=False)) == 1
    # Revoke belongs to the grantor alone - and works exactly once.
    plain = ledger.grant("rizvi-jumi", "rafi-jumi", "file", "notes.pdf")
    assert ledger.revoke(plain, "rafi-jumi") is False
    assert ledger.can_access("rafi-jumi", "file", "notes.pdf") is True
    assert ledger.revoke(plain, "rizvi-jumi") is True
    assert ledger.revoke(plain, "rizvi-jumi") is False
    assert ledger.can_access("rafi-jumi", "file", "notes.pdf") is False
    # Invalid grants create nothing.
    assert ledger.grant("rizvi-jumi", "rizvi-jumi", "file", "x") == ""
    assert ledger.grant("rizvi-jumi", "rafi-jumi", "everything", "x") == ""
    assert ledger.grant("rizvi-jumi", "rafi-jumi", "file", "x", actions=("delete",)) == ""
    assert ledger.grant("rizvi-jumi", "rafi-jumi", "file", "x", ttl_seconds=0) == ""
    assert ledger.grant("", "rafi-jumi", "file", "x") == ""
    assert ledger.grant("rizvi-jumi", "rafi-jumi", "file", "") == ""
    assert ledger.has_network_surface() is False


def test_network_shared_project_flow_approval_grants_nothing():
    ledger = NetworkPermissionLedger(clock=lambda: 700.0)
    project = ledger.create_project("jumi-launch", "rizvi-jumi", "rafi-jumi")
    assert project is not None and project.status == "pending"
    assert ledger.create_project("jumi-launch", "rizvi-jumi", "eve-jumi") is None
    assert ledger.can_collaborate("jumi-launch", "rafi-jumi") is False
    # Only the invited peer can approve - not the owner, not a stranger.
    assert ledger.approve_project("jumi-launch", "rizvi-jumi") is None
    assert ledger.approve_project("jumi-launch", "eve-jumi") is None
    approved = ledger.approve_project("jumi-launch", "rafi-jumi")
    assert approved is not None and approved.status == "active"
    # Approval alone grants nothing: still default-denied until a grant.
    assert ledger.can_collaborate("jumi-launch", "rafi-jumi") is False
    assert ledger.can_access("rafi-jumi", "project", "jumi-launch") is False
    gid = ledger.grant("rizvi-jumi", "rafi-jumi", "project", "jumi-launch")
    assert gid
    assert ledger.can_collaborate("jumi-launch", "rafi-jumi") is True
    assert ledger.can_collaborate("jumi-launch", "rafi-jumi", "write") is False
    assert ledger.can_collaborate("jumi-launch", "eve-jumi") is False
    # Decline path on a second project.
    other = ledger.create_project("side-project", "rizvi-jumi", "rafi-jumi")
    assert other is not None
    declined = ledger.decline_project("side-project", "rafi-jumi")
    assert declined is not None and declined.status == "declined"
    assert ledger.approve_project("side-project", "rafi-jumi") is None
    # Revoke belongs to the owner and takes the project grants with it.
    assert ledger.revoke_project("jumi-launch", "rafi-jumi") is None
    revoked = ledger.revoke_project("jumi-launch", "rizvi-jumi")
    assert revoked is not None and revoked.status == "revoked"
    assert ledger.can_collaborate("jumi-launch", "rafi-jumi") is False
    assert ledger.can_access("rafi-jumi", "project", "jumi-launch") is False
    assert ledger.grants_for(grantee="rafi-jumi", active_only=True) == []
    kinds = [e.kind for e in ledger.audit_events()]
    for expected in ("project_invite", "project_approve", "project_decline",
                     "project_revoke", "grant", "revoke",
                     "access_allowed", "access_denied"):
        assert expected in kinds, expected


def test_audit_slice48_lock_table():
    root = _root()
    audit = (root / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 48"):]
    flat = _norm(sec)
    assert HEAD47 in sec and MAIN_HEAD in sec
    assert "509 passed / 52 files" in sec
    assert LLAMA_PIN in sec and LITERTLM_PIN in sec and ORT_PIN in sec
    assert "KEEP-PIN" in sec
    # Lock layers with verdicts and file evidence, not aspirations.
    assert "PRESENT (code) / runtime NOT PROVEN" in flat
    assert "PARTIAL" in sec
    assert "MISSING as transport" in flat
    for token in ("JumiAsr.kt", "KwsEngine.kt", "JumiTts.kt", "MicGate.kt",
                  "micro_agents.py", "on_device_llm.py", "memory.py",
                  "network.py", "security.py", "workflow.py",
                  "orchestrator.py", "knowledge_vault.py"):
        assert token in sec, token
    assert "Default = No Access" in sec
    assert "project/file/calendar" in flat
    assert "auditable" in flat and "revocable" in flat
    assert "No transport" in flat
    assert "loaded=False" in sec and "filesDir/models/jumi-1.gguf" in sec
    assert "339MB" in sec and "smolagents 1.23.0" in sec
    assert "sherpa-onnx 2.0.4" in flat and "Chaquopy 16.1.0" in flat
    assert "1533 strong" in flat and "1102 weak" in flat
    assert "test_beast_slice48.py" in sec and "Not a device claim" in flat


def test_inventory_slice48_record_and_header():
    root = _root()
    inv = (root / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    rec = inv[inv.index("**Slice 48 record"):inv.index("\n## 5.", inv.index("**Slice 48 record"))]
    flat = _norm(rec)
    assert HEAD47 in rec and MAIN_HEAD in rec
    assert "509 passed / 52 files" in rec
    assert "ScopedMemoryStore" in rec and "NetworkPermissionLedger" in rec
    assert "Default = No Access" in rec
    assert "project/file/calendar" in flat
    assert "No transport" in flat and "RAM only" in flat
    assert "loaded=False" in rec and "339MB" in rec
    assert "test_beast_slice48.py" in rec
    # Header bumped for slice 48 (older tests bumped with it).
    assert "at commit `29dbbb8` (slice 60), updated" in inv
    assert "in slice 61 on 2026-12-15" in inv
    assert "slice 48 added the lock-layer audit" in _norm(inv)
    assert "Since slice 48, `test_beast_slice48.py` additionally checks" in _norm(inv)
    assert "at commit `c867936` (slice 47), updated" not in inv


def test_notices_unchanged_and_no_network_surface_slice48():
    root = _root()
    data = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    runtime = root / "platform/android-voice/app/src/main/python/jumi_runtime"
    assert (root / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes() == data
    for name in ("network.py", "memory.py"):
        text = (runtime / name).read_text()
        for token in ("import socket", "urllib", "http.client", "requests",
                      "websocket"):
            assert token not in text, (name, token)
    manifest = (
        root / "platform/android-voice/app/src/main/AndroidManifest.xml"
    ).read_text()
    # Slice 64 test-only allowance: INTERNET is now a deliberate LAN-pairing permission.
    assert "android.permission.INTERNET" in manifest  # slice 64 supersedes the no-INTERNET guard


def test_ci_wiring_and_no_tracked_binaries_slice48():
    root = _root()
    workflow = (root / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice48.py" in _discovered_test_names()
    i47 = _discovered_test_names().index("test_beast_slice47.py")
    i48 = _discovered_test_names().index("test_beast_slice48.py")
    assert i47 < i48
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    for p in tracked:
        assert not p.endswith((
            ".onnx", ".pt", ".tar.bz2", ".gguf", ".so", ".litertlm",
            ".task", ".zip", ".aar", ".apk", ".whl")), p
    sums = (
        root / "platform/android-voice/ASSET_SHA256SUMS.txt"
    ).read_text().splitlines()
    assert len(sums) == 9 and all("asr/en" not in l for l in sums)

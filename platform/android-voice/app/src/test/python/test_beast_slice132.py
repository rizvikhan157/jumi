"""Slice 132: specialist routing for confined names-only search tools."""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from jumi_runtime.specialist_executor import SpecialistExecutor, TASK_TOOL, ROLE_TOOLS
from jumi_runtime.orchestrator import Orchestrator
from jumi_runtime.tools import LocalNoteWriter, ConfinedPhotoReader
from jumi_runtime.agent_roster import AgentRosterService
from jumi_runtime.specialist_scope import SpecialistScopeRegistry
from jumi_runtime.permission_gateway import PermissionGateway

JPEG = b"\xff\xd8\xff\xe0" + b"photo-bytes"

class Fake:
    def __init__(self): self.calls=[]
    def execute_verified(self, tool, args):
        self.calls.append((tool, args))
        class O: status="succeeded"
        return O()

def test_task_routes_are_closed_and_role_bound():
    assert TASK_TOOL["search-files"] == "local_file_note_search"
    assert TASK_TOOL["search-photos"] == "local_photo_search"
    assert "local_file_note_search" in ROLE_TOOLS["file"]
    assert "local_photo_search" in ROLE_TOOLS["photo"]
    fake=Fake(); ex=SpecialistExecutor(orchestrator=fake)
    a=ex({"role":"file","task":"search-files","resource":"file","resource_id":"milk"})
    b=ex({"role":"photo","task":"search-photos","resource":"folder","resource_id":"cat"})
    assert a["tool"] == "local_file_note_search" and a["status"] == "succeeded"
    assert b["tool"] == "local_photo_search" and b["status"] == "succeeded"
    assert fake.calls == [("local_file_note_search", {"query":"milk"}),
                          ("local_photo_search", {"name_contains":"cat", "format":""})]

def test_search_routing_fails_closed_on_bad_scope_or_empty_query():
    fake=Fake(); ex=SpecialistExecutor(orchestrator=fake)
    for d in (
        {"role":"file","task":"search-files","resource":"memory","resource_id":"milk"},
        {"role":"file","task":"search-files","resource":"folder","resource_id":"milk"},
        {"role":"photo","task":"search-photos","resource":"file","resource_id":"cat"},
        {"role":"photo","task":"search-photos","resource":"folder","resource_id":""},
        {"role":"voice","task":"search-files","resource":"file","resource_id":"milk"},
    ):
        out=ex(d)
        assert out["status"] == "tool_unmapped" and out["verified"] is False
    assert fake.calls == []

def test_real_orchestrator_search_verifiers_rederive(tmp_path):
    notes=tmp_path/"notes"; notes.mkdir()
    writer=LocalNoteWriter(str(notes)); writer.write("shopping.txt", "milk eggs")
    photos=tmp_path/"photos"; photos.mkdir(); (photos/"cat.jpg").write_bytes(JPEG)
    reader=ConfinedPhotoReader(str(photos))
    orch=Orchestrator(local_note_writer=writer, local_photo_reader=reader)
    ex=SpecialistExecutor(orchestrator=orch)
    n=ex({"role":"file","task":"search-files","resource":"file","resource_id":"milk"})
    p=ex({"role":"photo","task":"search-photos","resource":"folder","resource_id":"cat"})
    assert n["verified"] is True and n["tool"] == "local_file_note_search"
    assert p["verified"] is True and p["tool"] == "local_photo_search"
    assert orch._tool_scope("local_file_note_search", {"query": "milk"}) == {
        "tool": "local_file_note_search", "resource": "file", "capability": "read",
        "resource_id": "", "memory_scope": "", "memory_destination": "", "project_id": ""}
    assert orch._tool_scope("local_photo_search", {"name_contains": "cat"})["resource"] == "folder"
    assert "milk eggs" not in writer.search_notes("milk")

def test_roster_scope_gate_precedes_executor():
    scopes=SpecialistScopeRegistry()
    assert scopes.grant("agent-1", resources=["file"], capabilities=["read"])[0]
    calls=[]
    # A missing gateway is fail-closed after scope; out-of-scope never reaches it.
    svc=AgentRosterService(gateway_getter=lambda: None, executor=lambda d: calls.append(d), scope_registry=scopes)
    agent=svc.add_agent("Files", "file", "sparklet-dot", ["search-files"])["agent"]
    svc.set_enabled(agent["agent_id"], True, confirmed_by_owner=True)
    out=svc.request_execution(agent["agent_id"], task="search-files", resource="folder", resource_id="milk")
    assert out["reason"] == "out_of_scope_resource" and calls == []


def test_search_tools_pass_through_real_permission_gateway(tmp_path):
    notes=tmp_path/"notes"; notes.mkdir()
    writer=LocalNoteWriter(str(notes)); writer.write("class.txt", "physics chapter")
    photos=tmp_path/"photos"; photos.mkdir(); (photos/"cat.jpg").write_bytes(JPEG)
    gateway=PermissionGateway(owner_id="local")
    orch=Orchestrator(permission_gateway=gateway, local_note_writer=writer,
                      local_photo_reader=ConfinedPhotoReader(str(photos)))
    ex=SpecialistExecutor(orchestrator=orch)
    for desc, tool in (
        ({"role":"file","task":"search-files","resource":"file","resource_id":"physics"}, "local_file_note_search"),
        ({"role":"photo","task":"search-photos","resource":"folder","resource_id":"cat"}, "local_photo_search"),
    ):
        result=ex(desc)
        assert result["status"] == "succeeded" and result["verified"] is True
        assert result["tool"] == tool
    audit=gateway.audit_events()
    assert all(event["resource_id"] == "" for event in audit if event["resource"] in ("file", "folder"))

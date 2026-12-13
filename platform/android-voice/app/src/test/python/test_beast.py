"""Beast layer tests. No network, no model file, no GPU."""

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import Proposal, android_bridge
from jumi_runtime.knowledge_vault import LocalKnowledgeVault
from jumi_runtime.memory import SqliteLongTermMemory
from jumi_runtime.orchestrator import Orchestrator
from jumi_runtime.providers import ScriptedProvider
from jumi_runtime.shadow_mode import ShadowMode
from jumi_runtime.emotion import detect_emotion
from jumi_runtime.micro_agents import route
from jumi_runtime.on_device_llm import OnDeviceLLM, manifest_from_file


def test_on_device_not_loaded_is_honest():
    m = OnDeviceLLM(manifest_from_file("hermes-2.5-7b-q4_k_m", "/nonexistent.gguf"))
    assert not m.loaded
    assert m.status()["reason"] == "not_loaded"
    p = m.propose("hello", [])
    assert p.kind == "answer" and p.answer == ""


def test_on_device_loaded_runner(tmp_path):
    # Slice 17: loaded also requires the model file to be present, so
    # this test-double uses a real (tiny, temporary) file instead of a
    # bare relative name that does not exist.
    model = tmp_path / "model.gguf"
    model.write_bytes(b"fake-test-double")
    m = OnDeviceLLM(
        manifest_from_file("phi-3-mini-4b", str(model)),
        runner=lambda prompt: "reply:" + prompt,
        platform="android",
    )
    assert m.loaded
    assert m.backend == "NNAPI"
    assert m.propose("hi", []).answer == "reply:hi"


def test_on_device_bad_manifest():
    m = OnDeviceLLM(manifest_from_file("nope", "x.gguf"))
    assert m.status()["reason"] == "unknown_model"


def test_vault_put_search_delete():
    v = LocalKnowledgeVault()
    i = v.put("notes", "Bazar list", "rice, egg")
    assert v.count() == 1
    hits = v.search("Bazar")
    assert hits and hits[0]["body"] == "rice, egg"
    assert v.recall_for_prompt("Bazar")
    assert v.delete(i) and v.count() == 0
    v.close()


def test_vault_bad_collection():
    v = LocalKnowledgeVault()
    try:
        v.put("shell", "x", "y")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_shadow_never_exports():
    s = ShadowMode()
    s.observe_app("WhatsApp")
    s.observe_app("WhatsApp")
    s.observe_task("remind 9am")
    assert s.top_apps()[0][0] == "WhatsApp"
    try:
        s.export()
    except PermissionError:
        return
    raise AssertionError("expected PermissionError")


def test_emotion_bangla():
    assert detect_emotion("vai mon kharap, kosto pacchi") == "sad"
    assert detect_emotion("amazing wow, finally!") == "excited"
    assert detect_emotion("hello, bazar list dao") == "neutral"


def test_micro_route():
    assert route("open youtube and search") == "browser"
    assert route("send whatsapp message") == "chat"
    assert route("download this photo") == "file"


# ---------------------------------------------------------------------------
# Slice 2: persistent memory + phone wiring (bridge -> orchestrator)
# ---------------------------------------------------------------------------


def test_persistent_memory_survives_reopen(tmp_path):
    db = str(tmp_path / "mem.db")
    m = SqliteLongTermMemory(db, cap=2)
    assert m.has_disk_surface()
    m.remember("local", "bazar list dim")
    keep = m.remember("local", "school sokal 9ta")
    m.remember("local", "third fact")  # per-owner cap=2 evicts the oldest
    assert m.count("local") == 2
    assert m.recall("local", "bazar") == []
    m.close()

    reopened = SqliteLongTermMemory(db, cap=2)
    hits = reopened.recall("local", "school")
    assert hits and hits[0].id == keep and hits[0].text == "school sokal 9ta"
    assert reopened.recall("someone-else") == []  # owner isolation survives disk
    assert reopened.forget("local", hits[0].id)
    reopened.clear("local")
    assert reopened.count() == 0
    reopened.close()


def test_persistent_memory_redacts_and_rejects():
    m = SqliteLongTermMemory(":memory:")
    assert not m.has_disk_surface()  # an in-RAM db is not persistence
    m.remember("local", "token ghp_" + "A" * 36 + " leaked")
    stored = m.recall("local", "token")[0].text
    assert "ghp_" not in stored
    assert m.remember("local", "   ") == -1
    assert m.remember("", "fact") == -1
    m.close()


def test_orchestrator_wires_vault_shadow_and_persistent_memory(tmp_path):
    store = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    vault = LocalKnowledgeVault(str(tmp_path / "vault.db"))
    vault.put("notes", "bazar", "bazar theke dim kinte hobe")
    shadow = ShadowMode()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
        Proposal(kind="answer", answer="3 ta shobdo"),
    ])
    orch = Orchestrator(provider=provider, memory=store, vault=vault, shadow=shadow)
    out = orch.handle("bazar count koro", False)
    assert out.status == "succeeded" and out.verified and out.tool == "word_count"
    # Vault recall reached the model prompt as read-only context.
    assert "dim kinte hobe" in provider.seen[0]
    # Beast signals are computed outside the model; shadow saw the route label.
    assert orch.last_agent in ("chat", "browser", "voice")
    assert shadow.automate_candidates(threshold=1)
    # The verified tool success was remembered into the DURABLE store.
    assert store.recall("local", "word_count")
    store.close()
    vault.close()

    reopened = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    assert reopened.recall("local", "word_count")
    reopened.close()


def test_bridge_persistent_storage_wiring(tmp_path):
    try:
        assert android_bridge.configure_storage(
            str(tmp_path / "bridge-mem.db"), str(tmp_path / "bridge-vault.db"), "local", 500
        )
        assert android_bridge.storage_status()["persistent"] is True
        android_bridge.set_model(ScriptedProvider([
            Proposal(kind="tool", tool="word_count", args={"text": "a b"}),
            Proposal(kind="answer", answer="2 ta shobdo"),
        ]))
        out = android_bridge.handle("count a b", False)
        # The frozen three-key Kotlin contract is unchanged by persistence.
        assert set(out) == {"spoken", "status", "pending_token"}
        assert out["status"] == "succeeded"
        live = android_bridge._CURRENT
        assert live.memory is android_bridge._MEMORY
        assert live.vault is android_bridge._VAULT
        assert android_bridge._MEMORY.recall("local", "word_count")
    finally:
        android_bridge.close_storage()
        android_bridge.reset()
        android_bridge.set_model(None)


def test_bridge_storage_failure_falls_back_honestly():
    # A directory path is not a writable file: configure must refuse and
    # leave the bridge in the honest RAM-only state, never half-on.
    assert android_bridge.configure_storage("/nonexistent-dir-xyz/mem.db", None) is False
    assert android_bridge.storage_status()["persistent"] is False
    assert android_bridge.storage_status()["memory"] is False
    android_bridge.close_storage()

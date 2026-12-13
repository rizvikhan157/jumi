"""Slice 3 end-to-end smoke tests: beast modules wired into the real turn.

Proves, with ScriptedProvider / fake on-device runner only (no network, no
model weights, no GPU):
  * a Bangla/Banglish intent flows bridge -> orchestrator -> gate/verifier,
    with emotion + micro-agent routing computed outside the model and fed
    to shadow + prompt context,
  * vault recall reaches the prompt AND a verified note lands in the vault,
  * persistent (SQLite) memory is written on verified success and survives,
  * the frozen 3-key wire dict is unchanged,
  * a blocked proposal writes nothing anywhere,
  * the honest on-device slot answers through a fake runner and stays
    honest (proposes nothing) with no runner.

These tests prove the CODE PATH. They do not prove anything on a phone:
that still needs Rizvi's Pixel install + screenshot/log.
"""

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


def _reset():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    android_bridge.close_storage()


def test_banglish_turn_flows_through_wired_beast_path(tmp_path):
    store = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    vault = LocalKnowledgeVault(str(tmp_path / "vault.db"))
    vault.put("notes", "bazar", "bazar theke dim ar chal kinte hobe")
    shadow = ShadowMode()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
        Proposal(kind="answer", answer="3 ta shobdo"),
    ])
    orch = Orchestrator(provider=provider, memory=store, vault=vault, shadow=shadow)
    out = orch.handle("vai mon kharap, bazar count koro", False)

    assert out.status == "succeeded" and out.verified and out.tool == "word_count"
    assert out.language == "bn"  # Banglish input -> Bangla-first reply language
    # Emotion + routing computed outside the model, on the turn itself.
    assert orch.last_emotion == "sad"
    assert orch.last_agent == "chat"
    # Vault recall + routing hint both reached the model prompt.
    seen = provider.seen[0]
    assert "dim ar chal kinte hobe" in seen
    assert "emotion=sad" in seen and "agent=chat" in seen
    # Shadow observed the task AND the emotion/agent routines (counts only).
    counts = shadow.counts()
    assert counts["tasks"].get("chat", 0) >= 1
    assert counts["routines"].get("emotion:sad", 0) >= 1
    assert counts["routines"].get("agent:chat", 0) >= 1
    # Verified success remembered into the durable store, reopen-proof.
    assert store.recall("local", "word_count")
    store.close()
    vault.close()
    reopened = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    assert reopened.recall("local", "word_count")
    reopened.close()


def test_verified_note_lands_in_vault_after_single_approval(tmp_path):
    store = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    vault = LocalKnowledgeVault(str(tmp_path / "vault.db"))
    shadow = ShadowMode()
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="send_note", args={"text": "bazar theke dim kinte hobe"}),
        Proposal(kind="answer", answer="note rakhlam"),
    ])
    orch = Orchestrator(provider=provider, memory=store, vault=vault, shadow=shadow)
    pending = orch.handle("ekta note rakho: bazar theke dim kinte hobe", False)
    assert pending.status == "needs_confirmation" and pending.pending_token
    # Nothing written before the human approval: single-invocation rule.
    assert vault.count("notes") == 0

    done = orch.confirm(pending.pending_token, False)
    assert done.status == "succeeded" and done.verified and done.tool == "send_note"
    assert vault.count("notes") == 1
    hits = vault.search("dim")
    assert hits and hits[0]["body"] == "bazar theke dim kinte hobe"
    assert store.recall("local", "send_note")
    # Token is single-use: replaying it must not write a second vault entry.
    again = orch.confirm(pending.pending_token, False)
    assert again.status == "expired"
    assert vault.count("notes") == 1
    store.close()
    vault.close()


def test_blocked_proposal_writes_nothing(tmp_path):
    store = SqliteLongTermMemory(str(tmp_path / "mem.db"))
    vault = LocalKnowledgeVault(str(tmp_path / "vault.db"))
    provider = ScriptedProvider([
        Proposal(kind="tool", tool="shell_rm", args={"text": "x"}),
    ])
    orch = Orchestrator(provider=provider, memory=store, vault=vault, shadow=ShadowMode())
    out = orch.handle("vai kichu ekta koro", False)
    assert out.status == "blocked"
    assert vault.count() == 0
    assert store.count("local") == 0
    store.close()
    vault.close()


def test_bridge_banglish_e2e_and_shadow_accumulates(tmp_path):
    _reset()
    try:
        assert android_bridge.configure_storage(
            str(tmp_path / "b-mem.db"), str(tmp_path / "b-vault.db"), "local", 500
        )
        android_bridge._VAULT.put("notes", "bazar", "bazar theke dim kinte hobe")
        android_bridge.set_model(ScriptedProvider([
            Proposal(kind="tool", tool="word_count", args={"text": "a b"}),
            Proposal(kind="answer", answer="2 ta shobdo"),
            Proposal(kind="answer", answer="thik ache vai"),
        ]))
        out = android_bridge.handle("vai mon kharap, bazar count koro a b", False)
        assert set(out) == {"spoken", "status", "pending_token"}  # frozen wire keys
        assert out["status"] == "succeeded"
        status1 = android_bridge.beast_status()
        assert status1["last_emotion"] == "sad"
        assert status1["storage"]["persistent"] is True
        assert status1["shadow"]["routines"].get("emotion:sad", 0) >= 1
        assert android_bridge._MEMORY.recall("local", "word_count")

        out2 = android_bridge.handle("wow amazing, finally", False)
        assert out2["status"] == "succeeded"
        status2 = android_bridge.beast_status()
        assert status2["last_emotion"] == "excited"
        # Shadow counts survived the fresh-Orchestrator-per-handle policy.
        assert status2["shadow"]["routines"].get("emotion:sad", 0) >= 1
        assert status2["shadow"]["routines"].get("emotion:excited", 0) >= 1
        assert sum(status2["shadow"]["tasks"].values()) >= 2
    finally:
        _reset()


def test_on_device_slot_fake_runner_answers_through_bridge(tmp_path):
    _reset()
    try:
        # No runner: honest empty slot, runtime says no model configured.
        st = android_bridge.install_on_device_slot("jumi-1", "/nonexistent.gguf")
        assert st["loaded"] is False and st["valid"] is True
        out = android_bridge.handle("hello jumi", False)
        assert out["status"] == "unknown"
        assert "model configured" in out["spoken"]

        # Fake runner (test double, NOT a model): answers, gate unchanged.
        # Slice 17: loaded now also requires the model file to be
        # present, so the test-double installs a real temporary file.
        fake_model = tmp_path / "fake.gguf"
        fake_model.write_bytes(b"fake-test-double")
        st = android_bridge.install_on_device_slot(
            "jumi-1", str(fake_model), runner=lambda prompt: "thik ache vai"
        )
        assert st["loaded"] is True
        out = android_bridge.handle("wow amazing vai", False)
        assert out["status"] == "succeeded"
        assert out["spoken"] == "thik ache vai"
        assert android_bridge.beast_status()["last_emotion"] == "excited"
    finally:
        _reset()

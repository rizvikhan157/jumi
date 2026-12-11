"""Beast layer tests. No network, no model file, no GPU."""

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime.knowledge_vault import LocalKnowledgeVault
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


def test_on_device_loaded_runner():
    m = OnDeviceLLM(
        manifest_from_file("phi-3-mini-4b", "model.gguf"),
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

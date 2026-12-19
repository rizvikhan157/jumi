"""Slice 128 tests: engine abstraction + validation (cloud-8 Item 5).

Real engines only. llguidance OFF fail-closed. Base b9b367f.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.engine_abstraction import (
    EngineRegistry, UnconfiguredEngine, ValidatingEngine,
    constrained_decoding_status, default_engine_registry,
    validate_proposal_output,
)
from jumi_runtime.model import Proposal


def test_constrained_decoding_off_fail_closed():
    st = constrained_decoding_status()
    assert st["enabled"] is False
    assert st["status"] == "disabled_fail_closed"
    assert "LLAMA_LLGUIDANCE=OFF" in st["build_flag"]


def test_validate_proposal_output_cases():
    assert validate_proposal_output(Proposal(kind="answer", answer="hi there")) == []
    assert validate_proposal_output(Proposal(kind="answer", answer="")) == []
    assert validate_proposal_output(Proposal(kind="bogus")) == ["invalid_kind"]
    assert validate_proposal_output(Proposal(kind="tool", tool="", args={})) != []
    assert validate_proposal_output(Proposal(kind="tool", tool="word_count", args={"text": "x"}), {"word_count"}) == []
    assert validate_proposal_output(Proposal(kind="tool", tool="evil", args={}), {"word_count"}) == ["tool_not_described"]
    assert validate_proposal_output(Proposal(kind="tool", tool="word_count", args=["notdict"]), {"word_count"}) == ["args_not_a_dict"]
    long_answer = "x" * 4001
    assert validate_proposal_output(Proposal(kind="answer", answer=long_answer)) == ["answer_too_long"]
    assert validate_proposal_output(None) == ["invalid_kind"]


def test_validating_engine_fails_closed_on_bad_engine():
    class BadEngine:
        name = "bad"
        is_test_only = False
        def propose(self, prompt, tools):
            return Proposal(kind="tool", tool="not_described_tool", args={})
    eng = ValidatingEngine(BadEngine())
    out = eng.propose("hi", [{"name": "word_count"}])
    assert out.kind == "answer" and out.answer == ""
    assert eng.last_errors == ["tool_not_described"]

    class Exploding:
        name = "boom"
        is_test_only = False
        def propose(self, prompt, tools):
            raise RuntimeError("boom")
    eng2 = ValidatingEngine(Exploding())
    out2 = eng2.propose("hi", [])
    assert out2.kind == "answer" and out2.answer == ""
    assert eng2.last_errors == ["engine_exception"]


def test_registry_defaults_real_engines_only():
    reg = default_engine_registry()
    assert reg.names() == ["unconfigured"]
    assert reg.active().propose("hi", []).answer == ""
    assert reg.set_active("nope") is False
    statuses = reg.statuses()
    assert statuses[0]["engine"] == "unconfigured"
    assert statuses[0]["test_only"] is False


def test_registry_with_on_device_adapter():
    class FakeOnDevice:
        def propose(self, prompt, tools):
            return Proposal(kind="answer", answer="on device text")
        def status(self):
            return {"loaded": True, "model_id": "fake-slot"}
    reg = EngineRegistry(on_device=FakeOnDevice())
    assert "on_device_llm" in reg.names()
    active = reg.active()
    assert active.propose("hi", []).answer == "on device text"
    st = active.status()
    assert st["engine"] == "on_device_llm"
    assert st["loaded"] is True


def test_unconfigured_engine_honest():
    eng = UnconfiguredEngine()
    assert eng.propose("anything", [{"name": "word_count"}]).answer == ""
    assert eng.status()["loaded"] is False

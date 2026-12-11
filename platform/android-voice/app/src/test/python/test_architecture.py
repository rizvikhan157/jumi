"""Tests for the unified architecture layers.

Run:  python3 -m pytest platform/android-voice/app/src/test/python -v

Every test here exercises real code. No network, no paid provider, no GPU.
ScriptedProvider is a TEST DOUBLE and is never reported as intelligence.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import Proposal, Status  # noqa: E402
from jumi_runtime.memory import LongTermMemory, WorkingMemory, build_context  # noqa: E402
from jumi_runtime.observability import RingBufferSink, TeeSink, Tracer  # noqa: E402
from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.platform import (  # noqa: E402
    Capability,
    InMemoryPlatformBridge,
    robot_reference_bridge,
    windows_reference_bridge,
)
from jumi_runtime.providers import (  # noqa: E402
    CallableProvider,
    ProviderError,
    ProviderInfo,
    ProviderRegistry,
    ScriptedProvider,
    UnconfiguredProvider,
)
from jumi_runtime.skills import Skill, SkillError, SkillRegistry, default_skills  # noqa: E402
from jumi_runtime.tool_registry import (  # noqa: E402
    NoteStore,
    Param,
    PlatformToolAdapter,
    build_typed_registry,
)
from jumi_runtime.voice import (  # noqa: E402
    detect_language,
    normalize,
    reply_language,
)
from jumi_runtime.workflow import (  # noqa: E402
    InMemoryCheckpoints,
    Node,
    WorkflowEngine,
    WorkflowError,
    WorkflowState,
)

BANGLA = "আমি বাংলায় কথা বলি"
BANGLISH = "ami kemon achi bolo"


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------


def test_voice_detects_bangla_script():
    assert detect_language(BANGLA) == "bn"


def test_voice_detects_banglish():
    assert detect_language(BANGLISH) == "banglish"


def test_voice_detects_english():
    assert detect_language("what is the weather today") == "en"


def test_voice_english_with_one_borrowed_word_stays_english():
    # "note" is a Banglish marker but also plain English; it must not flip.
    assert detect_language("save a note for me please") == "en"


def test_voice_normalize_preserves_bangla():
    assert normalize("  " + BANGLA + "  ") == BANGLA


def test_voice_normalize_strips_control_chars():
    assert normalize("hi\x00there") == "hithere"


def test_voice_reply_language_mirrors_input():
    assert reply_language("", "bn") == "bn"
    assert reply_language("", "banglish") == "bn"
    assert reply_language("", "en") == "en"


def test_voice_explicit_preference_wins():
    assert reply_language("en", "bn") == "en"


# ---------------------------------------------------------------------------
# Memory
# ---------------------------------------------------------------------------


def test_memory_roundtrip():
    m = LongTermMemory()
    m.remember("u1", "likes tea")
    assert [e.text for e in m.recall("u1")] == ["likes tea"]


def test_memory_is_owner_isolated():
    m = LongTermMemory()
    m.remember("u1", "u1 secret")
    m.remember("u2", "u2 secret")
    assert [e.text for e in m.recall("u1")] == ["u1 secret"]
    assert [e.text for e in m.recall("u2")] == ["u2 secret"]


def test_memory_redacts_on_write():
    m = LongTermMemory()
    m.remember("u1", "password=hunter2")
    assert "hunter2" not in m.recall("u1")[0].text


def test_memory_cap_is_enforced():
    m = LongTermMemory(cap=3)
    for i in range(10):
        m.remember("u1", f"entry {i}")
    assert m.count("u1") == 3
    assert m.recall("u1")[0].text == "entry 9"


def test_memory_rejects_oversize_and_empty():
    m = LongTermMemory()
    assert m.remember("u1", "") == -1
    assert m.remember("u1", "x" * 2000) == -1


def test_memory_forget_and_clear():
    m = LongTermMemory()
    eid = m.remember("u1", "a")
    assert m.forget("u1", eid) is True
    m.remember("u1", "b")
    m.clear("u1")
    assert m.count("u1") == 0


def test_memory_has_no_disk_surface():
    assert LongTermMemory().has_disk_surface() is False


def test_working_memory_is_bounded():
    w = WorkingMemory(max_turns=2)
    for i in range(5):
        w.add("user", f"t{i}")
    assert len(w.turns()) == 2


def test_build_context_includes_facts_and_turns():
    m = LongTermMemory()
    m.remember("u1", "lives in Dhaka")
    w = WorkingMemory()
    w.add("user", "hello")
    ctx = build_context(m, "u1", "Dhaka", w)
    assert "lives in Dhaka" in ctx
    assert "hello" in ctx


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


def test_skill_registry_lifecycle():
    r = SkillRegistry(["word_count"])
    s = Skill("t", "1.0", "d", ("word_count",))
    r.register(s)
    assert r.active() == []
    assert r.enable("t") is True
    assert len(r.active()) == 1
    assert r.disable("t") is True
    assert r.active() == []


def test_skill_cannot_smuggle_a_tool():
    r = SkillRegistry(["word_count"])
    with pytest.raises(SkillError):
        r.register(Skill("evil", "1.0", "d", ("rm_rf",)))


def test_skill_requires_a_tool():
    r = SkillRegistry(["word_count"])
    with pytest.raises(SkillError):
        r.register(Skill("empty", "1.0", "d", ()))


def test_default_skills_only_reference_allowlisted_tools():
    reg = build_typed_registry()
    for skill in default_skills(reg.names()):
        for tool in skill.tools:
            assert tool in reg.names()


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------


def test_registry_has_no_shell_or_fs_tool():
    names = build_typed_registry().names()
    for forbidden in ("shell", "exec", "run", "read_file", "write_file", "open"):
        assert forbidden not in names


def test_registry_rejects_duplicate():
    reg = build_typed_registry()
    with pytest.raises(ValueError):
        reg.add(reg.typed("word_count"))


def test_registry_validates_extra_args():
    reg = build_typed_registry()
    assert reg.validate_args("word_count", {"text": "a", "evil": 1}) is not None


def test_registry_validates_missing_args():
    reg = build_typed_registry()
    assert reg.validate_args("word_count", {}) is not None


def test_registry_accepts_good_args():
    reg = build_typed_registry()
    assert reg.validate_args("word_count", {"text": "a b"}) is None


def test_registry_unknown_tool_is_none():
    assert build_typed_registry().get("nope") is None


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------


def test_unconfigured_provider_proposes_nothing():
    p = UnconfiguredProvider()
    assert p.propose("hi", []).answer == ""


def test_scripted_provider_replays():
    p = ScriptedProvider([Proposal(kind="answer", answer="one")])
    assert p.propose("x", []).answer == "one"
    assert p.propose("x", []).answer == "no more steps"


def test_callable_provider_adapts_a_function():
    p = CallableProvider(lambda prompt, tools: Proposal(kind="answer", answer="ok"))
    assert p.propose("x", []).answer == "ok"


def test_callable_provider_rejects_bad_return():
    p = CallableProvider(lambda prompt, tools: "not a proposal")
    with pytest.raises(ProviderError):
        p.propose("x", [])


def test_callable_provider_wraps_exceptions():
    def boom(prompt, tools):
        raise RuntimeError("nope")

    with pytest.raises(ProviderError):
        CallableProvider(boom).propose("x", [])


def test_provider_registry_swap():
    r = ProviderRegistry()
    r.register("a", ScriptedProvider([Proposal(kind="answer", answer="A")]))
    r.register("b", ScriptedProvider([Proposal(kind="answer", answer="B")]))
    assert r.use("a") is True
    assert r.active().propose("x", []).answer == "A"
    assert r.use("b") is True
    assert r.active().propose("x", []).answer == "B"


def test_provider_registry_unknown_use_fails():
    assert ProviderRegistry().use("nope") is False


# ---------------------------------------------------------------------------
# Workflow
# ---------------------------------------------------------------------------


def test_workflow_runs_all_nodes():
    eng = WorkflowEngine()
    state = WorkflowState("r1", "goal")
    nodes = [
        Node("a", lambda s: s),
        Node("b", lambda s: s),
    ]
    out = eng.run(state, nodes)
    assert out.finished is True
    assert out.done == ["a", "b"]


def test_workflow_checkpoints_before_each_node():
    cps = InMemoryCheckpoints()
    eng = WorkflowEngine(cps)
    eng.run(WorkflowState("r1", "g"), [Node("a", lambda s: s)])
    assert cps.load("r1") is not None


def test_workflow_failure_is_recorded_not_hidden():
    def boom(state):
        raise RuntimeError("bad")

    eng = WorkflowEngine()
    with pytest.raises(WorkflowError):
        eng.run(WorkflowState("r1", "g"), [Node("a", boom)])
    assert eng.recover("r1").failed.startswith("a:")


def test_workflow_resumes_from_checkpoint():
    calls = []

    def first(state):
        calls.append("first")
        return state

    def second(state):
        calls.append("second")
        return state

    cps = InMemoryCheckpoints()
    eng = WorkflowEngine(cps)
    eng.run(WorkflowState("r1", "g"), [Node("first", first)])
    # A second engine with the same store resumes and skips node 0.
    eng2 = WorkflowEngine(cps)
    eng2.run(WorkflowState("r1", "g"), [Node("first", first), Node("second", second)])
    assert calls.count("first") == 1
    assert calls.count("second") == 1


def test_workflow_rejects_too_many_steps():
    eng = WorkflowEngine()
    nodes = [Node(f"n{i}", lambda s: s) for i in range(20)]
    with pytest.raises(WorkflowError):
        eng.run(WorkflowState("r1", "g"), nodes)


# ---------------------------------------------------------------------------
# Observability
# ---------------------------------------------------------------------------


def test_sink_redacts_secrets():
    sink = RingBufferSink()
    sink.emit("info", "call", token="sk-abcdefghijklmnop1234")
    assert "sk-abcdefghijklmnop1234" not in sink.lines()[0]


def test_sink_is_bounded():
    sink = RingBufferSink(cap=5)
    for i in range(20):
        sink.emit("info", "e", i=i)
    assert sink.count() == 5


def test_tee_sink_survives_a_broken_sink():
    class Broken:
        def emit(self, *a, **k):
            raise RuntimeError("boom")

    good = RingBufferSink()
    TeeSink(Broken(), good).emit("info", "e")
    assert good.count() == 1


def test_tracer_stamps_run_id():
    sink = RingBufferSink()
    Tracer(sink=sink, run_id="r9").info("x")
    assert "r9" in sink.lines()[0]


# ---------------------------------------------------------------------------
# Platform (Windows / robotics)
# ---------------------------------------------------------------------------


def test_windows_bridge_exposes_capabilities():
    b = windows_reference_bridge()
    assert "open_app" in b.capabilities()


def test_platform_tool_is_risky_and_gated():
    b = windows_reference_bridge()
    tool = PlatformToolAdapter(b, "open_app", "Open an app.", (Param("app"),)).to_tool()
    assert tool.spec.risky is True
    assert tool.spec.name == "windows.open_app"


def _platform_orchestrator(bridge):
    adapter = PlatformToolAdapter(bridge, "open_app", "Open an app.", (Param("app"),))
    name, checker = adapter.verifier_for()
    return Orchestrator(extra_tools=[adapter.to_tool()], extra_verifiers={name: checker}), adapter


def test_platform_tool_requires_approval_through_the_gate():
    b = windows_reference_bridge()
    orch, _ = _platform_orchestrator(b)
    out = orch.execute_verified("windows.open_app", {"app": "notepad"})
    assert out.status is Status.NEEDS_CONFIRMATION
    assert b.calls == []  # nothing ran


def test_platform_tool_runs_after_approval():
    b = windows_reference_bridge()
    orch, _ = _platform_orchestrator(b)
    orch.ledger.grant("windows.open_app", {"app": "notepad"})
    out = orch.execute_verified("windows.open_app", {"app": "notepad"})
    assert out.status is Status.SUCCEEDED
    assert b.calls == [("open_app", {"app": "notepad"})]


def test_platform_tool_without_a_verifier_cannot_be_blessed():
    # No registered checker => the verifier returns UNKNOWN, never success.
    b = windows_reference_bridge()
    adapter = PlatformToolAdapter(b, "open_app", "Open an app.", (Param("app"),))
    orch = Orchestrator(extra_tools=[adapter.to_tool()])
    orch.ledger.grant("windows.open_app", {"app": "notepad"})
    out = orch.execute_verified("windows.open_app", {"app": "notepad"})
    assert out.status is Status.UNKNOWN
    assert out.is_success is False


def test_platform_verifier_rejects_an_unrecorded_call():
    # The checker re-reads the bridge's own log, not the payload.
    b = windows_reference_bridge()
    adapter = PlatformToolAdapter(b, "open_app", "Open an app.", (Param("app"),))
    _, checker = adapter.verifier_for()
    from jumi_runtime.security import Outcome

    fake = checker({"app": "notepad"}, Outcome(Status.SUCCEEDED, "ok", "did it"))
    assert fake.status is Status.FAILED
    assert fake.reason == "verification_mismatch"


def test_robot_bridge_capabilities_are_all_risky():
    b = robot_reference_bridge()
    assert all(c["risky"] for c in b.describe())


def test_platform_unknown_capability_denied():
    b = InMemoryPlatformBridge("x", [Capability("a", "d", True, ())])
    with pytest.raises(Exception):
        b.invoke("nope", {})


# ---------------------------------------------------------------------------
# Orchestrator end to end
# ---------------------------------------------------------------------------


def test_orchestrator_answers_without_a_model_honestly():
    out = Orchestrator().handle("what is the weather")
    assert out.status == Status.UNKNOWN.value
    assert "model" in out.spoken.lower()


def test_orchestrator_runs_a_safe_tool():
    p = ScriptedProvider(
        [
            Proposal(kind="tool", tool="word_count", args={"text": "a b c"}),
            Proposal(kind="answer", answer="three"),
        ]
    )
    out = Orchestrator(provider=p).handle("count a b c")
    assert out.status == Status.SUCCEEDED.value
    assert out.spoken == "three"
    # A tool ran and was independently verified in this turn.
    assert out.verified is True
    assert out.tool == "word_count"


def test_orchestrator_does_not_claim_verification_without_a_tool():
    p = ScriptedProvider([Proposal(kind="answer", answer="just words")])
    out = Orchestrator(provider=p).handle("hi")
    assert out.status == Status.SUCCEEDED.value
    assert out.verified is False
    assert out.tool == ""


def test_orchestrator_blocks_unknown_tool():
    p = ScriptedProvider([Proposal(kind="tool", tool="open_shell", args={"cmd": "ls"})])
    out = Orchestrator(provider=p).handle("run ls")
    assert out.status == Status.BLOCKED.value
    assert "not allowed" in out.spoken.lower()


def test_orchestrator_defers_risky_tool_then_confirms():
    notes = NoteStore()
    p = ScriptedProvider([Proposal(kind="tool", tool="send_note", args={"text": "buy milk"})])
    orch = Orchestrator(provider=p, notes=notes)
    first = orch.handle("note buy milk")
    assert first.status == Status.NEEDS_CONFIRMATION.value
    assert notes.all() == []
    done = orch.confirm(first.pending_token)
    assert done.status == Status.SUCCEEDED.value
    assert notes.all() == ["buy milk"]


def test_orchestrator_confirmation_is_single_use():
    notes = NoteStore()
    p = ScriptedProvider([Proposal(kind="tool", tool="send_note", args={"text": "x"})])
    orch = Orchestrator(provider=p, notes=notes)
    token = orch.handle("note x").pending_token
    orch.confirm(token)
    assert orch.confirm(token).status == Status.EXPIRED.value


def test_orchestrator_decline_executes_nothing():
    notes = NoteStore()
    p = ScriptedProvider([Proposal(kind="tool", tool="send_note", args={"text": "x"})])
    orch = Orchestrator(provider=p, notes=notes)
    token = orch.handle("note x").pending_token
    orch.decline(token)
    assert notes.all() == []
    assert orch.confirm(token).status == Status.EXPIRED.value


def test_orchestrator_bangla_roundtrip():
    p = ScriptedProvider(
        [
            Proposal(kind="tool", tool="word_count", args={"text": BANGLA}),
            Proposal(kind="answer", answer="চার শব্দ"),
        ]
    )
    out = Orchestrator(provider=p).handle("কত শব্দ?")
    assert out.language == "bn"
    assert out.spoken == "চার শব্দ"


def test_orchestrator_banglish_gets_bangla_reply_language():
    p = ScriptedProvider([Proposal(kind="answer", answer="ঠিক আছে")])
    out = Orchestrator(provider=p).handle(BANGLISH)
    assert out.language == "bn"


def test_orchestrator_locked_refuses():
    assert Orchestrator().handle("do it", locked=True).status == Status.LOCKED.value


def test_orchestrator_empty_transcript():
    assert Orchestrator().handle("   ").status == Status.EMPTY.value


def test_orchestrator_never_raises_on_bad_input():
    assert Orchestrator().handle(123).status == Status.FAILED.value


def test_orchestrator_remembers_only_verified_success():
    p = ScriptedProvider(
        [
            Proposal(kind="tool", tool="word_count", args={"text": "a b"}),
            Proposal(kind="answer", answer="two"),
        ]
    )
    orch = Orchestrator(provider=p)
    orch.handle("count a b")
    assert orch.memory.count("local") == 1


def test_orchestrator_does_not_remember_a_blocked_call():
    p = ScriptedProvider([Proposal(kind="tool", tool="open_shell", args={})])
    orch = Orchestrator(provider=p)
    orch.handle("run ls")
    assert orch.memory.count("local") == 0


def test_orchestrator_provider_swap_needs_no_runtime_change():
    a = Orchestrator(provider=ScriptedProvider([Proposal(kind="answer", answer="A")]))
    b = Orchestrator(provider=ScriptedProvider([Proposal(kind="answer", answer="B")]))
    assert type(a) is type(b)
    assert a.handle("x").spoken == "A"
    assert b.handle("x").spoken == "B"


def test_orchestrator_verifier_rejects_fabricated_value():
    from jumi_runtime.security import Outcome, Verifier

    v = Verifier()
    fake = v.verify("word_count", {"text": "a b c"}, Outcome(Status.SUCCEEDED, "ok", 99))
    assert fake.status is Status.FAILED


def test_orchestrator_redacts_secret_in_reply():
    p = ScriptedProvider([Proposal(kind="answer", answer="key is sk-abcdefghijklmnop1234")])
    out = Orchestrator(provider=p).handle("what is the key")
    assert "sk-abcdefghijklmnop1234" not in out.spoken


def test_orchestrator_skills_are_registered():
    orch = Orchestrator()
    assert "text_stats" in [s.name for s in orch.skills.all()]

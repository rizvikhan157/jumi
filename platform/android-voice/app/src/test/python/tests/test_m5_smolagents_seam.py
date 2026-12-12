"""M5.0: the smolagents ToolCallingAgent seam must actually be reachable.

`smolagents_model.py` shipped with a full `SmolagentsModel` adapter, but
nothing imported it: `grep -rn smolagents_model` across the app found only the
module itself. So the ToolCallingAgent was never constructed on any path, and
the "primary agent engine" was dead code.

`android_bridge.set_agent()` is the seam that fixes that. These tests pin it.

smolagents is NOT installed in the test interpreter (it is a Chaquopy pip
dependency on device), so the honest behaviour here is `set_agent() -> False`
and `agent_kind() == "none"`. That is asserted rather than skipped: a seam
that silently claims success when the dependency is missing would be worse
than no seam at all.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jumi_runtime import Proposal, Status  # noqa: E402
from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime import smolagents_model  # noqa: E402
from jumi_runtime.providers import ScriptedProvider  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_bridge():
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None
    yield
    android_bridge.reset()
    android_bridge.set_model(None)
    android_bridge._AGENT = None


def test_agent_kind_is_none_by_default():
    assert android_bridge.agent_kind() == "none"


def test_set_agent_is_honest_when_smolagents_is_absent():
    """No smolagents => False, and nothing installed."""
    if smolagents_model.available():
        pytest.skip("smolagents is installed here; the absent path cannot be tested")

    assert android_bridge.set_agent(object()) is False
    assert android_bridge.agent_kind() == "none"
    # The model seam must be untouched by a failed install.
    assert android_bridge.get_model() is None


def test_failed_set_agent_does_not_break_the_bridge():
    """A build without smolagents must still answer, honestly."""
    android_bridge.set_agent(object())
    out = android_bridge.handle("what is the weather", False)
    assert out["status"] == Status.UNKNOWN.value
    assert "model" in out["spoken"].lower()


def test_set_agent_does_not_override_an_explicit_model_on_failure():
    p = ScriptedProvider([Proposal(kind="answer", answer="ok")])
    android_bridge.set_model(p)
    android_bridge.set_agent(object())  # fails: no smolagents
    assert android_bridge.get_model() is p
    assert android_bridge.handle("x", False)["spoken"] == "ok"


def test_smolagents_model_never_constructs_a_code_agent():
    """The permanent founder rule, checked at the source level."""
    import ast

    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..", "..", "..", "main", "python", "jumi_runtime", "smolagents_model.py",
    )
    tree = ast.parse(open(path, encoding="utf-8").read())

    constructed: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name):
                constructed.add(fn.id)
            elif isinstance(fn, ast.Attribute):
                constructed.add(fn.attr)

    assert "ToolCallingAgent" in constructed, "the adapter must build a ToolCallingAgent"
    assert "CodeAgent" not in constructed, "CodeAgent must never be constructed"


def test_smolagents_model_imports_without_the_dependency():
    """The module must import on a build where smolagents is absent."""
    assert hasattr(smolagents_model, "SmolagentsModel")
    assert hasattr(smolagents_model, "available")
    assert isinstance(smolagents_model.available(), bool)

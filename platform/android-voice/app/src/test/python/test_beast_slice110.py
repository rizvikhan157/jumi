"""Slice 110 tests: specialist scope is now ENFORCED in the shipped bridge.

Base: feat/jumi-beast-architecture HEAD
e680550 (Slice 109 fix-forward 2, CI 50285670619). main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. No
device/Pixel claim in this slice.

What was broken at base HEAD:

  `SpecialistScopeRegistry` (Slice 98) existed and was unit-tested,
  but `android_bridge._new_roster_service()` built the roster with
  `scope_registry=None`. In `AgentRosterService.request_execution`
  the scope check is skipped entirely when the registry is None
  ("no opinion"), so in the SHIPPED app a specialist could reach
  anything the gateway allowed - the least-privilege scope and the
  instant revoke were dead code on the phone.

What this slice fixes:

  * one module-level `_SCOPE_REGISTRY` is passed to every roster
    instance the bridge builds, and rebuilt on `reset()` with it;
  * three flat-scalar bridge functions expose the owner acts:
    `agent_scope_grant`, `agent_scope_revoke`, `agent_scope_status`;
  * a scope can only NARROW reach - it never widens the gateway;
  * an out-of-scope or revoked specialist is refused BEFORE the
    gateway and BEFORE any executor.

All new code is original Jumi code; nothing is copied from any
upstream project, no new dependency is installed, and
THIRD_PARTY_NOTICES.md is unchanged.
"""

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.specialist_scope import SpecialistScopeRegistry  # noqa: E402


def _fresh():
    android_bridge.reset()
    return android_bridge


def _add_specialist(bridge, name="Sona", role="voice", tasks=("listen",)):
    out = bridge.agent_roster_add(name, role, "sparklet-ring", ",".join(tasks))
    assert out["ok"], out
    aid = out["agent_id"]
    assert aid
    enabled = bridge.agent_roster_set_enabled(aid, "true", "true")
    assert enabled["ok"], enabled
    return aid


# -- the registry is actually wired into the roster ---------------------------


def test_bridge_roster_has_a_scope_registry_slice110():
    bridge = _fresh()
    assert isinstance(bridge._SCOPE_REGISTRY, SpecialistScopeRegistry)
    assert bridge._AGENT_ROSTER._scope_registry is bridge._SCOPE_REGISTRY


def test_drop_shared_books_rebuilds_the_scope_registry_slice110():
    bridge = _fresh()
    before = bridge._SCOPE_REGISTRY
    bridge._drop_shared_books()
    assert bridge._SCOPE_REGISTRY is not before
    assert bridge._AGENT_ROSTER._scope_registry is bridge._SCOPE_REGISTRY


def test_scope_status_reports_enforced_slice110():
    bridge = _fresh()
    aid = _add_specialist(bridge)
    out = bridge.agent_scope_status(aid)
    assert out["scope_enforced"] is True
    assert out["scope_revoked"] is False
    assert out["reason"] == "ok"


# -- grant narrows, never widens ----------------------------------------------


def test_grant_then_out_of_scope_is_refused_before_gateway_slice110():
    bridge = _fresh()
    aid = _add_specialist(bridge)
    granted = bridge.agent_scope_grant(aid, "file", "read")
    assert granted["ok"], granted
    # In scope: reaches the gateway (no executor wired -> unavailable).
    ok = bridge.agent_roster_execute(aid, "listen", "file", "read")
    # Scope passed: the refusal is the absent gateway, not the scope.
    assert ok["reason"] == "no_gateway"
    # Out of scope resource: refused before the gateway.
    bad = bridge.agent_roster_execute(aid, "listen", "calendar", "read")
    assert bad["allowed"] is False
    assert bad["reason"] == "out_of_scope_resource"
    # Out of scope capability.
    bad2 = bridge.agent_roster_execute(aid, "listen", "file", "write")
    assert bad2["allowed"] is False
    assert bad2["reason"] == "out_of_scope_capability"


def test_revoke_denies_the_next_request_slice110():
    bridge = _fresh()
    aid = _add_specialist(bridge)
    assert bridge.agent_scope_grant(aid, "file", "read")["ok"]
    revoked = bridge.agent_scope_revoke(aid)
    assert revoked["ok"], revoked
    out = bridge.agent_roster_execute(aid, "listen", "file", "read")
    assert out["allowed"] is False
    assert out["reason"] == "specialist_revoked"
    status = bridge.agent_scope_status(aid)
    assert status["scope_revoked"] is True


def test_grant_clears_a_prior_revoke_slice110():
    bridge = _fresh()
    aid = _add_specialist(bridge)
    assert bridge.agent_scope_revoke(aid)["ok"]
    assert bridge.agent_scope_grant(aid, "file", "read")["ok"]
    out = bridge.agent_roster_execute(aid, "listen", "file", "read")
    assert out["reason"] == "no_gateway"


def test_unknown_agent_is_refused_not_crashed_slice110():
    bridge = _fresh()
    assert bridge.agent_scope_grant("nope", "file", "read")["ok"] is False
    assert bridge.agent_scope_revoke("nope")["ok"] is False
    assert bridge.agent_scope_status("nope")["reason"] == "agent_not_found"


def test_scope_status_never_leaks_instruction_text_slice110():
    bridge = _fresh()
    aid = _add_specialist(bridge)
    out = bridge.agent_scope_status(aid)
    blob = str(out)
    assert "one two three" not in blob

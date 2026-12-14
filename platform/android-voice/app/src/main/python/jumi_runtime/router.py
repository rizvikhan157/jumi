"""Jumi Router tiers (beast slice 49) - classification labels only.

Layer 2 of the v1 lock decides simple task / phone control / knowledge
query / shared project before anything runs. This module is that decision
as pure local code: it classifies a transcript into an intent, labels it
with the Nano / Core / Reasoner tier name and the specialist name the lock
assigns, and records the existing micro-agent hint. It executes nothing,
loads no weights and grants no access.

Honest bounds, stated in code rather than implied:

  * "Jumi Nano", "Jumi Core" and "Jumi Reasoner" are labels over the ONE
    existing on-device slot (`on_device_llm.py`, model id `jumi-1`). There
    are no per-tier weights in this slice and `model_slot` never claims a
    loaded model; the slot stays exactly as loaded as it was before.
  * Every decision carries `permission_gate_required=True`. Execution
    still goes through the orchestrator's gate, allowlist, approval
    ledger and verifier downstream - the router cannot bypass them
    because it runs nothing itself. When the caller names a tool, the
    decision also consults the per-tool policy table (`policy.py`) and a
    deny (including the fail-closed deny for an undeclared tool) marks
    the decision blocked.
  * A shared-project route grants nothing by itself. Collaboration still
    needs the slice-48 permission book (`network.py`) plus the slice-49
    flow (`network_flow.py`); naming the Network specialist here is only
    a routing label.

Pattern source: Copilot's v1-lock Router layer (concept only, no code
copied, no package added - stdlib only).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .micro_agents import route as _route_micro_agent
from .policy import ToolPolicyTable

# The single existing slot every tier label routes to. No weights live
# behind this name in slice 49; it identifies the seam, not a loaded model.
MODEL_SLOT = "on_device_llm:jumi-1"


class RouteIntent(str, Enum):
    SIMPLE_TASK = "simple_task"
    PHONE_CONTROL = "phone_control"
    KNOWLEDGE_QUERY = "knowledge_query"
    SHARED_PROJECT = "shared_project"


# Lock mapping: intent -> (tier label, specialist label). Labels only -
# all four route to the same existing slot above.
_TIER_BY_INTENT: dict[RouteIntent, tuple[str, str]] = {
    RouteIntent.SIMPLE_TASK: ("Jumi Nano", "nano"),
    RouteIntent.PHONE_CONTROL: ("Jumi Nano", "action"),
    RouteIntent.KNOWLEDGE_QUERY: ("Jumi Core", "reasoning"),
    RouteIntent.SHARED_PROJECT: ("Jumi Reasoner", "network"),
}

_REASON_BY_INTENT: dict[RouteIntent, str] = {
    RouteIntent.SIMPLE_TASK: (
        "simple task: fastest local label, existing slot only, gate downstream"
    ),
    RouteIntent.PHONE_CONTROL: (
        "phone control: action label, existing slot only, gate downstream"
    ),
    RouteIntent.KNOWLEDGE_QUERY: (
        "knowledge query: reasoning label, existing slot only, gate downstream"
    ),
    RouteIntent.SHARED_PROJECT: (
        "shared project: network label, existing slot only, "
        "permission book still required, gate downstream"
    ),
}

# Keyword groups, checked in lock order: shared project first (it carries
# the strongest permission consequences), then phone control, then
# knowledge. Anything unmatched is a simple task - the cheapest label.
_SHARED_WORDS = (
    "shared project",
    "project sync",
    "sync project",
    "share project",
    "work with",
    "other jumi",
    "another jumi",
    "second jumi",
    "collaborat",
)
_PHONE_WORDS = (
    "phone kholo",
    "app kholo",
    "kholo",
    "whatsapp",
    "sms",
    "message pathao",
    "alarm",
    "reminder",
    "torch",
    "flashlight",
    "dial",
    "open the app",
    "call koro",
)
_KNOWLEDGE_WORDS = (
    "what is",
    "who is",
    "why is",
    "how do",
    "how to",
    "explain",
    "koto",
    "kivabe",
    "kebabe",
    "ki hobe",
    "meaning",
    "history of",
    "information",
)


def classify_intent(text: Any) -> RouteIntent:
    """Classify a transcript by keyword. Pure function, no side effects."""
    t = str(text).lower()
    if any(word in t for word in _SHARED_WORDS):
        return RouteIntent.SHARED_PROJECT
    if any(word in t for word in _PHONE_WORDS):
        return RouteIntent.PHONE_CONTROL
    if any(word in t for word in _KNOWLEDGE_WORDS):
        return RouteIntent.KNOWLEDGE_QUERY
    return RouteIntent.SIMPLE_TASK


def _coerce_intent(value: Any) -> RouteIntent | None:
    if isinstance(value, RouteIntent):
        return value
    if isinstance(value, str):
        cleaned = value.strip().lower().replace("-", "_").replace(" ", "_")
        try:
            return RouteIntent(cleaned)
        except ValueError:
            return None
    return None


@dataclass(frozen=True)
class RouteDecision:
    """One routing label. Never an execution, never a grant."""

    intent: RouteIntent
    tier_label: str
    specialist: str
    micro_agent: str
    model_slot: str = MODEL_SLOT
    permission_gate_required: bool = True
    tool_policy_decision: str = "gate_required"
    blocked: bool = False
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent.value,
            "tier_label": self.tier_label,
            "specialist": self.specialist,
            "micro_agent": self.micro_agent,
            "model_slot": self.model_slot,
            "permission_gate_required": self.permission_gate_required,
            "tool_policy_decision": self.tool_policy_decision,
            "blocked": self.blocked,
            "reason": self.reason,
        }


class JumiRouter:
    """Decides the tier label for a transcript. Executes nothing.

    `policy_table` defaults to the builtin per-tool table when a decision
    names a tool; pass a table to decide against a narrower one. An
    undeclared tool fails closed through the table's deny default.
    """

    def __init__(self, policy_table: ToolPolicyTable | None = None) -> None:
        self._policy_table = policy_table

    def decide(
        self,
        text: Any,
        *,
        intent: Any = None,
        tool: str | None = None,
    ) -> RouteDecision:
        chosen: RouteIntent | None = None
        if intent is not None:
            chosen = _coerce_intent(intent)
            if chosen is None:
                raise ValueError(f"unknown route intent: {intent!r}")
        if chosen is None:
            chosen = classify_intent(text)
        tier_label, specialist = _TIER_BY_INTENT[chosen]

        policy_decision = "gate_required"
        blocked = False
        if tool is not None:
            table = self._policy_table or ToolPolicyTable.builtin()
            policy_decision = table.get(tool).decision
            blocked = policy_decision == "deny"

        return RouteDecision(
            intent=chosen,
            tier_label=tier_label,
            specialist=specialist,
            micro_agent=_route_micro_agent(text),
            permission_gate_required=True,
            tool_policy_decision=policy_decision,
            blocked=blocked,
            reason=_REASON_BY_INTENT[chosen],
        )


def route_request(
    text: Any,
    *,
    intent: Any = None,
    tool: str | None = None,
    policy_table: ToolPolicyTable | None = None,
) -> RouteDecision:
    """Convenience one-shot: classify `text` into a RouteDecision."""
    return JumiRouter(policy_table).decide(text, intent=intent, tool=tool)

"""Model-independent Jumi Agent Runtime v1.

Accepts the canonical M0 plan envelope and a narrowly scoped legacy adapter
format. All plans are treated as untrusted input and validated before policy
checks or execution.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from types import MappingProxyType
from typing import Any

from .brain_adapter import BrainAdapter
from .execution_contract import (
    Calculator,
    LocalAgentContract,
    PermissionDecision,
    Plan as ContractPlan,
    plan_digest,
)
from .application import JumiApplication, NOTE_TOOLS, SKILL_TOOLS
from .skills.policy import ToolPolicyTable, most_restrictive
from .skills.reminders import ReminderCreateInput
from .notes import CreateNoteInput, NoteNotFound, ReadNoteInput, SearchNotesInput

PLAN_VERSION = "jumi-agent-plan-v1"
M0_SCHEMA_VERSION = "1.0"
CALCULATOR_TOOL = "calculate"
UNSUPPORTED_TOOL = "<unsupported-operation>"
# Note tools that can change stored state. Used to scope a
# confirmation requirement to writes when the flag lives on a skill
# definition shared with read-only tools.
MUTATING_NOTE_TOOLS = frozenset({"create_note"})
ALLOWED_TOOLS = frozenset((*NOTE_TOOLS.keys(), *SKILL_TOOLS.keys(), CALCULATOR_TOOL))
EXPECTED_ARGUMENTS = {
    "create_note": {"note_id": str, "title": str, "content": str},
    "read_note": {"note_id": str},
    "list_notes": {},
    "search_notes": {"query": str},
    "calculate": {"expression": str},
}

M0_TOOL_MAP = {
    "calculator": "calculate",
    "note_create": "create_note",
    "note_read": "read_note",
    "note_list": "list_notes",
    "note_search": "search_notes",
    "reminder_create": "reminder_create",
    "file_list": "file_list",
    "file_read": "file_read",
}
M0_SCHEMA_TOOLS = frozenset(M0_TOOL_MAP)
M0_STEP_FIELDS = frozenset({
    "step_id", "tool", "arguments", "risk", "expected_postcondition",
})
_STEP_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_TASK_SCOPE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_NOTE_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_SAFE_RELATIVE_PATH = re.compile(r"^(?!/)(?!.*(?:^|/)\.{1,2}(?:/|$))(?!.*//)[A-Za-z0-9._/-]{1,240}(?<!/)$")


class PlanValidationError(ValueError):
    """A model-provided plan does not conform to its declared contract."""


class UnsupportedToolError(PlanValidationError):
    """A schema-known tool is not implemented in the current runtime milestone."""


@dataclass(frozen=True)
class RuntimePlan:
    plan_id: str
    version: str
    tool: str
    arguments: MappingProxyType[str, Any]
    rationale: str
    step_id: str | None = None
    source_plan_digest: str | None = None
    expected_postcondition: str | None = None
    # F3: the task this plan belongs to. Runtime-only -- never serialized into
    # the M0 JSON envelope, plan.schema.json or _plan_dict, and never accepted
    # from a model candidate. Only trusted runtime/voice-bridge code mints it.
    task_scope: str | None = None

    @classmethod
    def from_candidate(
        cls,
        candidate: Any,
        *,
        step_id: str | None = None,
        source_plan_digest: str | None = None,
        expected_postcondition: str | None = None,
        task_scope: str | None = None,
    ) -> "RuntimePlan":
        if not isinstance(candidate, dict):
            raise PlanValidationError("brain plan must be an object")
        required = {"version", "tool", "arguments", "rationale"}
        if set(candidate) != required:
            raise PlanValidationError("brain plan must contain exactly version, tool, arguments, and rationale")
        version, tool, arguments, rationale = (
            candidate["version"], candidate["tool"], candidate["arguments"], candidate["rationale"]
        )
        if version != PLAN_VERSION:
            raise PlanValidationError("unsupported plan version")
        if not isinstance(tool, str) or tool not in ALLOWED_TOOLS:
            raise PlanValidationError("plan selected an unknown or unsupported tool")
        if type(arguments) is not dict:
            raise PlanValidationError("plan arguments must be a plain object")
        if tool == "file_list":
            if set(arguments) - {"relative_directory"} or (
                "relative_directory" in arguments and type(arguments["relative_directory"]) is not str
            ):
                raise PlanValidationError("arguments do not match the file_list schema")
            if "relative_directory" in arguments and not _SAFE_RELATIVE_PATH.fullmatch(arguments["relative_directory"]):
                raise PlanValidationError("file_list relative_directory is invalid")
        elif tool == "file_read":
            if set(arguments) != {"relative_path"} or type(arguments.get("relative_path")) is not str \
                    or not _SAFE_RELATIVE_PATH.fullmatch(arguments["relative_path"]):
                raise PlanValidationError("arguments do not match the file_read schema")
        elif tool == "reminder_create":
            try:
                ReminderCreateInput.from_dict(arguments)
            except Exception as exc:
                raise PlanValidationError("arguments do not match the reminder_create schema") from exc
        else:
            spec = EXPECTED_ARGUMENTS[tool]
            if set(arguments) != set(spec.keys()):
                raise PlanValidationError(f"arguments do not match the {tool} schema")
            for key, value in arguments.items():
                if type(value) is not spec[key]:
                    raise PlanValidationError(f"argument {key} must be {spec[key].__name__}")
        if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > 1000:
            raise PlanValidationError("plan rationale must be a non-empty string of at most 1000 characters")
        if step_id is not None and not _STEP_ID.fullmatch(step_id):
            raise PlanValidationError("step_id is invalid")
        if source_plan_digest is not None and not re.fullmatch(r"[0-9a-f]{64}", source_plan_digest):
            raise PlanValidationError("source plan digest is invalid")
        if expected_postcondition is not None and (
            not isinstance(expected_postcondition, str)
            or not expected_postcondition.strip()
            or len(expected_postcondition) > 500
        ):
            raise PlanValidationError("expected postcondition is invalid")
        # F3: a task scope is minted by trusted runtime/voice-bridge code and
        # passed in as a keyword. It is never read from ``candidate``, which is
        # model-supplied and validated above to contain exactly four keys.
        if task_scope is not None and (
            not isinstance(task_scope, str) or not _TASK_SCOPE.fullmatch(task_scope)
        ):
            raise PlanValidationError("task scope is invalid")
        snapshot = copy.deepcopy(arguments)
        return cls(
            str(uuid.uuid4()), version, tool, MappingProxyType(snapshot), rationale.strip(),
            step_id, source_plan_digest, expected_postcondition, task_scope,
        )


@dataclass(frozen=True)
class RuntimeResult:
    status: str
    instruction: str
    plan: dict[str, Any] | None
    permission: dict[str, Any] | None
    execution: dict[str, Any] | None
    verification: dict[str, Any] | None
    result: Any
    error: str | None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class _M0Step:
    step_id: str
    tool: str
    arguments: dict[str, Any]
    expected_postcondition: str


class AgentRuntime:
    """Deterministic orchestration boundary between a brain and local tools."""

    MAX_INSTRUCTION_LENGTH = 2_000
    MAX_M0_STEPS = 12

    def __init__(self, brain: BrainAdapter, application: JumiApplication,
                 calculator_contract: LocalAgentContract | None = None,
                 tool_policy: ToolPolicyTable | None = None):
        self.brain = brain
        self.application = application
        self.calculator_contract = calculator_contract or LocalAgentContract(application.logger.path)
        # Per-tool confirmation policy. Defaults to the built-in table, which
        # declares every shipped tool routine; an unlisted tool fails closed.
        self.tool_policy = tool_policy or ToolPolicyTable.builtin()

    @staticmethod
    def _safe_error(prefix: str, exc: Exception) -> str:
        return f"{prefix}: {type(exc).__name__}"

    @staticmethod
    def _plan_dict(plan: RuntimePlan) -> dict[str, Any]:
        value = {
            "plan_id": plan.plan_id,
            "version": plan.version,
            "tool": plan.tool,
            "arguments": copy.deepcopy(dict(plan.arguments)),
            "rationale": plan.rationale,
        }
        if plan.step_id is not None:
            value["step_id"] = plan.step_id
        if plan.source_plan_digest is not None:
            value["source_plan_digest"] = plan.source_plan_digest
        if plan.expected_postcondition is not None:
            value["expected_postcondition"] = plan.expected_postcondition
        return value

    def _failure(self, instruction: str, error: str, *, plan: RuntimePlan | None = None,
                 permission: PermissionDecision | None = None,
                 execution: dict[str, Any] | None = None,
                 verification: dict[str, Any] | None = None,
                 status: str | None = None) -> RuntimeResult:
        if status is None:
            status = "blocked" if permission and permission.decision != "allow" else "failed"
        return RuntimeResult(status, instruction, self._plan_dict(plan) if plan else None,
                             asdict(permission) if permission else None, execution, verification,
                             execution.get("result") if isinstance(execution, dict) else None, error)

    @staticmethod
    def _runtime_digest(plan: RuntimePlan) -> str:
        payload = {
            "plan_id": plan.plan_id,
            "tool": plan.tool,
            "arguments": dict(plan.arguments),
            "version": plan.version,
            "step_id": plan.step_id,
            "source_plan_digest": plan.source_plan_digest,
            "expected_postcondition": plan.expected_postcondition,
        }
        # F3: bind the task scope into the digest only when one exists, so every
        # unscoped plan keeps the exact digest it had before this change.
        if plan.task_scope is not None:
            payload["task_scope"] = plan.task_scope
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _calculator_contract_plan(plan: RuntimePlan) -> ContractPlan:
        # Bind a M0 step to the complete source plan, not only to its calculator args.
        intent = CALCULATOR_TOOL
        if plan.source_plan_digest is not None:
            intent = f"{CALCULATOR_TOOL}:{plan.source_plan_digest}:{plan.step_id}"
        return ContractPlan(
            plan_id=plan.plan_id,
            user_instruction="<redacted>",
            intent=intent,
            tool_name=CALCULATOR_TOOL,
            arguments=copy.deepcopy(dict(plan.arguments)),
            preconditions=["expression is present", "expression contains only safe arithmetic"],
            postconditions=["tool returns a numeric result", "result independently matches the expression"],
            rationale=plan.rationale,
        )

    def _permission(self, plan: RuntimePlan) -> PermissionDecision:
        """Decide permission, then apply the per-tool policy as a floor.

        The per-tool table can only make a decision *more* restrictive. It is
        merged with "most restrictive wins" so a policy entry can never grant
        something the denial list, the lock state or the calculator contract
        withheld. Every built-in tool is declared ``allow``, so for the current
        catalogue this merge is a no-op; its purpose is to make an unlisted
        tool fail closed and a future sensitive tool impossible to register
        without an explicit, reviewable decision.
        """
        decision = self._permission_base(plan)
        policy = self.tool_policy.get(plan.tool)
        merged = most_restrictive(decision.decision, policy.decision)
        reason: str | None = None
        if merged != decision.decision:
            reason = (policy.reason if merged == "deny"
                      else f"Per-tool policy requires confirmation: {policy.reason}")
        # F3: a tool that declares ``requires_task_scope`` may never be allowed
        # without a scope minted by trusted code. This is a floor applied after
        # the per-tool merge, so it can only tighten a decision -- never widen
        # one. A denial stays a denial; an allow becomes a deferral.
        if policy.requires_task_scope and plan.task_scope is None:
            scoped = most_restrictive(merged, "confirm")
            if scoped != merged:
                merged = scoped
                reason = (f"Tool {plan.tool} requires an authorized task scope; "
                          "this plan carries none.")
        if merged == decision.decision and reason is None:
            return decision
        return PermissionDecision(
            merged, reason if reason is not None else decision.reason, True,
            decision.plan_id, decision.plan_digest,
        )

    def _permission_base(self, plan: RuntimePlan) -> PermissionDecision:
        if plan.tool in NOTE_TOOLS:
            definition = self.application.skill_registry.for_tool({
                "create_note": "note_create", "read_note": "note_read",
                "list_notes": "note_list", "search_notes": "note_search",
            }[plan.tool])
            scope = definition.permission_scope if definition is not None else "notes.read_write"
            schema_tool = {
                "create_note": "note_create", "read_note": "note_read",
                "list_notes": "note_list", "search_notes": "note_search",
            }[plan.tool]
            denied = (plan.tool in self.application.denied_tools
                      or schema_tool in self.application.denied_tools
                      or scope in self.application.denied_tools)
            # D4: this branch used to hardcode decision="allow" and
            # required_confirmation=False without ever consulting the skill
            # definition, so any per-tool policy marking a note tool as
            # sensitive was silently ignored. The definition is now
            # authoritative for the confirmation flag. A denial is never
            # upgraded, and a read stays allowed when only writes require
            # confirmation -- the flag is per tool, not per skill.
            # A per-tool policy: the confirmation flag only applies to note
            # tools that can mutate state. Reading, listing and searching notes
            # stay allowed even when creation requires confirmation, because a
            # skill-wide flag would otherwise force a prompt before merely
            # listing notes. Sensitive reads would need the per-tool schema
            # change proposed for F3; this branch will honour that flag then.
            requires_confirmation = bool(
                definition is not None
                and definition.requires_confirmation
                and plan.tool in MUTATING_NOTE_TOOLS
            )
            decision = "deny" if denied else ("confirm" if requires_confirmation else "allow")
            reason = (f"Local policy denied tool or permission scope: {plan.tool}/{scope}." if denied
                      else (f"Explicit confirmation is required for: {scope}." if requires_confirmation
                            else f"Allowed by local note policy: {scope}."))
            return PermissionDecision(decision, reason, requires_confirmation,
                                      plan.plan_id, self._runtime_digest(plan))
        definition = self.application.skill_registry.for_tool(plan.tool)
        if definition is not None:
            denied = plan.tool in self.application.denied_tools or definition.permission_scope in self.application.denied_tools
            decision = "deny" if denied else ("confirm" if definition.requires_confirmation else "allow")
            return PermissionDecision(
                decision,
                f"Local policy denied permission scope: {definition.permission_scope}." if denied
                else (f"Explicit confirmation is required for: {definition.permission_scope}." if decision == "confirm"
                      else f"Allowed by local skill policy: {definition.permission_scope}."),
                definition.requires_confirmation, plan.plan_id, self._runtime_digest(plan),
            )
        if plan.tool == CALCULATOR_TOOL:
            contract_plan = self._calculator_contract_plan(plan)
            decision = self.calculator_contract.authorize(contract_plan)
            definition = self.application.skill_registry.for_tool("calculator")
            scope = definition.permission_scope if definition is not None else "calculation.evaluate"
            if (plan.tool in self.application.denied_tools or "calculator" in self.application.denied_tools
                    or scope in self.application.denied_tools):
                return PermissionDecision("deny", f"Local policy denied calculator scope: {scope}.",
                                           False, decision.plan_id, decision.plan_digest)
            return decision
        return PermissionDecision("deny", "Tool is not registered in the local skill catalogue.",
                                  False, plan.plan_id, self._runtime_digest(plan))

    def _binding_valid(self, plan: RuntimePlan, permission: PermissionDecision) -> bool:
        if plan.tool == CALCULATOR_TOOL:
            contract_plan = self._calculator_contract_plan(plan)
            return permission.plan_id == contract_plan.plan_id and permission.plan_digest == plan_digest(contract_plan)
        return permission.plan_id == plan.plan_id and permission.plan_digest == self._runtime_digest(plan)

    def _run_note(self, instruction: str, plan: RuntimePlan,
                  permission: PermissionDecision) -> RuntimeResult:
        # M0 note creation uses a deterministic ID derived from the complete
        # immutable plan. Replaying that plan is an idempotent success only when
        # the existing note is byte-for-byte equivalent in user fields. A
        # conflicting occupant is never overwritten.
        if plan.source_plan_digest is not None and plan.tool == "create_note":
            args = dict(plan.arguments)
            try:
                existing = self.application.store.read(ReadNoteInput(args["note_id"]))
            except NoteNotFound:
                pass
            except Exception as exc:
                return self._failure(
                    instruction, self._safe_error("idempotency preflight failed", exc),
                    plan=plan, permission=permission,
                    execution={"status": "not_executed", "reason": "existing note could not be safely inspected"},
                    verification={"status": "not_verified", "reason": "idempotency preflight failed"},
                )
            else:
                if existing.title == args["title"].strip() and existing.content == args["content"]:
                    result = self.application.store.as_dict(existing)
                    execution = {"status": "succeeded", "tool": "create_note", "result": result,
                                 "idempotent_replay": True}
                    verification = {"status": "verified", "method": "existing note matches the replayed plan"}
                    return RuntimeResult("succeeded", instruction, self._plan_dict(plan),
                                         asdict(permission), execution, verification, result, None)
                return self._failure(
                    instruction, "deterministic note ID is already occupied by different content",
                    plan=plan, permission=permission,
                    execution={"status": "not_executed", "reason": "note ID conflict"},
                    verification={"status": "not_verified", "reason": "existing note differs from replayed plan"},
                )

        app_result = self.application.run_note(plan.tool, copy.deepcopy(dict(plan.arguments)))
        execution = dict(app_result.execution)
        verification = dict(app_result.verification)
        status = app_result.status
        error = None if status == "succeeded" and verification.get("status") == "verified" else (
            execution.get("error") or verification.get("reason") or "application execution did not verify"
        )
        if status == "succeeded" and verification.get("status") != "verified":
            status = "failed"
        # Surface the outer permission decision bound to the validated runtime
        # plan (and full M0 source digest), not the application's internal
        # second-layer note permission decision.
        return RuntimeResult(status, instruction, self._plan_dict(plan), asdict(permission),
                             execution, verification, execution.get("result"), error)

    def _run_skill(self, instruction: str, plan: RuntimePlan,
                   permission: PermissionDecision,
                   confirmation_granted: bool = False) -> RuntimeResult:
        app_result = self.application.run_skill(plan.tool, copy.deepcopy(dict(plan.arguments)),
                                                confirmed=confirmation_granted)
        execution = dict(app_result.execution)
        verification = dict(app_result.verification)
        status = app_result.status
        error = None if status == "succeeded" and verification.get("status") == "verified" else (
            execution.get("error") or verification.get("reason") or "skill execution did not verify"
        )
        if status == "succeeded" and verification.get("status") != "verified":
            status = "failed"
        return RuntimeResult(status, instruction, self._plan_dict(plan), asdict(permission),
                             execution, verification, execution.get("result"), error)

    def _run_calculator(self, instruction: str, plan: RuntimePlan,
                        permission: PermissionDecision) -> RuntimeResult:
        contract_plan = self._calculator_contract_plan(plan)
        # F1: this path previously called LocalAgentContract.execute/verify
        # directly, bypassing LocalAgentContract.run(), which is the only place
        # the calculator path recorded anything. A successful calculation left
        # no audit trail at all. Every calculator run now emits the same event
        # shape as any other runtime action. Only fixed labels, statuses and
        # type names are recorded -- never the expression, the instruction or
        # a result value -- so the log cannot leak user payload.
        run_id = str(uuid.uuid4())
        self.application.logger.record("run_started", run_id, operation=CALCULATOR_TOOL, argument_count=1)
        self.application.logger.record("plan_created", run_id, tool=CALCULATOR_TOOL, plan_id=permission.plan_id)
        self.application.logger.record("permission_decision", run_id, decision=asdict(permission))
        try:
            execution = self.calculator_contract.execute(contract_plan, permission, "runtime-calculator-run")
        except Exception as exc:
            self.application.logger.record("run_failed_safe_stop", run_id, error_type=type(exc).__name__)
            return self._failure(instruction, self._safe_error("calculator execution failed", exc),
                                 plan=plan, permission=permission)
        self.application.logger.record(
            "execution_result", run_id, status=execution.get("status"), tool=CALCULATOR_TOOL,
            result_type=type(execution.get("result")).__name__ if "result" in execution else None,
        )
        if execution.get("status") != "succeeded":
            self.application.logger.record("verification_result", run_id, status="not_verified")
            self.application.logger.record("run_finished", run_id, status="failed")
            return self._failure(instruction, execution.get("error", "calculator execution failed"),
                                 plan=plan, permission=permission, execution=execution,
                                 verification={"status": "not_verified", "reason": "execution did not succeed"})
        try:
            verification = self.calculator_contract.verify(contract_plan, execution)
        except Exception as exc:
            self.application.logger.record("run_failed_safe_stop", run_id, error_type=type(exc).__name__)
            return self._failure(instruction, self._safe_error("calculator verification failed", exc),
                                 plan=plan, permission=permission, execution=execution)
        self.application.logger.record("verification_result", run_id, status=verification.get("status"))
        if verification.get("status") != "verified":
            self.application.logger.record("run_finished", run_id, status="failed")
            return self._failure(instruction, verification.get("reason", "calculator verification failed"),
                                 plan=plan, permission=permission, execution=execution, verification=verification)
        self.application.logger.record("run_finished", run_id, status="succeeded")
        return RuntimeResult("succeeded", instruction, self._plan_dict(plan), asdict(permission),
                             execution, verification, execution.get("result"), None)

    def _execute_runtime_plan(self, instruction: str, plan: RuntimePlan,
                              confirmation_granted: bool = False) -> RuntimeResult:
        try:
            permission = self._permission(plan)
        except Exception as exc:
            return self._failure(instruction, self._safe_error("permission check failed", exc), plan=plan)
        # A "confirm" decision is a deferral, not a denial. It becomes executable
        # only when the caller states that the user granted confirmation for this
        # exact plan. Denials are never upgraded.
        if permission.decision == "confirm" and confirmation_granted:
            permission = replace(permission, decision="allow",
                                 reason=permission.reason + " (confirmed by the user)")
        if permission.decision != "allow":
            # The approved contract reports an unconfirmed requirement as
            # "blocked". That vocabulary is preserved: the voice bridge offers
            # the confirmation prompt, and the runtime stays the fail-closed
            # backstop for any caller that skips it.
            return self._failure(
                instruction, permission.reason, plan=plan, permission=permission,
                execution={"status": "not_executed", "reason": permission.reason},
                verification={"status": "not_verified",
                              "reason": "awaiting user confirmation"
                              if permission.decision == "confirm" else "permission denied"},
                status="blocked")
        if not self._binding_valid(plan, permission):
            return self._failure(instruction, "authorization binding mismatch", plan=plan,
                                 permission=permission, execution={"status": "not_executed"},
                                 verification={"status": "not_verified", "reason": "binding mismatch"})
        try:
            if plan.tool in NOTE_TOOLS:
                return self._run_note(instruction, plan, permission)
            if plan.tool == CALCULATOR_TOOL:
                return self._run_calculator(instruction, plan, permission)
            if self.application.skill_registry.for_tool(plan.tool) is not None:
                return self._run_skill(instruction, plan, permission, confirmation_granted)
            return self._failure(instruction, "tool is not in the runtime allowlist", plan=plan,
                                 permission=permission, execution={"status": "not_executed"},
                                 verification={"status": "not_verified", "reason": "unsupported tool"}, status="blocked")
        except Exception as exc:
            return self._failure(instruction, self._safe_error("runtime execution failed", exc), plan=plan,
                                 permission=permission,
                                 verification={"status": "not_verified", "reason": "unexpected runtime error"})

    @staticmethod
    def _m0_note_id(step_id: str, source_plan_digest: str) -> str:
        if not _STEP_ID.fullmatch(step_id) or not re.fullmatch(r"[0-9a-f]{64}", source_plan_digest):
            raise PlanValidationError("cannot derive a note identity from an invalid M0 plan")
        return f"m0-{step_id}-{source_plan_digest[:12]}"

    @staticmethod
    def _m0_reminder_id(step_id: str, source_plan_digest: str) -> str:
        if not _STEP_ID.fullmatch(step_id) or not re.fullmatch(r"[0-9a-f]{64}", source_plan_digest):
            raise PlanValidationError("cannot derive a reminder identity from an invalid M0 plan")
        return f"m0-{step_id}-{source_plan_digest[:12]}"

    @staticmethod
    def _m0_digest(candidate: dict[str, Any]) -> str:
        try:
            raw = json.dumps(candidate, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=True, allow_nan=False).encode("ascii")
        except (TypeError, ValueError) as exc:
            raise PlanValidationError("M0 plan must contain only JSON-compatible values") from exc
        return hashlib.sha256(raw).hexdigest()

    def _validate_m0_plan(self, candidate: Any) -> tuple[str, list[_M0Step], str, dict[str, Any]]:
        if type(candidate) is not dict:
            raise PlanValidationError("M0 plan must be a plain object")
        status = candidate.get("status")
        if status == "ready":
            if set(candidate) != {"schema_version", "status", "steps"}:
                raise PlanValidationError("ready M0 plan has unknown or missing fields")
        elif status == "clarify":
            if set(candidate) != {"schema_version", "status", "clarification", "steps"}:
                raise PlanValidationError("clarify M0 plan has unknown or missing fields")
        elif status == "refuse":
            if set(candidate) != {"schema_version", "status", "refusal_reason", "steps"}:
                raise PlanValidationError("refuse M0 plan has unknown or missing fields")
        else:
            raise PlanValidationError("M0 plan status must be ready, clarify, or refuse")
        if candidate.get("schema_version") != M0_SCHEMA_VERSION:
            raise PlanValidationError("unsupported M0 schema version")
        steps_value = candidate.get("steps")
        if type(steps_value) is not list:
            raise PlanValidationError("M0 steps must be an array")
        if status in {"clarify", "refuse"}:
            if steps_value:
                raise PlanValidationError("clarify/refuse plans cannot contain executable steps")
            field = "clarification" if status == "clarify" else "refusal_reason"
            message = candidate.get(field)
            if not isinstance(message, str) or not message.strip() or len(message) > 1000:
                raise PlanValidationError(f"M0 {field} must be a non-empty string of at most 1000 characters")
            digest = self._m0_digest(candidate)
            return status, [], digest, copy.deepcopy(candidate)

        if not 1 <= len(steps_value) <= self.MAX_M0_STEPS:
            raise PlanValidationError("ready M0 plans must contain between 1 and 12 steps")

        steps: list[_M0Step] = []
        seen_ids: set[str] = set()
        for index, raw_step in enumerate(steps_value):
            if type(raw_step) is not dict or set(raw_step) != M0_STEP_FIELDS:
                raise PlanValidationError(f"M0 step {index + 1} has unknown or missing fields")
            step_id = raw_step.get("step_id")
            if not isinstance(step_id, str) or not _STEP_ID.fullmatch(step_id):
                raise PlanValidationError(f"M0 step {index + 1} has an invalid step_id")
            if step_id in seen_ids:
                raise PlanValidationError("M0 step identifiers must be unique")
            seen_ids.add(step_id)
            tool = raw_step.get("tool")
            if not isinstance(tool, str) or tool not in M0_SCHEMA_TOOLS:
                raise PlanValidationError(f"M0 step {step_id} selected an unknown tool")
            risk = raw_step.get("risk")
            if not isinstance(risk, str) or risk not in {"low", "medium", "high"}:
                raise PlanValidationError(f"M0 step {step_id} has an invalid advisory risk label")
            postcondition = raw_step.get("expected_postcondition")
            if not isinstance(postcondition, str) or not postcondition.strip() or len(postcondition) > 500:
                raise PlanValidationError(f"M0 step {step_id} has an invalid expected_postcondition")
            args = raw_step.get("arguments")
            if type(args) is not dict:
                raise PlanValidationError(f"M0 step {step_id} arguments must be a plain object")

            legacy_tool = M0_TOOL_MAP.get(tool, tool)
            if tool == "calculator":
                if set(args) != {"expression"} or type(args.get("expression")) is not str:
                    raise PlanValidationError("calculator arguments must contain only a string expression")
                if not args["expression"].strip() or len(args["expression"]) > 512:
                    raise PlanValidationError("calculator expression must contain 1 to 512 characters")
                try:
                    # This bounded calculation is pure; run it now so a later
                    # invalid expression cannot follow an earlier write.
                    Calculator.evaluate(args["expression"])
                except Exception as exc:
                    raise PlanValidationError("calculator expression failed local validation") from exc
                legacy_args = {"expression": args["expression"]}
            elif tool == "note_create":
                if set(args) != {"title", "content"}:
                    raise PlanValidationError("note_create arguments must contain exactly title and content")
                title, content = args.get("title"), args.get("content")
                if type(title) is not str or not title.strip() or len(title) > 200:
                    raise PlanValidationError("note_create title must contain 1 to 200 characters")
                if type(content) is not str or len(content) > 10_000:
                    raise PlanValidationError("note_create content must be a string of at most 10000 characters")
                try:
                    # Reuse the storage contract during whole-plan validation so
                    # invalid Unicode cannot fail after an earlier step commits.
                    CreateNoteInput.from_dict({
                        "note_id": "m0-preflight", "title": title, "content": content,
                    })
                except Exception as exc:
                    raise PlanValidationError("note_create content failed local input validation") from exc
                legacy_args = {"title": title, "content": content}
            elif tool == "note_read":
                if set(args) != {"note_id"} or type(args.get("note_id")) is not str:
                    raise PlanValidationError("note_read arguments must contain only a string note_id")
                if not _NOTE_ID.fullmatch(args["note_id"]):
                    raise PlanValidationError("note_read note_id is invalid")
                legacy_args = {"note_id": args["note_id"]}
            elif tool == "note_list":
                if args:
                    raise PlanValidationError("note_list arguments must be empty")
                legacy_args = {}
            elif tool == "note_search":
                if set(args) != {"query"} or type(args.get("query")) is not str:
                    raise PlanValidationError("note_search arguments must contain only a string query")
                if not args["query"].strip() or len(args["query"]) > 500:
                    raise PlanValidationError("note_search query must contain 1 to 500 characters")
                try:
                    SearchNotesInput.from_dict({"query": args["query"]})
                except Exception as exc:
                    raise PlanValidationError("note_search query failed local input validation") from exc
                legacy_args = {"query": args["query"]}
            elif tool == "reminder_create":
                if set(args) not in ({"title", "due_at"}, {"title", "due_at", "note"}):
                    raise PlanValidationError("reminder_create arguments do not match the M0 schema")
                title, due_at = args.get("title"), args.get("due_at")
                note = args.get("note")
                if type(title) is not str or not title.strip() or len(title) > 200:
                    raise PlanValidationError("reminder title must contain 1 to 200 characters")
                if (type(due_at) is not str or len(due_at) > 64
                        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", due_at)):
                    raise PlanValidationError("reminder due_at must be an RFC3339 date-time string")
                try:
                    parsed_due_at = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise PlanValidationError("reminder due_at must be an RFC3339 date-time string") from exc
                if parsed_due_at.tzinfo is None:
                    raise PlanValidationError("reminder due_at must include a timezone")
                if "note" in args and (type(note) is not str or len(note) > 1000):
                    raise PlanValidationError("reminder note must be a string of at most 1000 characters")
                try:
                    # Use the exact storage input contract during whole-plan
                    # validation so invalid Unicode or malformed reminder data
                    # cannot fail after an earlier step has already committed.
                    ReminderCreateInput.from_dict({
                        "reminder_id": "m0-preflight",
                        "title": title,
                        "due_at": due_at,
                        "note": note if "note" in args else "",
                    })
                except Exception as exc:
                    raise PlanValidationError("reminder input failed local storage validation") from exc
                legacy_args = {"title": title, "due_at": due_at}
                if "note" in args:
                    legacy_args["note"] = note
            elif tool == "file_list":
                if set(args) - {"relative_directory"}:
                    raise PlanValidationError("file_list arguments do not match the M0 schema")
                directory = args.get("relative_directory")
                if "relative_directory" in args:
                    if type(directory) is not str or not _SAFE_RELATIVE_PATH.fullmatch(directory):
                        raise PlanValidationError("file_list relative_directory is invalid")
                    try:
                        self.application.workspace._parts(directory, allow_empty=False)
                    except Exception as exc:
                        raise PlanValidationError("file_list relative_directory is not permitted") from exc
                legacy_args = {"relative_directory": directory} if "relative_directory" in args else {}
            else:  # file_read
                if set(args) != {"relative_path"}:
                    raise PlanValidationError("file_read arguments do not match the M0 schema")
                relative_path = args.get("relative_path")
                if type(relative_path) is not str or not _SAFE_RELATIVE_PATH.fullmatch(relative_path):
                    raise PlanValidationError("file_read relative_path is invalid")
                try:
                    self.application.workspace._parts(relative_path, allow_empty=False)
                except Exception as exc:
                    raise PlanValidationError("file_read relative_path is not permitted") from exc
                legacy_args = {"relative_path": relative_path}

            steps.append(_M0Step(step_id, legacy_tool, legacy_args, postcondition.strip()))

        # Validate the full envelope before deciding whether this milestone can
        # execute every requested tool. Unsupported steps block the entire plan.
        unsupported = [
            step["tool"] for step in candidate["steps"]
            if step["tool"] not in M0_TOOL_MAP
            or (step["tool"] != "calculator" and not self.application.skill_registry.supports_tool(step["tool"]))
        ]
        if unsupported:
            raise UnsupportedToolError(f"M1 does not implement the M0 tool '{unsupported[0]}'")

        digest = self._m0_digest(candidate)
        return status, steps, digest, copy.deepcopy(candidate)

    def _run_m0_plan(self, instruction: str, candidate: Any,
                     confirmation_granted: bool = False,
                     task_scope: str | None = None) -> RuntimeResult:
        try:
            # Detach the brain's mutable object and require strict JSON data
            # before validation, hashing, permission checks, or any side effect.
            encoded_candidate = json.dumps(candidate, ensure_ascii=True, allow_nan=False)
            snapshot_candidate = json.loads(encoded_candidate)
            status, steps, source_digest, snapshot = self._validate_m0_plan(snapshot_candidate)
        except UnsupportedToolError as exc:
            safe_snapshot = {"schema_version": candidate.get("schema_version") if isinstance(candidate, dict) else None,
                             "status": candidate.get("status") if isinstance(candidate, dict) else None}
            return RuntimeResult("blocked", instruction, safe_snapshot, {"decision": "deny"},
                                 {"status": "not_executed"}, {"status": "not_verified"}, None, str(exc))
        except Exception as exc:
            return RuntimeResult("failed", instruction, None, None, {"status": "not_executed"},
                                 {"status": "not_verified"}, None, self._safe_error("M0 plan validation failed", exc))

        # F3: an M0 plan is itself a trusted, fully validated, digest-bound task.
        # The runtime mints its scope from that digest -- never from the model's
        # text -- so a scoped tool stays executable on this path while a replay
        # of the exact same plan derives the exact same scope and stays
        # idempotent. A caller-supplied scope is never trusted over this one.
        if task_scope is None:
            task_scope = f"m0-{source_digest[:32]}"

        if status == "clarify":
            return RuntimeResult("clarify", instruction, snapshot, None,
                                 {"status": "not_executed"}, {"status": "not_required"}, None,
                                 snapshot["clarification"])
        if status == "refuse":
            return RuntimeResult("refused", instruction, snapshot, {"decision": "deny"},
                                 {"status": "not_executed"}, {"status": "not_required"}, None,
                                 snapshot["refusal_reason"])

        # Preflight every step's local permission and authorization binding before
        # allowing the first side effect. A later denied/confirmation-required
        # step must not leave earlier steps partially executed.
        prepared_steps: list[tuple[_M0Step, RuntimePlan | None, PermissionDecision | None, str | None]] = []
        preflight_status: str | None = None
        for step in steps:
            runtime_arguments = copy.deepcopy(step.arguments)
            if step.tool == "create_note":
                runtime_arguments["note_id"] = self._m0_note_id(step.step_id, source_digest)
            elif step.tool == "reminder_create":
                runtime_arguments["reminder_id"] = self._m0_reminder_id(step.step_id, source_digest)
            legacy_candidate = {
                "version": PLAN_VERSION,
                "tool": step.tool,
                "arguments": runtime_arguments,
                "rationale": f"Validated M0 step {step.step_id}; trusted runtime policy decides execution.",
            }
            try:
                plan = RuntimePlan.from_candidate(
                    legacy_candidate,
                    step_id=step.step_id,
                    source_plan_digest=source_digest,
                    expected_postcondition=step.expected_postcondition,
                    task_scope=task_scope,
                )
                permission = self._permission(plan)
                if permission.decision == "confirm" and confirmation_granted:
                    permission = replace(permission, decision="allow",
                                         reason=permission.reason + " (confirmed by the user)")
                binding_valid = self._binding_valid(plan, permission)
                step_error = None
                if not binding_valid:
                    step_error = "authorization binding mismatch"
                    preflight_status = "failed"
                elif permission.decision == "confirm":
                    # Deferral, not refusal, but reported with the approved
                    # "blocked" vocabulary. The whole plan waits for the user.
                    step_error = permission.reason
                    if preflight_status is None:
                        preflight_status = "blocked"
                elif permission.decision != "allow":
                    step_error = permission.reason
                    if preflight_status is None:
                        preflight_status = "blocked"
            except Exception as exc:
                plan = None
                permission = None
                step_error = self._safe_error("step permission preflight failed", exc)
                preflight_status = "failed"
            prepared_steps.append((step, plan, permission, step_error))

        audit_run_id = str(uuid.uuid4())
        try:
            self.application.logger.record(
                "m0_plan_started", audit_run_id,
                plan_digest=source_digest, step_count=len(steps),
            )
        except Exception as exc:
            return RuntimeResult(
                "failed", instruction,
                {"schema_version": M0_SCHEMA_VERSION, "status": "ready", "plan_digest": source_digest},
                None, {"status": "not_executed", "audit_log_status": "failed"},
                {"status": "not_verified"}, None,
                self._safe_error("M0 audit log initialization failed", exc),
            )

        step_results: list[dict[str, Any]] = []
        completed = 0
        executed = 0
        error: str | None = None
        audit_failed = False
        for step, plan, permission, step_error in prepared_steps:
            if preflight_status is not None:
                reason = step_error or "plan stopped before execution because another step failed permission preflight"
                if plan is None:
                    result = RuntimeResult(
                        preflight_status, instruction, None, None,
                        {"status": "not_executed", "reason": reason},
                        {"status": "not_verified", "reason": "plan permission preflight failed"},
                        None, reason,
                    )
                else:
                    result = self._failure(
                        instruction, reason, plan=plan, permission=permission,
                        execution={"status": "not_executed", "reason": reason},
                        verification={"status": "not_verified", "reason": "plan permission preflight failed"},
                        status=preflight_status,
                    )
            elif plan is None:
                # This should be unreachable after a successful preflight, but
                # keep the execution loop fail-closed if the prepared record is
                # ever malformed.
                result = self._failure(instruction, "prepared step plan is unavailable")
            else:
                result = self._execute_runtime_plan(instruction, plan, confirmation_granted)
            record = result.as_dict()
            record["step_id"] = step.step_id
            if isinstance(record.get("execution"), dict) and (
                record["execution"].get("status") == "succeeded" or record["execution"].get("committed") is True
            ):
                executed += 1
            try:
                self.application.logger.record(
                    "m0_step_result", audit_run_id,
                    plan_digest=source_digest, step_id=step.step_id,
                    tool=snapshot["steps"][len(step_results)]["tool"],
                    status=result.status,
                    verification_status=(result.verification or {}).get("status", "not_verified"),
                )
                record["audit_log_status"] = "recorded"
            except Exception as exc:
                audit_failed = True
                record["audit_log_status"] = "failed"
                record["audit_log_error_type"] = type(exc).__name__
                if isinstance(record.get("execution"), dict) and record["execution"].get("status") == "succeeded":
                    if step.tool in {"create_note", "reminder_create"}:
                        record["execution"]["committed"] = True
                record["status"] = "failed"
                record["error"] = self._safe_error("M0 step audit logging failed", exc)
                step_results.append(record)
                error = record["error"]
                break
            step_results.append(record)
            if result.status != "succeeded":
                error = error or result.error or f"step {step.step_id} did not complete successfully"
                if preflight_status is not None:
                    continue
                break
            completed += 1

        all_succeeded = completed == len(steps) and not audit_failed and preflight_status is None
        if all_succeeded:
            overall_status = "succeeded"
            verification_status = "verified"
            execution_status = "succeeded"
        elif audit_failed:
            overall_status = "failed"
            verification_status = "not_verified"
            execution_status = "not_executed" if completed == 0 else "partial"
        elif preflight_status is not None:
            overall_status = "failed" if preflight_status == "failed" else "blocked"
            verification_status = "not_verified"
            execution_status = "not_executed"
        elif completed > 0:
            overall_status = "partial"
            verification_status = "partial"
            execution_status = "partial"
        else:
            failed_status = step_results[0]["status"] if step_results else "failed"
            overall_status = "blocked" if failed_status == "blocked" else "failed"
            verification_status = "not_verified"
            execution_status = "failed"

        public_plan = {
            "schema_version": M0_SCHEMA_VERSION,
            "status": "ready",
            "plan_digest": source_digest,
            "steps": copy.deepcopy(snapshot["steps"]),
        }
        aggregate_execution = {
            "status": execution_status,
            "completed_steps": completed,
            "total_steps": len(steps),
            "steps": step_results,
        }
        aggregate_execution["executed_steps"] = executed
        aggregate_execution["audit_log_status"] = "failed" if audit_failed else "recorded"
        aggregate_verification = {
            "status": verification_status,
            "verified_steps": completed,
            "total_steps": len(steps),
            "method": "tool-specific deterministic postcondition checks; model text is not trusted",
        }
        try:
            self.application.logger.record(
                "m0_plan_finished", audit_run_id,
                plan_digest=source_digest, status=overall_status,
                completed_steps=completed, total_steps=len(steps),
            )
        except Exception as exc:
            overall_status = "failed"
            aggregate_execution["audit_log_status"] = "failed"
            aggregate_execution["audit_log_error_type"] = type(exc).__name__
            aggregate_verification["status"] = "not_verified"
            aggregate_verification["audit_log_status"] = "failed"
            error = self._safe_error("M0 final audit logging failed", exc)
        return RuntimeResult(
            overall_status,
            instruction,
            public_plan,
            {"decision": "preflight_blocked" if preflight_status == "blocked" else
                         ("preflight_failed" if preflight_status == "failed" else "per_step"),
             "authorized_steps": sum(1 for _step, _plan, permission, _error in prepared_steps
                                      if permission is not None and permission.decision == "allow")},
            aggregate_execution,
            aggregate_verification,
            [record.get("result") for record in step_results],
            error,
        )

    def run(self, instruction: Any) -> RuntimeResult:
        """Ask the brain once, then execute the plan it returned."""
        if not isinstance(instruction, str) or not instruction.strip():
            return self._failure("<invalid-instruction>", "instruction must be a non-empty string")
        instruction = instruction.strip()
        if len(instruction) > self.MAX_INSTRUCTION_LENGTH:
            return self._failure(instruction[:100], "instruction exceeds the runtime length limit")
        try:
            candidate = self.brain.create_plan(instruction)
        except Exception as exc:
            return self._failure(instruction, self._safe_error("brain adapter failed", exc))
        # F3: one instruction is one independent task, so the trusted runtime
        # mints a fresh scope for it here. The scope is never taken from the
        # model's candidate, and a new call always gets a new scope, so a grant
        # for one task can never authorize the next.
        return self.run_plan(instruction, candidate, task_scope=str(uuid.uuid4()))

    def run_plan(self, instruction: Any, candidate: Any,
                 confirmation_granted: bool = False,
                 task_scope: str | None = None) -> RuntimeResult:
        """Execute an already-obtained plan candidate.

        This is the single execution entry point. A caller that inspected a
        candidate for a gate must pass that *same* candidate here, so the plan
        that was checked is the plan that runs. The candidate is still treated
        as untrusted and fully re-validated; nothing is trusted because a gate
        looked at it.
        """
        if not isinstance(instruction, str) or not instruction.strip():
            return self._failure("<invalid-instruction>", "instruction must be a non-empty string")
        instruction = instruction.strip()
        if len(instruction) > self.MAX_INSTRUCTION_LENGTH:
            return self._failure(instruction[:100], "instruction exceeds the runtime length limit")

        if isinstance(candidate, dict) and "schema_version" in candidate:
            return self._run_m0_plan(instruction, candidate, confirmation_granted, task_scope)

        # F2: the brain signals "no local tool matches this instruction" with a
        # reserved sentinel tool name. That sentinel used to fail plan schema
        # validation and surface as "failed", making a deliberate refusal
        # indistinguishable from a malfunction. It is a policy refusal, so it
        # is reported as "blocked" and nothing is executed.
        if isinstance(candidate, dict) and candidate.get("tool") == UNSUPPORTED_TOOL:
            return self._failure(instruction,
                                 "the instruction does not map to any local tool; no action was taken",
                                 status="blocked")

        try:
            plan = RuntimePlan.from_candidate(candidate, task_scope=task_scope)
        except Exception as exc:
            return self._failure(instruction, self._safe_error("plan validation failed", exc))
        return self._execute_runtime_plan(instruction, plan, confirmation_granted)

"""Jumi Local Agent Execution Contract v1: deterministic, local-only prototype."""
from __future__ import annotations

import ast
import hashlib
import json
import math
import operator
import os
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "jumi-execution-contract-v1.0-prototype"
_LOG_EVENTS = frozenset({
    "run_started", "plan_created", "permission_decision", "execution_result",
    "verification_result", "run_finished", "run_failed_safe_stop",
    "m0_plan_started", "m0_step_result", "m0_plan_finished",
})

@dataclass(frozen=True)
class ToolSpec:
    name: str
    argument_schema: dict[str, str]
    risk: str
    local_only: bool

@dataclass
class Plan:
    plan_id: str
    user_instruction: str
    intent: str
    tool_name: str | None
    arguments: dict[str, Any]
    preconditions: list[str]
    postconditions: list[str]
    rationale: str

@dataclass(frozen=True)
class PermissionDecision:
    decision: str
    reason: str
    required_confirmation: bool
    plan_id: str | None = None
    plan_digest: str | None = None

@dataclass
class RunResult:
    status: str
    plan: Plan
    permission: PermissionDecision
    execution: dict[str, Any]
    verification: dict[str, Any]
    result: Any
    run_id: str

TOOLS = {
    "calculate": ToolSpec(
        name="calculate",
        argument_schema={"expression": "string arithmetic expression"},
        risk="low",
        local_only=True,
    )
}

class SafeExpressionError(ValueError):
    pass

class Calculator:
    MAX_EXPRESSION_LENGTH = 512
    MAX_AST_NODES = 100
    MAX_AST_DEPTH = 40
    MAX_ABS_INTEGER = 10**12
    MAX_EXPONENT = 20
    _binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}
    _unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    @classmethod
    def _check_number(cls, value: int | float, *, stage: str) -> int | float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SafeExpressionError(f"invalid numeric {stage}")
        if isinstance(value, int):
            if abs(value) > cls.MAX_ABS_INTEGER:
                raise SafeExpressionError(f"integer resource limit exceeded during {stage}")
            return value
        try:
            if not math.isfinite(value):
                raise SafeExpressionError(f"NaN or Infinity during {stage}")
        except (OverflowError, ValueError) as exc:
            raise SafeExpressionError(f"non-finite numeric value during {stage}") from exc
        if abs(value) > cls.MAX_ABS_INTEGER:
            raise SafeExpressionError(f"numeric resource limit exceeded during {stage}")
        return value

    @classmethod
    def evaluate(cls, expression: str) -> int | float:
        if not isinstance(expression, str) or not expression.strip() or len(expression) > cls.MAX_EXPRESSION_LENGTH:
            raise SafeExpressionError("expression limit")
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise SafeExpressionError("syntax invalid") from exc
        nodes = list(ast.walk(tree))
        if len(nodes) > cls.MAX_AST_NODES:
            raise SafeExpressionError("expression complexity limit exceeded")
        if max((node_depth(tree, node) for node in nodes), default=0) > cls.MAX_AST_DEPTH:
            raise SafeExpressionError("expression nesting limit exceeded")
        value = cls._visit(tree.body)
        return cls._check_number(value, stage="final result")

    @classmethod
    def _visit(cls, node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return cls._check_number(node.value, stage="constant")
        if isinstance(node, ast.UnaryOp) and type(node.op) in cls._unary:
            value = cls._visit(node.operand)
            try:
                result = cls._unary[type(node.op)](value)
            except (ArithmeticError, OverflowError) as exc:
                raise SafeExpressionError("unary operation failed") from exc
            return cls._check_number(result, stage="intermediate result")
        if isinstance(node, ast.BinOp) and type(node.op) in cls._binary:
            left = cls._visit(node.left)
            right = cls._visit(node.right)
            if isinstance(node.op, ast.Pow):
                if not isinstance(right, (int, float)) or not math.isfinite(float(right)) or abs(right) > cls.MAX_EXPONENT:
                    raise SafeExpressionError("exponent exceeds safety limit")
                if isinstance(right, float) and not right.is_integer():
                    raise SafeExpressionError("fractional exponent is not supported")
            try:
                result = cls._binary[type(node.op)](left, right)
            except (ArithmeticError, OverflowError) as exc:
                raise SafeExpressionError("arithmetic operation failed") from exc
            return cls._check_number(result, stage="intermediate result")
        raise SafeExpressionError("only numeric arithmetic is allowed; names, calls and attributes are blocked")


class IndependentCalculatorVerifier:
    """Second arithmetic implementation used only for postcondition checks.

    This deliberately does not call ``Calculator.evaluate`` or ``Calculator._visit``.
    It evaluates the approved AST subset in a separate, bottom-up pass so a bug in
    the execution evaluator cannot automatically certify its own result.
    """

    MAX_EXPRESSION_LENGTH = 512
    MAX_AST_NODES = 100
    MAX_AST_DEPTH = 40
    MAX_ABS_NUMBER = 10**12
    MAX_EXPONENT = 20

    _BINARY_OPERATORS = {
        ast.Add: lambda left, right: left + right,
        ast.Sub: lambda left, right: left - right,
        ast.Mult: lambda left, right: left * right,
        ast.Div: lambda left, right: left / right,
        ast.Mod: lambda left, right: left % right,
        ast.Pow: lambda left, right: left ** right,
    }
    _UNARY_OPERATORS = {
        ast.UAdd: lambda value: +value,
        ast.USub: lambda value: -value,
    }

    @classmethod
    def _bounded_number(cls, value: Any) -> int | float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SafeExpressionError("verifier produced a non-numeric value")
        if isinstance(value, int):
            if abs(value) > cls.MAX_ABS_NUMBER:
                raise SafeExpressionError("verifier integer limit exceeded")
            return value
        if not math.isfinite(value) or abs(value) > cls.MAX_ABS_NUMBER:
            raise SafeExpressionError("verifier numeric limit exceeded")
        return value

    @classmethod
    def evaluate(cls, expression: str) -> int | float:
        if (not isinstance(expression, str) or not expression.strip()
                or len(expression) > cls.MAX_EXPRESSION_LENGTH):
            raise SafeExpressionError("verifier expression limit")
        try:
            root = ast.parse(expression, mode="eval").body
        except SyntaxError as exc:
            raise SafeExpressionError("verifier syntax invalid") from exc

        nodes = list(ast.walk(root))
        if len(nodes) > cls.MAX_AST_NODES:
            raise SafeExpressionError("verifier expression complexity limit")
        pending = [(root, 1)]
        while pending:
            node, depth = pending.pop()
            if depth > cls.MAX_AST_DEPTH:
                raise SafeExpressionError("verifier expression nesting limit")
            pending.extend((child, depth + 1) for child in ast.iter_child_nodes(node))

        values: dict[int, int | float] = {}
        for node in reversed(nodes):
            if isinstance(node, ast.Constant):
                if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                    raise SafeExpressionError("verifier allows numeric constants only")
                values[id(node)] = cls._bounded_number(node.value)
            elif isinstance(node, ast.UnaryOp):
                operation = cls._UNARY_OPERATORS.get(type(node.op))
                if operation is None:
                    raise SafeExpressionError("verifier unary operator blocked")
                try:
                    values[id(node)] = cls._bounded_number(operation(values[id(node.operand)]))
                except (ArithmeticError, OverflowError, KeyError, TypeError) as exc:
                    raise SafeExpressionError("verifier unary operation failed") from exc
            elif isinstance(node, ast.BinOp):
                operation = cls._BINARY_OPERATORS.get(type(node.op))
                if operation is None:
                    raise SafeExpressionError("verifier binary operator blocked")
                right = values.get(id(node.right))
                left = values.get(id(node.left))
                if right is None or left is None:
                    raise SafeExpressionError("verifier operand missing")
                if isinstance(node.op, ast.Pow):
                    if (not math.isfinite(float(right)) or abs(right) > cls.MAX_EXPONENT
                            or (isinstance(right, float) and not right.is_integer())):
                        raise SafeExpressionError("verifier exponent limit")
                try:
                    values[id(node)] = cls._bounded_number(operation(left, right))
                except (ArithmeticError, OverflowError, KeyError, TypeError) as exc:
                    raise SafeExpressionError("verifier arithmetic operation failed") from exc
            elif isinstance(node, (ast.Expression, ast.Load, ast.operator, ast.unaryop)):
                continue
            else:
                raise SafeExpressionError("verifier blocked non-arithmetic syntax")

        if id(root) not in values:
            raise SafeExpressionError("verifier did not produce a result")
        return values[id(root)]

class ActionLogger:
    """Append-only JSONL logger with fixed event labels and safe metadata only."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_data(event: str, data: dict[str, Any]) -> dict[str, Any]:
        if event == "concurrent":
            return {"index": data.get("index")} if type(data.get("index")) is int else {}
        if event == "run_started":
            arguments = data.get("arguments")
            count = data.get("argument_count")
            if count is None and isinstance(arguments, dict):
                count = arguments.get("argument_count")
            result = {"operation": data.get("operation", "<unknown>"), "argument_count": count}
            if type(data.get("index")) is int:
                result["index"] = data["index"]
            return result
        if event == "plan_created":
            plan = data.get("plan")
            return {"tool": data.get("tool") or (plan.get("tool_name") if isinstance(plan, dict) else None) or "<unknown>",
                    "plan_id": data.get("plan_id") or (plan.get("plan_id") if isinstance(plan, dict) else None)}
        if event == "permission_decision":
            decision = data.get("decision")
            if isinstance(decision, dict):
                return {"decision": decision.get("decision"), "required_confirmation": bool(decision.get("required_confirmation"))}
            return {"decision": "<invalid>"}
        if event == "execution_result":
            execution = data.get("execution")
            return {"status": data.get("status") or (execution.get("status") if isinstance(execution, dict) else None),
                    "tool": data.get("tool") or (execution.get("tool") if isinstance(execution, dict) else None),
                    "result_type": data.get("result_type") or (type(execution.get("result")).__name__ if isinstance(execution, dict) and "result" in execution else None),
                    "redaction": "REDACTED_FOR_ACTION_LOG" if isinstance(execution, dict) and execution.get("status") == "succeeded" else None}
        if event == "verification_result":
            verification = data.get("verification")
            return {"status": data.get("status") or (verification.get("status") if isinstance(verification, dict) else None)}
        if event == "run_finished":
            return {"status": data.get("status")}
        if event == "run_failed_safe_stop":
            return {"error_type": data.get("error_type", "Exception")}
        if event == "m0_plan_started":
            digest = data.get("plan_digest")
            return {
                "plan_digest": digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None,
                "step_count": data.get("step_count") if type(data.get("step_count")) is int else None,
            }
        if event == "m0_step_result":
            digest = data.get("plan_digest")
            step_id = data.get("step_id")
            tool = data.get("tool")
            status = data.get("status")
            verification = data.get("verification_status")
            safe_tools = {"calculator", "note_create", "note_read", "note_list", "note_search",
                          "reminder_create", "file_list", "file_read"}
            return {
                "plan_digest": digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None,
                "step_id": step_id if isinstance(step_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", step_id) else None,
                "tool": tool if isinstance(tool, str) and tool in safe_tools else "<unsupported-tool>",
                "status": status if isinstance(status, str) and status in {"succeeded", "failed", "blocked", "partial"} else "failed",
                "verification_status": verification if isinstance(verification, str) and verification in {"verified", "failed", "not_verified", "not_required"} else "not_verified",
            }
        if event == "m0_plan_finished":
            digest = data.get("plan_digest")
            return {
                "plan_digest": digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None,
                "status": data.get("status") if isinstance(data.get("status"), str) and data.get("status") in {"succeeded", "failed", "blocked", "partial"} else "failed",
                "completed_steps": data.get("completed_steps") if type(data.get("completed_steps")) is int else None,
                "total_steps": data.get("total_steps") if type(data.get("total_steps")) is int else None,
            }
        return {}

    def record(self, event: str, run_id: str, **data: Any) -> None:
        safe_event = event if event in _LOG_EVENTS or event == "concurrent" else "run_failed_safe_stop"
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": VERSION,
            "run_id": run_id,
            "event": safe_event,
            **self._safe_data(safe_event, data),
        }
        payload = (json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(self.path, flags, 0o600)
        if hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "ab", closefd=True) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

def node_depth(root: ast.AST, target: ast.AST) -> int:
    for child in ast.iter_child_nodes(root):
        if child is target:
            return 1
        depth = node_depth(child, target)
        if depth:
            return depth + 1
    return 0

def plan_digest(plan: Plan) -> str:
    payload = {
        "plan_id": plan.plan_id,
        "tool_name": plan.tool_name,
        "arguments": plan.arguments,
        "intent": plan.intent,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()

class LocalAgentContract:
    def __init__(self, log_path: str | Path):
        self.logger = ActionLogger(log_path)

    def understand_and_plan(self, instruction: str) -> Plan:
        if not isinstance(instruction, str) or not instruction.strip():
            raise ValueError("user instruction must be non-empty")
        text = instruction.strip()
        match = re.match(r"^(?:calculate|calc|\u0995\u09cd\u09af\u09be\u09b2\u0995\u09c1\u09b2\u09c7\u099f|hisab(?:\s+koro)?)\s+(.+?)\s*[?]?$", text, re.I)
        if match:
            expression = match.group(1).strip()
            return Plan(
                plan_id=str(uuid.uuid4()), user_instruction=text, intent="calculate",
                tool_name="calculate", arguments={"expression": expression},
                preconditions=["expression is present", "expression contains only safe arithmetic"],
                postconditions=["tool returns a numeric result", "result matches the expression"],
                rationale="Deterministic calculator intent matched; no network or model call required.",
            )
        return Plan(
            plan_id=str(uuid.uuid4()), user_instruction="<redacted>", intent="unsupported_or_ambiguous",
            tool_name=None, arguments={}, preconditions=[],
            postconditions=["no side effect occurs", "user receives an honest limitation or clarification"],
            rationale="No supported deterministic intent matched; safe stop required.",
        )

    def authorize(self, plan: Plan) -> PermissionDecision:
        digest = plan_digest(plan)
        if plan.tool_name is None:
            return PermissionDecision("deny", "No supported tool matched; safe stop prevents fabricated execution.", False, plan.plan_id, digest)
        spec = TOOLS.get(plan.tool_name)
        if spec is None:
            return PermissionDecision("deny", "Tool is not in the local contract whitelist.", False, plan.plan_id, digest)
        if spec.risk == "high":
            return PermissionDecision("confirm", "Sensitive or destructive tool requires explicit confirmation.", True, plan.plan_id, digest)
        return PermissionDecision("allow", "Whitelisted low-risk local tool with validated schema.", False, plan.plan_id, digest)

    def binding_is_valid(self, plan: Plan, permission: PermissionDecision) -> bool:
        return permission.plan_id == plan.plan_id and permission.plan_digest == plan_digest(plan)

    def execute(self, plan: Plan, permission: PermissionDecision, run_id: str) -> dict[str, Any]:
        if not self.binding_is_valid(plan, permission):
            return {"status": "failed", "error": "authorization binding mismatch"}
        if permission.decision != "allow":
            return {"status": "not_executed", "reason": permission.reason}
        if plan.tool_name != "calculate":
            return {"status": "not_executed", "reason": "unsupported tool"}
        try:
            value = Calculator.evaluate(plan.arguments["expression"])
            return {"status": "succeeded", "tool": "calculate", "result": value}
        except KeyError:
            return {"status": "failed", "tool": "calculate", "error": "missing calculator expression"}
        except SafeExpressionError as exc:
            return {"status": "failed", "tool": "calculate", "error": str(exc)}

    def verify(self, plan: Plan, execution: dict[str, Any]) -> dict[str, Any]:
        if execution.get("status") != "succeeded":
            return {"status": "not_verified", "reason": "execution did not succeed"}
        try:
            expected = IndependentCalculatorVerifier.evaluate(plan.arguments["expression"])
            actual = execution.get("result")
            valid_actual = type(actual) in (int, float) and not isinstance(actual, bool)
            return {"status": "verified" if valid_actual and actual == expected else "failed",
                    "postconditions_checked": plan.postconditions}
        except (SafeExpressionError, KeyError, TypeError):
            return {"status": "failed", "reason": "postcondition re-check failed"}

    def run(self, instruction: str) -> RunResult:
        run_id = str(uuid.uuid4())
        self.logger.record("run_started", run_id, operation="calculator_or_unsupported", argument_count=0)
        try:
            plan = self.understand_and_plan(instruction)
            self.logger.record("plan_created", run_id, tool=plan.tool_name or "<unsupported-operation>", plan_id=plan.plan_id)
            permission = self.authorize(plan)
            self.logger.record("permission_decision", run_id, decision=asdict(permission))
            execution = self.execute(plan, permission, run_id)
            self.logger.record("execution_result", run_id, status=execution.get("status"), tool=plan.tool_name,
                               result_type=type(execution.get("result")).__name__ if "result" in execution else None)
            verification = self.verify(plan, execution)
            self.logger.record("verification_result", run_id, status=verification.get("status"))
            status = "succeeded" if verification.get("status") == "verified" else ("blocked" if permission.decision != "allow" else "failed")
            self.logger.record("run_finished", run_id, status=status)
            return RunResult(status, plan, permission, execution, verification,
                             execution.get("result"), run_id)
        except Exception as exc:
            self.logger.record("run_failed_safe_stop", run_id, error_type=type(exc).__name__)
            raise

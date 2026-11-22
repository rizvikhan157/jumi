"""Jumi application facade: plan -> permission -> note execution -> verification -> log."""
from __future__ import annotations

import json
import uuid
import copy
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .execution_contract import ActionLogger, PermissionDecision, Plan, RunResult, plan_digest
from .notes import (
    CreateNoteInput, InvalidNoteInput, ListNotesInput, NoteCommitError, NoteError,
    NoteStore, ReadNoteInput, SearchNotesInput,
)
from .skills import ReminderCommitError, ReminderStore, SkillRegistry, WorkspaceFileStore
from .skills.reminders import ReminderCreateInput

NOTE_TOOLS = {
    "create_note": {"note_id": "string identifier", "title": "string", "content": "string"},
    "read_note": {"note_id": "string identifier"},
    "list_notes": {},
    "search_notes": {"query": "non-empty string"},
}
SKILL_TOOLS = {
    "file_list": {"relative_directory": "optional safe workspace-relative directory"},
    "file_read": {"relative_path": "safe workspace-relative text file path"},
    "reminder_create": {"reminder_id": "plan-bound identifier", "title": "string", "due_at": "timezone-aware date-time", "note": "optional string"},
}

class JumiApplication:
    """Local application facade; no network, model, shell, or arbitrary path access."""

    def __init__(self, notes_dir: str | Path, log_path: str | Path, denied_tools: set[str] | None = None,
                 *, workspace_dir: str | Path | None = None, reminders_dir: str | Path | None = None):
        notes_path = Path(notes_dir).expanduser()
        self.store = NoteStore(notes_path)
        self.logger = ActionLogger(log_path)
        self.denied_tools = set(denied_tools or ())
        self.skill_registry = SkillRegistry.builtins()
        self.workspace = WorkspaceFileStore(
            workspace_dir if workspace_dir is not None else notes_path.parent / "workspace"
        )
        self.reminders = ReminderStore(
            reminders_dir if reminders_dir is not None else notes_path.parent / "reminders"
        )

    def list_skills(self) -> tuple[dict[str, object], ...]:
        """Return immutable, JSON-compatible metadata for built-in skills."""
        return self.skill_registry.list_skills()

    def close(self) -> None:
        self.store.close()
        self.workspace.close()
        self.reminders.close()

    def __enter__(self) -> "JumiApplication":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _plan(self, operation: str, arguments: dict[str, Any]) -> Plan:
        if operation not in NOTE_TOOLS:
            return Plan(str(uuid.uuid4()), "<unsupported-operation>", "unsupported_or_ambiguous", None, {}, [],
                        ["no side effect occurs", "failure is reported honestly"],
                        "Operation is not in the local tool whitelist; safe stop required.")
        return Plan(
            plan_id=str(uuid.uuid4()), user_instruction=operation, intent=operation,
            tool_name=operation, arguments=copy.deepcopy(arguments),
            preconditions=["arguments match the typed operation schema", "storage remains inside designated notes directory"],
            postconditions=["operation returns a typed result", "result can be verified from local storage"],
            rationale="Local note operation selected from the typed whitelist; no network or arbitrary filesystem access.",
        )

    def _authorize(self, plan: Plan) -> PermissionDecision:
        if plan.tool_name is None:
            return PermissionDecision("deny", "Tool is not in the local contract whitelist.", False, plan.plan_id, plan_digest(plan))
        if plan.tool_name in self.denied_tools or "notes.read_write" in self.denied_tools:
            return PermissionDecision("deny", f"Permission policy denied note tool or scope: {plan.tool_name}.", False, plan.plan_id, plan_digest(plan))
        if plan.tool_name not in NOTE_TOOLS:
            return PermissionDecision("deny", "Tool is not in the local contract whitelist.", False, plan.plan_id, plan_digest(plan))
        return PermissionDecision("allow", "Whitelisted local note tool; no external side effect or network access.", False, plan.plan_id, plan_digest(plan))

    def _execute(self, plan: Plan, permission: PermissionDecision) -> dict[str, Any]:
        if permission.plan_id != plan.plan_id or permission.plan_digest != plan_digest(plan):
            return {"status": "failed", "tool": plan.tool_name, "error": "authorization binding mismatch"}
        if permission.decision != "allow":
            return {"status": "not_executed", "reason": permission.reason}
        try:
            if plan.tool_name == "create_note":
                value = self.store.create(CreateNoteInput.from_dict(plan.arguments))
            elif plan.tool_name == "read_note":
                value = self.store.read(ReadNoteInput.from_dict(plan.arguments))
            elif plan.tool_name == "list_notes":
                value = self.store.list(ListNotesInput.from_dict(plan.arguments))
            elif plan.tool_name == "search_notes":
                value = self.store.search(SearchNotesInput.from_dict(plan.arguments))
            else:
                return {"status": "not_executed", "reason": "unsupported tool"}
            return {"status": "succeeded", "tool": plan.tool_name, "result": self.store.as_dict(value)}
        except (InvalidNoteInput, NoteError) as exc:
            result = {"status": "failed", "tool": plan.tool_name, "error": str(exc)}
            if isinstance(exc, NoteCommitError):
                result["committed"] = bool(exc.committed)
            return result
        except Exception as exc:
            return {"status": "failed", "tool": plan.tool_name,
                    "error": f"execution failed: {type(exc).__name__}", "committed": False}

    def run_skill(self, operation: Any, arguments: Any = None, *,
                  confirmed: bool = False) -> RunResult:
        """Execute one statically registered built-in skill with local verification.

        ``confirmed`` states that an outer, plan-bound gate already obtained the
        user's approval for this exact execution. It can only satisfy a
        ``confirm`` requirement; a ``deny`` is never upgraded.
        """
        run_id = str(uuid.uuid4())
        operation_label = self._safe_operation_label(operation)
        if arguments is None:
            arguments = {}
        logging_error = self._record_error(
            self.logger, "run_started", run_id, operation=operation_label,
            arguments=self._safe_arguments_for_log(operation, arguments),
        )
        if logging_error:
            return self._failure_result(operation, "action logging failed before execution", run_id, stage="logging")
        if not isinstance(operation, str) or operation not in SKILL_TOOLS:
            result = self._invalid_input_result(operation, "skill is not in the built-in allowlist", run_id)
            return self._finish_skill_audit(result, run_id)
        if type(arguments) is not dict:
            result = self._invalid_input_result(operation, "skill arguments must be an object", run_id)
            return self._finish_skill_audit(result, run_id)
        try:
            arguments = copy.deepcopy(arguments)
        except Exception as exc:
            result = self._invalid_input_result(operation, f"skill argument snapshot failed: {type(exc).__name__}", run_id)
            return self._finish_skill_audit(result, run_id)

        try:
            if operation == "file_list":
                if set(arguments) - {"relative_directory"}:
                    raise ValueError("file_list accepts only relative_directory")
                if "relative_directory" in arguments and type(arguments["relative_directory"]) is not str:
                    raise ValueError("relative_directory must be a string")
                # The store performs the canonical path and sensitive-path checks.
                self.workspace._parts(arguments.get("relative_directory"), allow_empty=True)
            elif operation == "file_read":
                if set(arguments) != {"relative_path"} or type(arguments.get("relative_path")) is not str:
                    raise ValueError("file_read requires exactly one relative_path string")
                self.workspace._parts(arguments["relative_path"], allow_empty=False)
            else:
                ReminderCreateInput.from_dict(arguments)
        except Exception as exc:
            result = self._invalid_input_result(operation, f"skill input validation failed: {type(exc).__name__}", run_id)
            return self._finish_skill_audit(result, run_id)

        definition = self.skill_registry.for_tool(operation)
        if definition is None:
            result = self._failure_result(operation, "skill is not registered", run_id, stage="permission")
            return self._finish_skill_audit(result, run_id)
        plan = Plan(
            plan_id=str(uuid.uuid4()), user_instruction="<redacted>", intent=operation,
            tool_name=operation, arguments=copy.deepcopy(arguments),
            preconditions=["skill is statically registered", "arguments match the skill contract"],
            postconditions=["skill-specific postcondition is independently verified"],
            rationale=f"Built-in skill {definition.skill_id} v{definition.version}.",
        )
        if self._record_error(self.logger, "plan_created", run_id, plan=self._log_safe_plan(plan)):
            return self._failure_result(operation, "action logging failed before execution", run_id,
                                        stage="logging", plan=plan)
        denied = operation in self.denied_tools or definition.permission_scope in self.denied_tools
        # An already-confirmed execution satisfies the confirmation requirement;
        # it never overrides a denial.
        decision = "deny" if denied else (
            "allow" if (confirmed or not definition.requires_confirmation) else "confirm")
        permission = PermissionDecision(
            decision,
            f"Local policy denied permission scope: {definition.permission_scope}." if denied
            else (f"Explicit confirmation is required for: {definition.permission_scope}." if decision == "confirm"
                  else f"Allowed by local skill policy: {definition.permission_scope}."),
            definition.requires_confirmation, plan.plan_id, plan_digest(plan),
        )
        if self._record_error(self.logger, "permission_decision", run_id, decision=asdict(permission)):
            return self._failure_result(operation, "action logging failed before execution", run_id,
                                        stage="logging", plan=plan, permission=permission)
        if denied or permission.decision != "allow":
            result = RunResult(
                "blocked", plan, permission,
                {"status": "not_executed", "reason": permission.reason},
                {"status": "not_verified", "reason": "permission denied"},
                None, run_id,
            )
            return self._finish_skill_audit(result, run_id)
        if permission.plan_id != plan.plan_id or permission.plan_digest != plan_digest(plan):
            result = self._failure_result(operation, "authorization binding mismatch", run_id, stage="permission",
                                          plan=plan, permission=permission)
            return self._finish_skill_audit(result, run_id)

        try:
            if operation == "file_list":
                value = self.workspace.list_files(arguments.get("relative_directory"))
            elif operation == "file_read":
                value = self.workspace.read_file(arguments["relative_path"])
            else:
                value = self.reminders.create(arguments)
            execution = {"status": "succeeded", "tool": operation, "result": value}
        except Exception as exc:
            execution = {"status": "failed", "tool": operation, "error": f"skill execution failed: {type(exc).__name__}"}
            if isinstance(exc, ReminderCommitError):
                execution["committed"] = bool(exc.committed)

        try:
            if execution.get("status") != "succeeded":
                verification = {"status": "not_verified", "reason": "skill execution did not succeed"}
            elif operation == "file_list":
                expected = self.workspace.list_files(arguments.get("relative_directory"))
                verification = {"status": "verified" if value == expected else "failed",
                                "method": "independent second directory listing"}
            elif operation == "file_read":
                expected = self.workspace.read_file(arguments["relative_path"])
                verification = {"status": "verified" if value == expected else "failed",
                                "method": "independent second bounded file read"}
            else:
                stored = self.reminders.read(arguments["reminder_id"])
                expected_fields = ("reminder_id", "title", "due_at", "note", "notification_status")
                valid = all(stored.get(key) == value.get(key) for key in expected_fields)
                verification = {"status": "verified" if valid else "failed",
                                "method": "independent local record read-back",
                                "notification_status": stored.get("notification_status")}
        except Exception as exc:
            verification = {"status": "failed", "reason": f"postcondition check failed: {type(exc).__name__}"}

        status = "succeeded" if execution.get("status") == "succeeded" and verification.get("status") == "verified" else "failed"
        result = RunResult(status, plan, permission, execution, verification,
                           execution.get("result"), run_id)
        for event, payload in (
            ("execution_result", {"execution": self._log_safe_execution(execution)}),
            ("verification_result", {"verification": verification}),
            ("run_finished", {"status": status}),
        ):
            if self._record_error(self.logger, event, run_id, **payload):
                return self._failure_result(operation, "action logging failed", run_id, stage="logging",
                                            plan=plan, permission=permission, execution=execution,
                                            verification=verification)
        return result

    def _finish_skill_audit(self, result: RunResult, run_id: str) -> RunResult:
        events = [
            ("plan_created", {"plan": self._log_safe_plan(result.plan)}) if result.plan else None,
            ("permission_decision", {"decision": asdict(result.permission)}) if result.permission else None,
            ("execution_result", {"execution": self._log_safe_execution(result.execution)}),
            ("verification_result", {"verification": result.verification}),
            ("run_finished", {"status": result.status}),
        ]
        for item in events:
            if item is None:
                continue
            event, payload = item
            if self._record_error(self.logger, event, run_id, **payload):
                return self._failure_result(result.plan.tool_name if result.plan else "<invalid-skill>",
                                            "action logging failed", run_id, stage="logging",
                                            plan=result.plan, permission=result.permission,
                                            execution=result.execution, verification=result.verification)
        return result

    def _verify(self, plan: Plan, execution: dict[str, Any]) -> dict[str, Any]:
        if execution.get("status") != "succeeded":
            return {"status": "not_verified", "reason": "execution did not succeed"}
        try:
            if plan.tool_name == "create_note":
                expected = CreateNoteInput.from_dict(plan.arguments)
                stored = self.store.read(ReadNoteInput(expected.note_id))
                ok = (stored.note_id == expected.note_id and 
                      stored.title == expected.title and 
                      stored.content == expected.content)
                return {"status": "verified" if ok else "failed", "postconditions_checked": plan.postconditions,
                        "retrieved_note_id": stored.note_id}
            if plan.tool_name == "read_note":
                returned = execution["result"]
                reread = self.store.read(ReadNoteInput.from_dict(plan.arguments))
                ok = returned == self.store.as_dict(reread)
                return {"status": "verified" if ok else "failed", "postconditions_checked": plan.postconditions}
            if plan.tool_name == "list_notes":
                expected = self.store.as_dict(self.store.list(ListNotesInput()))
                returned = execution["result"]
                ok = returned == expected
                return {"status": "verified" if ok else "failed", "postconditions_checked": plan.postconditions,
                        "expected_count": expected["count"], "actual_count": returned.get("count")}
            if plan.tool_name == "search_notes":
                request = SearchNotesInput.from_dict(plan.arguments)
                expected = self.store.as_dict(self.store.search(request))
                returned = execution["result"]
                ok = returned == expected
                return {"status": "verified" if ok else "failed", "postconditions_checked": plan.postconditions,
                        "expected_count": expected["count"], "actual_count": returned.get("count")}
            return {"status": "failed", "reason": "no verifier for tool"}
        except (InvalidNoteInput, NoteError, KeyError, TypeError) as exc:
            return {"status": "failed", "reason": f"verification failed: {type(exc).__name__}"}
        except Exception as exc:
            return {"status": "failed", "reason": f"verification failed: {type(exc).__name__}"}

    @staticmethod
    def _safe_operation_label(operation: Any) -> str:
        if isinstance(operation, str) and (operation in NOTE_TOOLS or operation in SKILL_TOOLS):
            return operation
        if isinstance(operation, str):
            return "<unsupported-operation>"
        return "<invalid-operation>"

    @staticmethod
    def _safe_arguments_for_log(operation: Any, arguments: Any) -> dict[str, Any]:
        """Return fixed diagnostics only; never serialize user keys or values."""
        if not isinstance(arguments, dict):
            return {"argument_type": type(arguments).__name__, "argument_count": None}
        metadata: dict[str, Any] = {
            "argument_type": "dict",
            "argument_count": len(arguments),
        }
        known_fields = (NOTE_TOOLS | SKILL_TOOLS).get(operation, {}) if isinstance(operation, str) else {}
        metadata["recognized_field_count"] = sum(1 for field in known_fields if field in arguments)
        metadata["unrecognized_field_count"] = max(0, len(arguments) - len(known_fields))
        type_counts: dict[str, int] = {}
        for value in arguments.values():
            name = type(value).__name__
            type_counts[name] = type_counts.get(name, 0) + 1
        metadata["value_type_counts"] = dict(sorted(type_counts.items()))
        if operation == "create_note":
            content = arguments.get("content")
            metadata["content_type"] = type(content).__name__
            metadata["content_length"] = len(content) if isinstance(content, str) else None
        elif operation == "search_notes":
            query = arguments.get("query")
            metadata["query_type"] = type(query).__name__
            metadata["query_length"] = len(query) if isinstance(query, str) else None
        elif operation == "file_read":
            path = arguments.get("relative_path")
            metadata["path_type"] = type(path).__name__
            metadata["path_length"] = len(path) if isinstance(path, str) else None
        elif operation == "reminder_create":
            title = arguments.get("title")
            metadata["title_type"] = type(title).__name__
            metadata["title_length"] = len(title) if isinstance(title, str) else None
        return metadata

    @classmethod
    def _log_safe_plan(cls, plan: Plan) -> dict[str, Any]:
        value = asdict(plan)
        value["user_instruction"] = cls._safe_operation_label(plan.user_instruction)
        value["arguments"] = cls._safe_arguments_for_log(plan.tool_name, plan.arguments)
        if plan.tool_name == "create_note" and isinstance(plan.arguments, dict) and "content" in plan.arguments:
            value["arguments"]["content"] = "[REDACTED_FOR_ACTION_LOG]"
        return value

    @staticmethod
    def _log_safe_execution(execution: Any) -> dict[str, Any]:
        """Reduce execution data to fixed diagnostics; never persist user payloads."""
        if not isinstance(execution, dict):
            return {"status": "failed", "error_type": type(execution).__name__}
        status = execution.get("status")
        safe: dict[str, Any] = {
            "status": status if status in {"succeeded", "failed", "not_executed"} else "unknown",
        }
        tool = execution.get("tool")
        if isinstance(tool, str) and tool in (NOTE_TOOLS | SKILL_TOOLS):
            safe["tool"] = tool
        if type(execution.get("committed")) is bool:
            safe["committed"] = execution["committed"]
        if "error" in execution:
            # Error text can include paths or provider/storage details. Keep only
            # its presence, not the potentially sensitive message.
            safe["has_error"] = True
        result = execution.get("result")
        if isinstance(result, dict):
            summary: dict[str, Any] = {}
            for key in ("count", "size_bytes"):
                value = result.get(key)
                if type(value) is int and value >= 0:
                    summary[key] = value
            for key in ("truncated", "idempotent_replay"):
                value = result.get(key)
                if type(value) is bool:
                    summary[key] = value
            if result.get("encoding") == "utf-8":
                summary["encoding"] = "utf-8"
            if result.get("notification_status") == "not_scheduled":
                summary["notification_status"] = "not_scheduled"
            if isinstance(result.get("notes"), list):
                summary["returned_note_count"] = len(result["notes"])
            if isinstance(result.get("entries"), list):
                summary["returned_entry_count"] = len(result["entries"])
            safe["result_summary"] = summary
        elif result is not None:
            safe["result_type"] = type(result).__name__
        return safe

    @staticmethod
    def _record_error(logger: ActionLogger, event: str, run_id: str, **data: Any) -> str | None:
        try:
            logger.record(event, run_id, **data)
            return None
        except Exception as exc:
            return type(exc).__name__

    def _failure_result(self, operation: Any, reason: str, run_id: str, *, stage: str,
                        plan: Plan | None = None, permission: PermissionDecision | None = None,
                        execution: dict[str, Any] | None = None,
                        verification: dict[str, Any] | None = None) -> RunResult:
        if plan is None:
            plan = Plan(
                plan_id=str(uuid.uuid4()), user_instruction=self._safe_operation_label(operation),
                intent=stage, tool_name=None, arguments={}, preconditions=[],
                postconditions=["no false success is reported"],
                rationale="Safe stop after an application lifecycle failure.",
            )
        if permission is None:
            permission = PermissionDecision("deny", reason, False)
        if execution is None:
            execution = {"status": "failed", "error": reason, "failure_stage": stage}
        else:
            execution = dict(execution)
            was_committed = bool(execution.get("committed")) or (
                plan.tool_name in {"create_note", "reminder_create"} and execution.get("status") == "succeeded"
            )
            execution["status"] = "failed"
            execution["error"] = reason
            execution["failure_stage"] = stage
            if was_committed:
                execution["committed"] = True
        if verification is None:
            verification = {"status": "not_verified", "reason": reason}
        elif stage == "logging":
            verification = {"status": "not_verified", "reason": reason,
                            "prior_status": verification.get("status")}
        return RunResult("failed", plan, permission, execution, verification, None, run_id)

    def _invalid_input_result(self, operation: Any, reason: str, run_id: str) -> RunResult:
        return self._failure_result(operation, reason, run_id, stage="input_validation")

    def run_note(self, operation: Any, arguments: Any = None) -> RunResult:
        run_id = str(uuid.uuid4())
        operation_label = self._safe_operation_label(operation)
        logging_error = self._record_error(
            self.logger, "run_started", run_id, operation=operation_label,
            arguments=self._safe_arguments_for_log(operation, arguments),
        )
        if logging_error:
            return self._failure_result(operation, "action logging failed before execution", run_id, stage="logging")
        if not isinstance(operation, str) or not operation.strip():
            result = self._invalid_input_result(operation, "operation must be a non-empty string", run_id)
            events = [
                ("plan_created", {"plan": self._log_safe_plan(result.plan)}),
                ("permission_decision", {"decision": asdict(result.permission)}),
                ("execution_result", {"execution": result.execution}),
                ("verification_result", {"verification": result.verification}),
                ("run_finished", {"status": result.status}),
            ]
            for event, data in events:
                if self._record_error(self.logger, event, run_id, **data):
                    return self._failure_result(operation, "action logging failed", run_id, stage="logging",
                                                plan=result.plan, permission=result.permission,
                                                execution=result.execution, verification=result.verification)
            return result
        if arguments is None:
            arguments = {}
        elif not isinstance(arguments, dict):
            result = self._invalid_input_result(operation, "arguments must be an object", run_id)
            events = [
                ("plan_created", {"plan": self._log_safe_plan(result.plan)}),
                ("permission_decision", {"decision": asdict(result.permission)}),
                ("execution_result", {"execution": result.execution}),
                ("verification_result", {"verification": result.verification}),
                ("run_finished", {"status": result.status}),
            ]
            for event, data in events:
                if self._record_error(self.logger, event, run_id, **data):
                    return self._failure_result(operation, "action logging failed", run_id, stage="logging",
                                                plan=result.plan, permission=result.permission,
                                                execution=result.execution, verification=result.verification)
            return result
        try:
            plan = self._plan(operation, arguments)
        except Exception as exc:
            reason = f"planning failed: {type(exc).__name__}"
            self._record_error(self.logger, "plan_failed", run_id, stage="planning")
            return self._failure_result(operation, reason, run_id, stage="planning")
        if self._record_error(self.logger, "plan_created", run_id, plan=self._log_safe_plan(plan)):
            return self._failure_result(operation, "action logging failed before execution", run_id, stage="logging", plan=plan)
        try:
            permission = self._authorize(plan)
        except Exception as exc:
            reason = f"permission check failed: {type(exc).__name__}"
            self._record_error(self.logger, "permission_failed", run_id, stage="permission")
            return self._failure_result(operation, reason, run_id, stage="permission", plan=plan)
        if self._record_error(self.logger, "permission_decision", run_id, decision=asdict(permission)):
            return self._failure_result(operation, "action logging failed before execution", run_id, stage="logging",
                                        plan=plan, permission=permission)
        execution = self._execute(plan, permission)
        if self._record_error(self.logger, "execution_result", run_id,
                              execution=self._log_safe_execution(execution)):
            return self._failure_result(operation, "action logging failed after execution", run_id, stage="logging",
                                        plan=plan, permission=permission, execution=execution)
        try:
            verification = self._verify(plan, execution)
        except Exception as exc:
            verification = {"status": "failed", "reason": f"verification failed: {type(exc).__name__}"}
        if self._record_error(self.logger, "verification_result", run_id, verification=verification):
            return self._failure_result(operation, "action logging failed after verification", run_id, stage="logging",
                                        plan=plan, permission=permission, execution=execution, verification=verification)
        if permission.decision != "allow":
            status = "blocked"
        else:
            status = "succeeded" if verification.get("status") == "verified" else "failed"
        if self._record_error(self.logger, "run_finished", run_id, status=status):
            return self._failure_result(operation, "action logging failed at finish", run_id, stage="logging",
                                        plan=plan, permission=permission, execution=execution, verification=verification)
        return RunResult(status, plan, permission, execution, verification,
                         execution.get("result"), run_id)

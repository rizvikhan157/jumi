from __future__ import annotations

import json
import math
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import Mock

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.openai_compatible_brain import (
    BrainAdapterError,
    OpenAICompatibleBrainAdapter,
    PLAN_SCHEMA,
    PROVIDER_PLAN_SCHEMA,
)


def ready_plan(tool="calculator", arguments=None):
    if arguments is None:
        arguments = {"expression": "4 + 5"}
    return {
        "schema_version": "1.0", "status": "ready", "clarification": None,
        "refusal_reason": None,
        "steps": [{
            "step_id": "s1", "tool": tool, "arguments": arguments,
            "risk": "low", "expected_postcondition": "The requested local action is verified.",
        }],
    }


def provider_envelope(candidate, *, finish_reason="stop", extra_message=None):
    message = {"content": json.dumps(candidate, ensure_ascii=False, separators=(",", ":"))}
    if extra_message:
        message.update(extra_message)
    return json.dumps({"choices": [{"finish_reason": finish_reason, "message": message}]}).encode("utf-8")


class FakeTransport:
    def __init__(self, status=200, body=None, error=None):
        self.status = status
        self.body = body if body is not None else provider_envelope(ready_plan())
        self.error = error
        self.calls = []

    def __call__(self, url, headers, body, timeout_seconds, max_response_bytes):
        self.calls.append((url, dict(headers), body, timeout_seconds, max_response_bytes))
        if self.error:
            raise self.error
        return self.status, {"Content-Type": "application/json"}, self.body


class OpenAICompatibleBrainAdapterTests(unittest.TestCase):
    def adapter(self, transport=None, **kwargs):
        options = {
            "endpoint_url": "https://api.example.invalid/v1/chat/completions",
            "model": "fixture-model", "api_key": "super-secret-token",
            "transport": transport or FakeTransport(),
        }
        options.update(kwargs)
        return OpenAICompatibleBrainAdapter(**options)

    def test_success_returns_canonical_m0_plan(self):
        adapter = self.adapter()
        result = adapter.create_plan("৪ + ৫ কত?")
        self.assertEqual(result["schema_version"], "1.0")
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["steps"][0]["arguments"], {"expression": "4 + 5"})
        self.assertNotIn("clarification", result)
        self.assertNotIn("refusal_reason", result)

    def test_request_uses_strict_provider_schema_and_no_tool_calls(self):
        transport = FakeTransport()
        self.adapter(transport=transport).create_plan("calculate 4 + 5")
        url, headers, raw_body, timeout, max_bytes = transport.calls[0]
        body = json.loads(raw_body.decode("utf-8"))
        self.assertEqual(url, "https://api.example.invalid/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer super-secret-token")
        self.assertEqual(body["response_format"]["type"], "json_schema")
        schema = body["response_format"]["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["schema"], PROVIDER_PLAN_SCHEMA)
        self.assertNotIn("tools", body)
        self.assertFalse(body["stream"])
        self.assertEqual(timeout, 30.0)
        self.assertEqual(max_bytes, 2 * 1024 * 1024)
        self.assertIn("Bangla, Banglish, or English", body["messages"][0]["content"])

    def test_json_object_compatibility_mode_still_uses_runtime_canonical_shape(self):
        transport = FakeTransport()
        adapter = self.adapter(transport=transport, response_format="json_object")
        result = adapter.create_plan("list my notes")
        body = json.loads(transport.calls[0][2].decode("utf-8"))
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertIn("Canonical plan schema", body["messages"][0]["content"])
        self.assertEqual(result["status"], "ready")

    def test_provider_tool_set_matches_canonical_m0_tool_set(self):
        canonical_variants = PLAN_SCHEMA["$defs"]["step"]["oneOf"]
        canonical_tools = {
            variant["allOf"][1]["properties"]["tool"]["const"]
            for variant in canonical_variants
        }
        provider_variants = PROVIDER_PLAN_SCHEMA["properties"]["steps"]["items"]["anyOf"]
        provider_tools = {
            variant["properties"]["tool"]["enum"][0]
            for variant in provider_variants
        }
        self.assertEqual(provider_tools, canonical_tools)

    def test_provider_schema_exposes_only_the_m3_allowlisted_tool_shapes(self):
        variants = PROVIDER_PLAN_SCHEMA["properties"]["steps"]["items"]["anyOf"]
        tools = {}
        for variant in variants:
            properties = variant["properties"]
            tool = properties["tool"]["enum"][0]
            tools[tool] = properties["arguments"]
        self.assertEqual(set(tools), {
            "calculator", "note_create", "note_read", "note_list", "note_search",
            "file_list", "file_read", "reminder_create",
        })
        self.assertIn({"type": "null"}, tools["file_list"]["properties"]["relative_directory"]["anyOf"])
        self.assertIn({"type": "null"}, tools["reminder_create"]["properties"]["note"]["anyOf"])
        prompt = self.adapter()._request_body("test").decode("utf-8")
        self.assertIn("does not schedule an OS notification", prompt)
        self.assertIn("untrusted data", prompt)

    def test_provider_optional_argument_sentinels_normalize_to_canonical_m0(self):
        candidate = ready_plan("file_list", {"relative_directory": None})
        candidate["steps"][0]["tool"] = "file_list"
        normalized = self.adapter(transport=FakeTransport(body=provider_envelope(candidate))).create_plan("list files")
        self.assertEqual(normalized["steps"][0]["arguments"], {})
        reminder = ready_plan("reminder_create", {
            "title": "Study", "due_at": "2026-11-17T19:00:00+06:00", "note": None,
        })
        reminder["steps"][0]["tool"] = "reminder_create"
        normalized_reminder = self.adapter(
            transport=FakeTransport(body=provider_envelope(reminder))
        ).create_plan("remind me to study")
        self.assertEqual(normalized_reminder["steps"][0]["arguments"], {
            "title": "Study", "due_at": "2026-11-17T19:00:00+06:00",
        })

    def test_m3_file_skill_runs_through_provider_adapter_to_runtime(self):
        candidate = ready_plan("file_list", {"relative_directory": None})
        candidate["steps"][0]["tool"] = "file_list"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            (workspace / "hello.txt").write_text("hello", encoding="utf-8")
            app = JumiApplication(root / "notes", root / "audit.jsonl", workspace_dir=workspace,
                                  reminders_dir=root / "reminders")
            adapter = self.adapter(transport=FakeTransport(body=provider_envelope(candidate)))
            result = AgentRuntime(adapter, app).run("list my workspace files")
            self.assertEqual(result.status, "succeeded")
            self.assertIn("hello.txt", {item["name"] for item in result.result[0]["entries"]})
            app.close()

    def test_provider_file_traversal_candidate_is_blocked_before_any_side_effect(self):
        candidate = ready_plan("file_read", {"relative_path": "../outside.txt"})
        candidate["steps"][0]["tool"] = "file_read"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            outside = root / "outside.txt"
            outside.write_text("never expose", encoding="utf-8")
            app = JumiApplication(root / "notes", root / "audit.jsonl", workspace_dir=workspace,
                                  reminders_dir=root / "reminders")
            adapter = self.adapter(transport=FakeTransport(body=provider_envelope(candidate)))
            result = AgentRuntime(adapter, app).run("read the parent file")
            self.assertEqual(result.status, "failed")
            self.assertEqual(result.execution["status"], "not_executed")
            self.assertEqual(outside.read_text(encoding="utf-8"), "never expose")
            self.assertEqual(len(adapter._transport.calls), 1)
            app.close()

    def test_m3_reminder_skill_runs_through_provider_adapter_and_never_claims_notification(self):
        candidate = ready_plan("reminder_create", {
            "title": "Study", "due_at": "2026-11-17T19:00:00+06:00", "note": None,
        })
        candidate["steps"][0]["tool"] = "reminder_create"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = JumiApplication(root / "notes", root / "audit.jsonl", workspace_dir=root / "workspace",
                                  reminders_dir=root / "reminders")
            adapter = self.adapter(transport=FakeTransport(body=provider_envelope(candidate)))
            # reminder_create is approval-gated by the approved permission
            # policy. The candidate is obtained from the provider adapter
            # first, so the full provider -> brain -> runtime path is still
            # exercised; only the user's approval is supplied explicitly.
            planned = adapter.create_plan("remind me to study tomorrow")
            result = AgentRuntime(adapter, app).run_plan(
                "remind me to study tomorrow", planned, confirmation_granted=True)
            self.assertEqual(result.status, "succeeded")
            self.assertEqual(result.result[0]["notification_status"], "not_scheduled")
            app.close()

    def test_api_key_is_optional_for_local_openai_compatible_servers(self):
        transport = FakeTransport()
        self.adapter(transport=transport, api_key=None).create_plan("calculate 4 + 5")
        self.assertNotIn("Authorization", transport.calls[0][1])

    def test_timeout_must_be_finite_positive_and_at_most_sixty_seconds(self):
        for value in (0, -1, 60.1, float("inf"), float("nan"), True, "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.adapter(timeout_seconds=value)
        self.assertEqual(self.adapter(timeout_seconds=60).timeout_seconds, 60.0)

    def test_endpoint_rejects_insecure_remote_http(self):
        with self.assertRaisesRegex(ValueError, "localhost"):
            self.adapter(endpoint_url="http://remote.example/v1/chat/completions")

    def test_endpoint_rejects_control_characters_and_invalid_port(self):
        for endpoint in (
            "https://example.com/v1/chat/completions\n",
            "https://example.com:99999/v1/chat/completions",
        ):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                self.adapter(endpoint_url=endpoint)

    def test_insecure_localhost_flag_must_be_boolean(self):
        with self.assertRaisesRegex(ValueError, "must be a boolean"):
            self.adapter(allow_insecure_localhost="yes")

    def test_non_boolean_http_opt_in_cannot_enable_localhost_http(self):
        endpoint = "http://127.0.0.1:11434/v1/chat/completions"
        for invalid in ("false", "yes", 1, 0, None):
            with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, "must be a boolean"):
                self.adapter(endpoint_url=endpoint, allow_insecure_localhost=invalid)

    def test_endpoint_requires_explicit_loopback_http_opt_in(self):
        with self.assertRaises(ValueError):
            self.adapter(endpoint_url="http://127.0.0.1:11434/v1/chat/completions")
        adapter = self.adapter(
            endpoint_url="http://127.0.0.1:11434/v1/chat/completions",
            allow_insecure_localhost=True,
        )
        self.assertTrue(adapter.endpoint_url.startswith("http://127.0.0.1"))

    def test_endpoint_rejects_userinfo_query_fragment_and_wrong_path(self):
        invalid = (
            "https://user:pass@example.com/v1/chat/completions",
            "https://example.com/v1/chat/completions?key=abc",
            "https://example.com/v1/chat/completions#fragment",
            "https://example.com/v1/completions",
        )
        for endpoint in invalid:
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                self.adapter(endpoint_url=endpoint)

    def test_model_and_api_key_are_bounded(self):
        with self.assertRaises(ValueError):
            self.adapter(model="")
        with self.assertRaises(ValueError):
            self.adapter(model="m" * 129)
        with self.assertRaises(ValueError):
            self.adapter(api_key="abc\ndef")
        with self.assertRaises(ValueError):
            self.adapter(api_key="x" * 4097)

    def test_instruction_is_required_and_bounded(self):
        adapter = self.adapter()
        for value in (None, "", "   ", 123, "x" * 2001):
            with self.subTest(value=str(value)[:20]), self.assertRaises(BrainAdapterError):
                adapter.create_plan(value)

    def test_response_must_be_bytes_and_within_two_megabytes(self):
        with self.assertRaisesRegex(BrainAdapterError, "2 MB"):
            self.adapter(transport=FakeTransport(body=b"x" * (2 * 1024 * 1024 + 1))).create_plan("hello")
        class NonBytesTransport:
            def __call__(self, *args):
                return 200, {}, "not bytes"
        with self.assertRaisesRegex(BrainAdapterError, "2 MB"):
            self.adapter(transport=NonBytesTransport()).create_plan("hello")

    def test_invalid_utf8_and_invalid_envelope_are_rejected(self):
        for body in (b"\xff", b"[]", b"{\"choices\":[]}", b"{\"choices\":[{}]}"):
            with self.subTest(body=body), self.assertRaises(BrainAdapterError):
                self.adapter(transport=FakeTransport(body=body)).create_plan("hello")

    def test_duplicate_json_keys_are_rejected_at_envelope_and_plan_levels(self):
        duplicate_envelope = b'{"choices":[],"choices":[]}'
        with self.assertRaisesRegex(BrainAdapterError, "invalid JSON envelope"):
            self.adapter(transport=FakeTransport(body=duplicate_envelope)).create_plan("hello")
        duplicate_plan = b'{"choices":[{"finish_reason":"stop","message":{"content":"{\\"schema_version\\":\\"1.0\\",\\"schema_version\\":\\"1.0\\"}"}}]}'
        with self.assertRaisesRegex(BrainAdapterError, "strict JSON"):
            self.adapter(transport=FakeTransport(body=duplicate_plan)).create_plan("hello")

    def test_non_json_constants_are_rejected(self):
        body = b'{"choices":[{"finish_reason":"stop","message":{"content":"{\\"x\\":NaN}"}}]}'
        with self.assertRaises(BrainAdapterError):
            self.adapter(transport=FakeTransport(body=body)).create_plan("hello")

    def test_content_limit_is_enforced(self):
        content = " " + ("x" * (100_001))
        body = json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": content}}]}).encode()
        with self.assertRaisesRegex(BrainAdapterError, "configured size limit"):
            self.adapter(transport=FakeTransport(body=body)).create_plan("hello")

    def test_truncated_filtered_and_tool_call_responses_are_rejected(self):
        for reason in ("length", "content_filter", "tool_calls", "function_call", "error"):
            with self.subTest(reason=reason), self.assertRaises(BrainAdapterError):
                self.adapter(transport=FakeTransport(body=provider_envelope(ready_plan(), finish_reason=reason))).create_plan("hello")

    def test_missing_finish_reason_is_rejected_as_unverified_completion(self):
        body = json.dumps({"choices": [{"message": {"content": json.dumps(ready_plan())}}]}).encode()
        with self.assertRaisesRegex(BrainAdapterError, "incomplete or requested an unsupported tool call"):
            self.adapter(transport=FakeTransport(body=body)).create_plan("hello")

    def test_message_tool_calls_are_rejected_even_if_content_is_present(self):
        body = provider_envelope(ready_plan()).decode("utf-8")
        body = body.replace('"content":', '"tool_calls":[{"id":"x"}],"content":', 1).encode("utf-8")
        with self.assertRaisesRegex(BrainAdapterError, "unsupported provider tool call"):
            self.adapter(transport=FakeTransport(body=body)).create_plan("hello")

    def test_provider_refusal_becomes_canonical_m0_refusal(self):
        body = json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "content": None, "refusal": "I cannot perform that unsupported action."
        }}]}).encode()
        result = self.adapter(transport=FakeTransport(body=body)).create_plan("delete everything")
        self.assertEqual(result, {
            "schema_version": "1.0", "status": "refuse",
            "refusal_reason": "I cannot perform that unsupported action.", "steps": [],
        })

    def test_status_errors_are_mapped_without_provider_body_or_secret(self):
        for status, expected in (
            (401, "authentication"), (403, "authentication"), (429, "rate limit"),
            (500, "temporarily unavailable"), (400, "HTTP 400"), (302, "HTTP 302"),
        ):
            with self.subTest(status=status):
                with self.assertRaises(BrainAdapterError) as ctx:
                    self.adapter(transport=FakeTransport(status=status, body=b"sensitive-provider-echo" )).create_plan("hello")
                message = str(ctx.exception)
                self.assertIn(expected, message)
                self.assertNotIn("sensitive-provider-echo", message)
                self.assertNotIn("super-secret-token", message)

    def test_transport_timeout_is_mapped(self):
        with self.assertRaisesRegex(BrainAdapterError, "timed out"):
            self.adapter(transport=FakeTransport(error=TimeoutError())).create_plan("hello")

    def test_transport_exception_is_sanitized(self):
        with self.assertRaisesRegex(BrainAdapterError, "transport failed") as ctx:
            self.adapter(transport=FakeTransport(error=RuntimeError("super-secret-token / raw body"))).create_plan("hello")
        self.assertNotIn("super-secret-token", str(ctx.exception))
        self.assertNotIn("raw body", str(ctx.exception))

    def test_ready_plan_requires_exact_nullable_sentinel_fields(self):
        invalid = ready_plan()
        invalid.pop("refusal_reason")
        with self.assertRaisesRegex(BrainAdapterError, "strict Jumi plan schema"):
            self.adapter(transport=FakeTransport(body=provider_envelope(invalid))).create_plan("hello")

    def test_ready_plan_rejects_empty_steps(self):
        invalid = {"schema_version": "1.0", "status": "ready", "clarification": None,
                   "refusal_reason": None, "steps": []}
        with self.assertRaisesRegex(BrainAdapterError, "ready brain plan"):
            self.adapter(transport=FakeTransport(body=provider_envelope(invalid))).create_plan("hello")

    def test_clarification_plan_normalizes_and_has_no_steps(self):
        candidate = {"schema_version": "1.0", "status": "clarify",
                     "clarification": "Which note title should I use?", "refusal_reason": None, "steps": []}
        result = self.adapter(transport=FakeTransport(body=provider_envelope(candidate))).create_plan("create note")
        self.assertEqual(result["status"], "clarify")
        self.assertNotIn("refusal_reason", result)
        self.assertEqual(result["steps"], [])

    def test_refusal_plan_normalizes_and_has_no_steps(self):
        candidate = {"schema_version": "1.0", "status": "refuse", "clarification": None,
                     "refusal_reason": "Unsupported operation", "steps": []}
        result = self.adapter(transport=FakeTransport(body=provider_envelope(candidate))).create_plan("send message")
        self.assertEqual(result["status"], "refuse")
        self.assertNotIn("clarification", result)

    def test_clarify_or_refuse_with_steps_are_rejected(self):
        invalid_candidates = [
            {"schema_version": "1.0", "status": "clarify", "clarification": "Need detail",
             "refusal_reason": None, "steps": [ready_plan()["steps"][0]]},
            {"schema_version": "1.0", "status": "refuse", "clarification": None,
             "refusal_reason": "No", "steps": [ready_plan()["steps"][0]]},
        ]
        for candidate in invalid_candidates:
            with self.subTest(status=candidate["status"]), self.assertRaises(BrainAdapterError):
                self.adapter(transport=FakeTransport(body=provider_envelope(candidate))).create_plan("hello")

    def test_m0_plan_schema_matches_approved_root_schema(self):
        root_schema = Path(__file__).resolve().parents[1] / "schemas" / "plan.schema.json"
        packaged_schema = Path(__file__).resolve().parents[1] / "src" / "jumi_core" / "data" / "plan.schema.json"
        self.assertEqual(root_schema.read_bytes(), packaged_schema.read_bytes())
        self.assertEqual(PLAN_SCHEMA["properties"]["schema_version"]["const"], "1.0")
        self.assertEqual(PROVIDER_PLAN_SCHEMA["required"],
                         ["schema_version", "status", "clarification", "refusal_reason", "steps"])

    def test_runtime_executes_model_plan_then_verifies_local_result(self):
        transport = FakeTransport(body=provider_envelope(ready_plan()))
        with tempfile.TemporaryDirectory() as tmp:
            app = JumiApplication(Path(tmp) / "notes", Path(tmp) / "audit.jsonl")
            runtime = AgentRuntime(self.adapter(transport=transport), app)
            result = runtime.run("What is 4 + 5?")
            self.assertEqual(result.status, "succeeded")
            self.assertEqual(result.result, [9])
            self.assertEqual(result.verification["status"], "verified")
            app.close()

    def test_runtime_clarification_is_returned_without_execution(self):
        candidate = {"schema_version": "1.0", "status": "clarify", "clarification": "What should I call the note?",
                     "refusal_reason": None, "steps": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = JumiApplication(root / "notes", root / "audit.jsonl")
            result = AgentRuntime(self.adapter(transport=FakeTransport(body=provider_envelope(candidate))), app).run("make a note")
            self.assertEqual(result.status, "clarify")
            self.assertEqual(result.execution["status"], "not_executed")
            self.assertFalse((root / "notes").exists() and list((root / "notes").glob("*.json")))
            app.close()

    def test_runtime_refusal_is_returned_without_execution(self):
        candidate = {"schema_version": "1.0", "status": "refuse", "clarification": None,
                     "refusal_reason": "This action is not supported.", "steps": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = JumiApplication(root / "notes", root / "audit.jsonl")
            result = AgentRuntime(self.adapter(transport=FakeTransport(body=provider_envelope(candidate))), app).run("delete all files")
            self.assertEqual(result.status, "refused")
            self.assertEqual(result.execution["status"], "not_executed")
            self.assertFalse((root / "notes").exists() and list((root / "notes").glob("*.json")))
            app.close()

    def test_runtime_rejects_model_attempt_to_expand_tool_allowlist(self):
        candidate = ready_plan(tool="send_message", arguments={"to": "x", "text": "hello"})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = JumiApplication(root / "notes", root / "audit.jsonl")
            result = AgentRuntime(self.adapter(transport=FakeTransport(body=provider_envelope(candidate))), app).run("send a message")
            self.assertEqual(result.status, "failed")
            self.assertIsNone(result.permission)
            self.assertIn("plan validation failed", result.error)
            app.close()

    def test_default_transport_does_not_follow_redirects(self):
        class RedirectHandler(BaseHTTPRequestHandler):
            hits = {"original": 0, "target": 0}
            def do_POST(self):
                if self.path.endswith("/chat/completions"):
                    self.__class__.hits["original"] += 1
                    self.send_response(302)
                    self.send_header("Location", "/redirect-target")
                    self.end_headers()
                else:
                    self.__class__.hits["target"] += 1
                    self.send_response(200)
                    self.end_headers()
            def log_message(self, fmt, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
            adapter = OpenAICompatibleBrainAdapter(endpoint_url=endpoint, model="local-fixture",
                                                   allow_insecure_localhost=True, timeout_seconds=2)
            with self.assertRaisesRegex(BrainAdapterError, "HTTP 302"):
                adapter.create_plan("calculate 4 + 5")
            self.assertEqual(RedirectHandler.hits, {"original": 1, "target": 0})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_live_default_transport_works_against_opted_in_localhost(self):
        class Handler(BaseHTTPRequestHandler):
            seen = {}
            def do_POST(self):
                self.__class__.seen["path"] = self.path
                self.__class__.seen["auth"] = self.headers.get("Authorization")
                size = int(self.headers.get("Content-Length", "0"))
                self.__class__.seen["body"] = self.rfile.read(size)
                content = provider_envelope(ready_plan())
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            def log_message(self, fmt, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
            adapter = OpenAICompatibleBrainAdapter(endpoint_url=endpoint, model="local-fixture",
                                                   allow_insecure_localhost=True, api_key="local-key", timeout_seconds=2)
            result = adapter.create_plan("calculate 4 + 5")
            self.assertEqual(result["status"], "ready")
            self.assertEqual(Handler.seen["path"], "/v1/chat/completions")
            self.assertEqual(Handler.seen["auth"], "Bearer local-key")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()

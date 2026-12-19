"""End-to-end integration tests for JumiHub & pluggable fail-closed adapters."""

from __future__ import annotations

import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.copilot_live import WorkspaceStatus
from jumi_runtime.jumi_hub import JumiHub
from jumi_runtime.phone_control import PermissionState, VoiceEntryRequest
from jumi_runtime.pocket_runtime.transport import HttpsRepoTransport
from jumi_runtime.provider_adapters import (
    CloudflareRelayHttpAdapter,
    SearchProviderAdapter,
    VisionFrameGuardAdapter,
    VoiceLocaleAdapter,
    WasmtimeRuntimeAdapter,
)


def _tar_gz(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, content in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(content)
            tf.addfile(info, io.BytesIO(content))
    return buf.getvalue()


class _FakeHttpResp:
    def __init__(self, body: bytes, url: str) -> None:
        self._buf = io.BytesIO(body)
        self._url = url
        self.headers = {"Content-Length": str(len(body))}

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def geturl(self) -> str:
        return self._url

    def __enter__(self) -> "_FakeHttpResp":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class TestJumiHubIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        tar_bytes = _tar_gz({"demo/index.html": b"<h1>hi</h1>"})
        transport = HttpsRepoTransport(
            opener=lambda _req, timeout: _FakeHttpResp(
                tar_bytes,
                "https://codeload.github.com/example/demo/tar.gz/HEAD",
            )
        )
        self.hub = JumiHub(
            self.root,
            repo_transport=transport,
            initial_permissions=PermissionState(usage_access_enabled=True),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_bangla_banglish_english_commands_and_copilot_controls(self) -> None:
        # Banglish distraction limit
        r1 = self.hub.execute_command("Instagram 20 min limit dao")
        self.assertEqual(r1.intent, "set_distraction_rule")
        self.assertEqual(r1.status, "configured")
        self.assertTrue(r1.audit_chain_ok)
        self.assertIsNotNone(r1.workspace_id)

        # Bangla pause / resume
        p = self.hub.execute_command("থামাও", active_workspace_id=r1.workspace_id)
        self.assertEqual(p.status, "paused")
        res = self.hub.execute_command("resume", active_workspace_id=r1.workspace_id)
        self.assertEqual(res.status, "running")

        # Banglish GitHub repo inspect -> isolated workspace + awaiting approval
        r2 = self.hub.execute_command("github repo check https://github.com/example/demo")
        self.assertEqual(r2.intent, "pocket_inspect_repo")
        self.assertEqual(r2.status, "awaiting_user_approval")
        self.assertEqual(r2.detail["category"], "static_web")
        self.assertFalse(r2.detail["can_run"])
        self.assertFalse(self.hub.copilot.get_workspace(r2.workspace_id or "").allow_personal_memory)

        # Settings deep-link toggle
        s = self.hub.execute_command("open accessibility settings")
        self.assertEqual(s.status, "settings_deep_link")
        self.assertFalse(s.detail["silent_enable"])
        self.assertEqual(s.detail["android_intent"], "android.settings.ACCESSIBILITY_SETTINGS")

        # Master revoke stops everything cleanly
        rev = self.hub.execute_command("shob bondho")
        self.assertEqual(rev.status, "revoked_all")
        self.assertTrue(rev.detail["pocket_kill_switch_tripped"])
        self.assertTrue(rev.audit_chain_ok)
        self.assertEqual(
            self.hub.copilot.get_workspace(r2.workspace_id or "").status,
            WorkspaceStatus.STOPPED_REVOKED,
        )

    def test_pluggable_adapters_fail_closed(self) -> None:
        search = SearchProviderAdapter()
        status, items = search.search("latest news")
        self.assertEqual(status, "unconfigured:no_live_search_provider")
        self.assertEqual(items, [])

        vision = VisionFrameGuardAdapter()
        with self.assertRaises(PermissionError):
            vision.analyze_frame(
                frame_bytes=b"img",
                is_password_screen=False,
                session_consent_granted=True,
                allow_cloud_upload=True,
            )
        self.assertEqual(
            vision.analyze_frame(
                frame_bytes=b"img",
                is_password_screen=True,
                session_consent_granted=True,
            )["status"],
            "blocked:password_screen",
        )
        self.assertEqual(
            vision.analyze_frame(
                frame_bytes=b"img",
                is_password_screen=False,
                session_consent_granted=False,
            )["status"],
            "blocked:requires_per_session_consent",
        )

        voice = VoiceLocaleAdapter()
        v_res, locale = voice.check_and_select_locale(
            requested_locale="bn-BD",
            entry=VoiceEntryRequest(
                app_in_foreground=False,
                wake_service_running=False,
                record_audio_granted=True,
                android_background_mic_allowed=False,
            ),
        )
        self.assertFalse(v_res.allowed)
        self.assertEqual(locale, "bn-BD")

        wasm = WasmtimeRuntimeAdapter()
        self.assertEqual(wasm.LICENSE, "Apache-2.0 WITH LLVM-exception")
        self.assertEqual(wasm.can_execute(), (False, "binary_not_bundled_pattern_only"))

        relay = CloudflareRelayHttpAdapter(
            relay_base_url="https://relay.jumi.example/v1",
            opener=lambda req, timeout: _FakeHttpResp(
                json.dumps([{"envelope_id": "e1"}]).encode("utf-8") if req.get_method() == "GET" else b"{}",
                req.full_url,
            ),
        )
        polled = relay.poll()
        self.assertEqual(polled, [{"envelope_id": "e1"}])
        relay.ack_delete("e1")
        with self.assertRaises(ValueError):
            relay.ack_delete("+8801712345678")


if __name__ == "__main__":
    unittest.main()

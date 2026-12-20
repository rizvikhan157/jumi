"""Remaining code-side readiness: device-proof harness, Jumi^2 dataset
spec/seed, provider hardening, and confined Bluetooth preparation.

Code-level only. Nothing here runs on a phone, trains a model, calls a
live provider, uses Bluetooth hardware, or bundles a native binary.
Synthetic records/files are labelled synthetic in the test data.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.bench_harness import load_bench_cases  # noqa: E402
from jumi_runtime.device_proof import (  # noqa: E402
    PROOF_CASES,
    harness_status,
    proof_case_ids,
    validate_proof_record,
    verified_proof_count,
)
from jumi_runtime.on_device_llm import (  # noqa: E402
    JUMI2_TARGET_PARAMS_B,
    MODEL_FAMILY,
    ModelManifest,
    is_jumi2_target,
)
from jumi_runtime.phone_control import VoiceEntryRequest  # noqa: E402
from jumi_runtime.provider_adapters import (  # noqa: E402
    CloudflareRelayHttpAdapter,
    SearchProviderAdapter,
    VisionFrameGuardAdapter,
    VoiceLocaleAdapter,
    WasmtimeRuntimeAdapter,
)
from jumi_runtime.provider_adapters.adapters import SearchResultItem  # noqa: E402
from jumi_runtime.toolcall_dataset import (  # noqa: E402
    ALLOWED_ACTIONS,
    check_toolcall_bench_separation,
    dataset_spec,
    load_toolcall_examples,
    validate_toolcall_rows,
)

HERE = Path(__file__).resolve().parent
SEED_PATH = HERE / "jumi2_toolcall_seed.jsonl"
BENCH_PATH = HERE / "bench_cases.json"


def _repo_root() -> Path:
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "docs" / "PIXEL_PROOF_CHECKLIST.md").is_file():
            return candidate
    raise AssertionError("PIXEL_PROOF_CHECKLIST.md not found above test file")


def _bench_ids() -> list[str]:
    return [case.case_id for case in load_bench_cases(BENCH_PATH)]


class _FakeHttpResp:
    def __init__(self, body: bytes, url: str) -> None:
        self._buf = io.BytesIO(body)
        self.full_url = url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self) -> bytes:
        return self._buf.read()


def _synthetic_evidence() -> dict:
    return {
        "commit_sha": "a" * 40,
        "ci_run": "123456789",
        "apk_sha256": "b" * 64,
        "device_model": "Pixel 6 (synthetic test record, not a device)",
        "android_version": "15 (synthetic test record)",
        "evidence_refs": ["synthetic://evidence/unit-test-only"],
        "steps_taken": ["synthetic unit-test step, no phone involved"],
        "result": "passed (synthetic unit record only)",
    }


class DeviceProofHarnessTest(unittest.TestCase):
    def test_case_ids_unique_and_present_in_checklist(self) -> None:
        ids = proof_case_ids()
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), len(PROOF_CASES))
        checklist = (_repo_root() / "docs" / "PIXEL_PROOF_CHECKLIST.md").read_text(
            encoding="utf-8"
        )
        for case_id in ids:
            self.assertIn(case_id, checklist)
        self.assertIn("No device proof exists yet", checklist)

    def test_no_records_means_nothing_verified(self) -> None:
        status = harness_status()
        self.assertEqual(status["verified_count"], 0)
        self.assertFalse(status["device_proof_exists"])
        self.assertFalse(status["training_or_device_claim"])

    def test_verified_claim_without_evidence_rejected(self) -> None:
        errors = validate_proof_record(
            {"case_id": "pixel-install-smoke", "device_verified": True, "evidence": {}}
        )
        self.assertTrue(any(e.startswith("missing_evidence:") for e in errors), errors)

    def test_complete_synthetic_record_validates_and_counts(self) -> None:
        record = {
            "case_id": "pixel-install-smoke",
            "device_verified": True,
            "evidence": _synthetic_evidence(),
        }
        self.assertEqual(validate_proof_record(record), [])
        self.assertEqual(verified_proof_count([record]), 1)

    def test_unverified_record_never_counts(self) -> None:
        record = {
            "case_id": "pixel-install-smoke",
            "device_verified": False,
            "evidence": _synthetic_evidence(),
        }
        self.assertEqual(validate_proof_record(record), [])
        self.assertEqual(verified_proof_count([record]), 0)

    def test_unknown_case_and_malformed_evidence_rejected(self) -> None:
        self.assertIn(
            "unknown_case_id",
            validate_proof_record({"case_id": "nope", "device_verified": False}),
        )
        bad = _synthetic_evidence()
        bad["commit_sha"] = "not-a-sha"
        bad["apk_sha256"] = "short"
        errors = validate_proof_record(
            {"case_id": "pixel-install-smoke", "device_verified": True, "evidence": bad}
        )
        self.assertIn("evidence_malformed:commit_sha", errors)
        self.assertIn("evidence_malformed:apk_sha256", errors)

    def test_workflow_runs_this_test_file(self) -> None:
        # Auto-discovery replaced the hand-written CI file list
        # (Gemini audit fix): this file runs in CI because it sits
        # under the discovered test_*.py glob, not because its name
        # is spelled out in the workflow any more.
        workflow = (_repo_root() / ".github" / "workflows" / "android-build.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("find app/src/test/python", workflow)
        self.assertIn("-name 'test_*.py'", workflow)
        self.assertTrue(
            (_repo_root() / "platform" / "android-voice" / "app" / "src"
             / "test" / "python" / "test_device_proof_and_remaining.py").exists()
        )


class ToolcallDatasetTest(unittest.TestCase):
    def test_seed_loads_with_language_and_category_coverage(self) -> None:
        rows = load_toolcall_examples(SEED_PATH, bench_ids=_bench_ids())
        self.assertGreaterEqual(len(rows), 20)
        self.assertEqual({r["language"] for r in rows}, {"bn", "en", "bn-en"})
        categories = {r["category"] for r in rows}
        self.assertTrue(
            {
                "notes", "photos", "word_count", "open_link",
                "distraction_limit", "pocket_repo", "live_control",
                "voice_entry", "settings", "revoke", "unknown_ask",
                "english_reply", "light_maths", "light_coding",
            }.issubset(categories),
            categories,
        )
        for row in rows:
            self.assertIn(row["expected"]["action"], ALLOWED_ACTIONS)

    def test_spec_claims_no_training_or_weights(self) -> None:
        spec = dataset_spec()
        self.assertFalse(spec["training_performed"])
        self.assertFalse(spec["weights_included"])
        self.assertEqual(spec["mode"], "code_only")

    def test_bench_separation_is_clean(self) -> None:
        rows = load_toolcall_examples(SEED_PATH, bench_ids=_bench_ids())
        bench_cases = load_bench_cases(BENCH_PATH)
        self.assertEqual(
            check_toolcall_bench_separation(SEED_PATH, BENCH_PATH, rows, bench_cases),
            [],
        )

    def test_loader_refuses_bench_path(self) -> None:
        with self.assertRaises(ValueError):
            load_toolcall_examples(BENCH_PATH)

    def test_invalid_rows_rejected(self) -> None:
        base = {
            "id": "jumi2-seed-x",
            "input": "hello there",
            "language": "en",
            "category": "notes",
            "expected": {"action": "local_file_note_list", "args": {}},
            "source": "synthetic",
        }
        unknown = dict(base, expected={"action": "send_money", "args": {}})
        self.assertTrue(
            any("action_unknown" in e for e in validate_toolcall_rows([unknown])),
        )
        bench_collision = dict(base, id=_bench_ids()[0])
        self.assertTrue(
            any(
                "collides_with_bench" in e
                for e in validate_toolcall_rows([bench_collision], bench_ids=_bench_ids())
            ),
        )
        nonsynthetic = dict(base, source="web_scrape")
        self.assertTrue(
            any("provenance_invalid" in e for e in validate_toolcall_rows([nonsynthetic])),
        )
        nested = dict(base, expected={"action": "browser_open_url", "args": {"u": {"x": 1}}})
        self.assertTrue(
            any("args_invalid" in e for e in validate_toolcall_rows([nested])),
        )


class Jumi2SlotTest(unittest.TestCase):
    def test_target_slots_and_legacy_entry(self) -> None:
        self.assertTrue(is_jumi2_target("jumi-2-1.5b-q4_k_m"))
        self.assertTrue(is_jumi2_target("jumi-2-4b-q4_k_m", "Q4_0"))
        self.assertFalse(is_jumi2_target("jumi-2-4b-q4_k_m", "Q8_0"))
        self.assertFalse(is_jumi2_target("jumi-1"))
        self.assertFalse(is_jumi2_target("jumi-2-8b-q4_k_m"))
        self.assertEqual(JUMI2_TARGET_PARAMS_B, (1.5, 4.0))
        self.assertEqual(
            MODEL_FAMILY["jumi-1"],
            {"params_b": 4, "footprint_gb": 3.0, "quant": "Q4_K_M"},
        )
        manifest = ModelManifest(
            model_id="jumi-2-1.5b-q4_k_m", path="unused.gguf",
            quant="Q4_K_M", backend="NNAPI",
        )
        self.assertIsNone(manifest.validate())


class ProviderHardeningTest(unittest.TestCase):
    def test_search_failures_are_fail_closed(self) -> None:
        def boom(_q):
            raise RuntimeError("synthetic provider failure")

        status, items = SearchProviderAdapter(live_search_fn=boom).search("news")
        self.assertEqual((status, items), ("failed:live_search_provider_error", []))

        status, items = SearchProviderAdapter(
            live_search_fn=lambda _q: [{"title": "x"}]
        ).search("news")
        self.assertEqual((status, items), ("failed:live_search_result_invalid", []))

        status, items = SearchProviderAdapter(
            live_search_fn=lambda _q: [SearchResultItem("t", "http://x.example", "s")]
        ).search("news")
        self.assertEqual((status, items), ("failed:live_search_result_invalid", []))

        ok_items = [SearchResultItem("t", "https://x.example", "s")]
        status, items = SearchProviderAdapter(
            live_search_fn=lambda _q: ok_items
        ).search("news")
        self.assertEqual(status, "ok")
        self.assertEqual(items, ok_items)

    def test_vision_empty_and_error_frames_fail_closed(self) -> None:
        guard = VisionFrameGuardAdapter(local_vision_fn=lambda _b: {"label": "synthetic"})
        empty = guard.analyze_frame(
            frame_bytes=b"", is_password_screen=False, session_consent_granted=True
        )
        self.assertEqual(empty["status"], "blocked:empty_frame")

        def boom(_b):
            raise RuntimeError("synthetic local failure")

        failed = VisionFrameGuardAdapter(local_vision_fn=boom).analyze_frame(
            frame_bytes=b"img", is_password_screen=False, session_consent_granted=True
        )
        self.assertEqual(failed["status"], "failed:local_vision_error")

        nondict = VisionFrameGuardAdapter(local_vision_fn=lambda _b: "text").analyze_frame(
            frame_bytes=b"img", is_password_screen=False, session_consent_granted=True
        )
        self.assertEqual(nondict["status"], "failed:local_vision_error")

        ok = guard.analyze_frame(
            frame_bytes=b"img", is_password_screen=False, session_consent_granted=True
        )
        self.assertEqual(ok["status"], "ok")

    def test_unsupported_locale_fails_closed_supported_still_reported(self) -> None:
        adapter = VoiceLocaleAdapter()
        entry = VoiceEntryRequest(
            app_in_foreground=False,
            wake_service_running=False,
            record_audio_granted=True,
            android_background_mic_allowed=False,
        )
        _res, locale = adapter.check_and_select_locale(
            requested_locale="fr-FR", entry=entry
        )
        self.assertEqual(locale, "")
        res, locale = adapter.check_and_select_locale(
            requested_locale="bn-BD", entry=entry
        )
        self.assertFalse(res.allowed)
        self.assertEqual(locale, "bn-BD")

    def test_wasmtime_requires_elf_arch_size_and_sha(self) -> None:
        # Synthetic aarch64 ELF header in a temp file only: not bundled,
        # not a real Wasmtime binary, not an Android proof.
        header = bytearray(64)
        header[0:4] = b"\x7fELF"
        header[4] = 2  # 64-bit
        header[5] = 1  # little-endian
        header[18:20] = struct.pack("<H", 183)  # EM_AARCH64
        data = bytes(header) + b"synthetic test payload"
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "synthetic-wasmtime"
            path.write_bytes(data)

            unverified = WasmtimeRuntimeAdapter(path)
            self.assertEqual(
                unverified.can_execute(),
                (False, "binary_present_unverified_pattern_only"),
            )
            self.assertFalse(unverified.status()["bundled"])
            self.assertEqual(
                unverified.status()["reason"],
                "binary_present_unverified_pattern_only",
            )

            verified = WasmtimeRuntimeAdapter(
                path, expected_sha256=digest, expected_size_bytes=len(data)
            )
            self.assertEqual(verified.can_execute(), (True, "verified_binary_present"))

            wrong_sha = WasmtimeRuntimeAdapter(
                path, expected_sha256="0" * 64, expected_size_bytes=len(data)
            )
            self.assertEqual(
                wrong_sha.can_execute(),
                (False, "binary_present_unverified_pattern_only"),
            )

            not_elf = Path(td) / "not-elf"
            not_elf.write_bytes(b"hello synthetic")
            not_elf_digest = hashlib.sha256(not_elf.read_bytes()).hexdigest()
            bad = WasmtimeRuntimeAdapter(
                not_elf,
                expected_sha256=not_elf_digest,
                expected_size_bytes=not_elf.stat().st_size,
            )
            self.assertEqual(
                bad.can_execute(),
                (False, "binary_present_unverified_pattern_only"),
            )

        self.assertEqual(
            WasmtimeRuntimeAdapter().can_execute(),
            (False, "binary_not_bundled_pattern_only"),
        )

    def test_relay_poll_shape_and_empty_ack_fail_closed(self) -> None:
        def opener(req, timeout=0):
            body = json.dumps([123]).encode("utf-8") if req.get_method() == "GET" else b"{}"
            return _FakeHttpResp(body, req.full_url)

        relay = CloudflareRelayHttpAdapter(
            relay_base_url="https://relay.jumi.example/v1", opener=opener
        )
        with self.assertRaises(ValueError):
            relay.poll()
        with self.assertRaises(ValueError):
            relay.ack_delete("")
        with self.assertRaises(ValueError):
            relay.ack_delete("   ")


class BluetoothConfinedPrepareTest(unittest.TestCase):
    @staticmethod
    def _packet(**overrides) -> dict:
        packet = {
            "jumi_e2e": 1,
            "v": 1,
            "alg": "X25519+AES-256-GCM",
            "msg_id": "msg-synthetic-1",
            "nonce": base64.b64encode(b"nonce-bytes-12").decode("ascii"),
            "ct": base64.b64encode(b"ciphertext-bytes").decode("ascii"),
            "peer_pub_fp": "peerfp-synthetic-1",
        }
        packet.update(overrides)
        return packet

    def test_status_stays_fail_closed_with_prepare_flag(self) -> None:
        status = android_bridge.bluetooth_transport_status()
        self.assertFalse(status["implemented"])
        self.assertFalse(status["available"])
        self.assertFalse(status["permission_requested"])
        self.assertEqual(status["transport"], "none")
        self.assertTrue(status["confined_prepare_available"])
        self.assertFalse(status["radio_implemented"])

    def test_valid_opaque_packet_prepared_not_transmitted(self) -> None:
        packet = self._packet()
        result = android_bridge.bluetooth_confined_prepare(
            json.dumps(packet), "peerfp-synthetic-1"
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["prepared"])
        self.assertFalse(result["radio_implemented"])
        self.assertEqual(result["transport"], "none")
        self.assertEqual(result["reason"], "prepared_not_transmitted")
        self.assertEqual(result["msg_id"], "msg-synthetic-1")
        self.assertNotIn(packet["ct"], json.dumps(result))

    def test_plaintext_extra_key_and_bad_inputs_refused(self) -> None:
        plaintext = android_bridge.bluetooth_confined_prepare(
            json.dumps({"text": "hello"}), "peerfp-synthetic-1"
        )
        self.assertEqual(plaintext["reason"], "envelope_not_opaque")

        extra = android_bridge.bluetooth_confined_prepare(
            json.dumps(self._packet(extra="nope")), "peerfp-synthetic-1"
        )
        self.assertEqual(extra["reason"], "envelope_not_opaque")

        bad_json = android_bridge.bluetooth_confined_prepare(
            "not json", "peerfp-synthetic-1"
        )
        self.assertEqual(bad_json["reason"], "envelope_not_opaque")

        wrong_peer = android_bridge.bluetooth_confined_prepare(
            json.dumps(self._packet()), "other-peer-fp"
        )
        self.assertEqual(wrong_peer["reason"], "pinned_peer_mismatch")

        empty_fp = android_bridge.bluetooth_confined_prepare(
            json.dumps(self._packet()), ""
        )
        self.assertEqual(empty_fp["reason"], "pinned_peer_required")


if __name__ == "__main__":
    unittest.main()

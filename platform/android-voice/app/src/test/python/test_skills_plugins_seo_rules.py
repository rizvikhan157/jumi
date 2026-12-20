"""Owner items #1 (SEO/AEO/GEO audit), #7 (Personal Algorithm rules)
and #4 (Skills/Plugins + open-source acquisition).

Every network-shaped dependency is injected (fake fetchers and
transports): no test touches the network, and no ranking or device
claim is made from these code-side tests.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime import android_bridge as bridge
from jumi_runtime.jumi_hub import JumiHub
from jumi_runtime.jumi_hub.hub import parse_jumi_command
from jumi_runtime.orchestrator import Orchestrator
from jumi_runtime.personal_rules import PersonalRulesStore, parse_rule_command
from jumi_runtime.phone_control.audit import HashChainAuditLog
from jumi_runtime.phone_control.distraction import DistractionBlockEngine
from jumi_runtime.plugins import (
    GitHubCandidateSource,
    acquire_skill,
    evaluate_candidate,
    validate_plugin_manifest,
)
from jumi_runtime.security import PermissionDenied, Status
from jumi_runtime.seo_audit import SeoAuditor, audit_html_text, format_report

_BODY_WORDS = " gardening tools water soil sunlight growth care harvest season plants"
GOOD_HTML = (
    "<!doctype html><html lang=\"en\"><head>"
    "<title>Gardening Tools Guide For Home Gardeners</title>"
    "<meta name=\"description\" content=\"A practical guide to gardening tools, "
    "watering, soil care and seasonal harvesting for home gardeners.\">"
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    "<meta charset=\"utf-8\">"
    "<link rel=\"canonical\" href=\"https://example.com/garden\">"
    "<meta property=\"og:title\" content=\"Gardening Tools\">"
    "<meta property=\"og:description\" content=\"Home garden guide.\">"
    "<meta property=\"og:image\" content=\"https://example.com/g.jpg\">"
    "<script type=\"application/ld+json\">"
    "{\"@context\":\"https://schema.org\",\"@type\":\"WebPage\"}</script>"
    "</head><body><h1>Gardening Tools Guide</h1><p>"
    + _BODY_WORDS * 20
    + "</p><a href=\"https://example.com/other\">Other page</a>"
    "<img src=\"garden.jpg\" alt=\"garden tools\"></body></html>"
)
BAD_HTML = (
    "<html><head><meta name=\"robots\" content=\"noindex\">"
    "<script type=\"application/ld+json\">{not json</script></head>"
    "<body><p>tiny</p></body></html>"
)


def _codes(report):
    return {f["code"] for f in report["findings"]}


def _status_value(outcome):
    raw = getattr(outcome, "status", outcome)
    return getattr(raw, "value", raw)


def _word_plugin(name="word_counter", version="1.0", enabled=True):
    return {
        "name": name,
        "version": version,
        "description": "Count words in text.",
        "tools": ["word_count"],
        "permissions": [],
        "steps": [{"tool": "word_count", "args": {"text": "{text}"}}],
        "tags": ["text"],
        "enabled": enabled,
    }


def _note_plugin(name="note_saver", version="1.0", enabled=True):
    return {
        "name": name,
        "version": version,
        "description": "Save a note through the gated tool.",
        "tools": ["send_note"],
        "permissions": ["notes.write"],
        "steps": [{"tool": "send_note", "args": {"text": "{text}"}}],
        "tags": ["notes"],
        "enabled": enabled,
    }


def _seo_plugin(name="seo_checker", version="2.0"):
    return {
        "name": name,
        "version": version,
        "description": "Audit one public page for SEO signals.",
        "tools": ["seo_audit_url"],
        "permissions": ["browser.open"],
        "steps": [{"tool": "seo_audit_url", "args": {"url": "{url}"}}],
        "tags": ["seo"],
        "enabled": False,
    }


class TestSeoAuditUnit(unittest.TestCase):
    def test_good_page_signals_score_and_keywords(self):
        report = audit_html_text(
            GOOD_HTML, url="https://example.com/garden", keywords="gardening"
        )
        self.assertGreaterEqual(report["page_quality_score"], 90)
        self.assertIn("not a ranking prediction", report["score_meaning"])
        hits = report["keyword_hits"]["gardening"]
        self.assertTrue(hits["title"])
        self.assertTrue(hits["h1"])
        self.assertTrue(hits["body"])
        self.assertEqual(report["jsonld_types"], ["WebPage"])
        self.assertEqual(
            report["unverifiable_without_provider"],
            [
                "google_ranking_position",
                "ai_search_citation_chatgpt_gemini",
                "organic_traffic_volume",
                "backlink_profile",
                "search_index_status",
            ],
        )

    def test_missing_signals_noindex_and_invalid_jsonld(self):
        report = audit_html_text(BAD_HTML, url="https://example.com/bad")
        codes = _codes(report)
        self.assertIn("robots_noindex", codes)
        self.assertIn("invalid_jsonld", codes)
        self.assertIn("missing_title", codes)
        self.assertIn("missing_meta_description", codes)
        self.assertIn("missing_h1", codes)
        self.assertLess(report["page_quality_score"], 60)

    def test_auditor_fake_fetcher_cache_audit_and_fail_closed(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return GOOD_HTML

        auditor = SeoAuditor(fetcher=fetch)
        text = auditor.audit_url("https://example.com/garden", "gardening")
        self.assertTrue(text.startswith("SEO audit for example.com:"))
        self.assertEqual(auditor.cached("https://example.com/garden"), text)
        self.assertEqual(calls, ["https://example.com/garden"])
        tail = auditor.audit()[-1]
        self.assertEqual(tail["host"], "example.com")
        self.assertGreaterEqual(tail["score"], 90)
        with self.assertRaises(PermissionDenied):
            auditor.audit_url("http://example.com/garden")
        self.assertEqual(calls, ["https://example.com/garden"])

        def boom(_url):
            raise RuntimeError("offline")

        with self.assertRaises(PermissionDenied):
            SeoAuditor(fetcher=boom).audit_url("https://example.com/garden")

    def test_format_report_never_claims_ranking(self):
        text = format_report(
            audit_html_text(GOOD_HTML, url="https://example.com/garden")
        )
        self.assertIn("not a ranking claim", text)
        self.assertIn("Not checked (needs a live provider)", text)


class TestPersonalRulesUnit(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / "personal_rules.json"
        self.store = PersonalRulesStore(self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_set_evaluate_conflict_and_remove(self):
        text = self.store.set_app_limit("instagram", 20)
        self.assertEqual(
            text,
            "personal app limit set: com.instagram.android 20 min/day "
            "(rule app-limit:com-instagram-android)",
        )
        allow = self.store.evaluate(
            package_name="com.instagram.android", used_minutes_today=5
        )
        self.assertEqual(allow[0]["decision"], "allow")
        self.assertEqual(allow[0]["remaining_minutes"], 15)
        block = self.store.evaluate(
            package_name="com.instagram.android", used_minutes_today=25
        )
        self.assertEqual(block[0]["decision"], "block")
        self.assertEqual(block[0]["reason"], "daily_limit_exceeded")
        with self.assertRaises(PermissionDenied):
            self.store.set_app_limit("instagram", 30)
        self.assertEqual(
            self.store.remove("app-limit:com-instagram-android"),
            "personal rule removed: app-limit:com-instagram-android",
        )
        after = self.store.evaluate(
            package_name="com.instagram.android", used_minutes_today=25
        )
        self.assertEqual(after[0]["reason"], "no_active_rule")

    def test_persistence_focus_window_and_daily_once(self):
        self.store.add_app_limit("youtube", 60)
        self.store.add_rule(
            {
                "kind": "focus_window",
                "name": "Study",
                "start": "09:00",
                "end": "12:00",
                "days": ["Mon", "Tue"],
                "blocked_packages": ["com.instagram.android"],
            }
        )
        self.store.add_rule(
            {
                "kind": "daily_automation",
                "name": "Evening summary",
                "at": "21:00",
                "action": "daily_summary",
            }
        )
        reloaded = PersonalRulesStore(self.path)
        self.assertEqual(len(reloaded.list_rules()), 3)
        self.assertTrue(reloaded.status()["persisted"])
        focus = reloaded.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=0,
            current_time="10:00",
            weekday="Mon",
            today="2026-12-20",
        )
        self.assertTrue(
            any(d["kind"] == "focus_window" and d["decision"] == "block" for d in focus)
        )
        due = reloaded.evaluate(
            current_time="21:30", weekday="Sun", today="2026-12-20"
        )
        self.assertTrue(any(d["decision"] == "due" for d in due))
        again = reloaded.evaluate(
            current_time="21:45", weekday="Sun", today="2026-12-20"
        )
        self.assertEqual(again, [])

    def test_parse_rule_command(self):
        spec = parse_rule_command("instagram 20 min limit dao")
        self.assertIsNotNone(spec)
        self.assertEqual(spec["package_name"], "com.instagram.android")
        self.assertEqual(spec["daily_limit_minutes"], 20)
        spec2 = parse_rule_command("youtube er jonno 45 minute limit dao")
        self.assertEqual(spec2["package_name"], "com.google.android.youtube")
        self.assertEqual(spec2["daily_limit_minutes"], 45)
        self.assertIsNone(parse_rule_command("hello there"))
        self.assertIsNone(parse_rule_command("instagram is fun"))

    def test_apply_app_limits_to_distraction_engine(self):
        self.store.set_app_limit("instagram", 20)
        engine = DistractionBlockEngine(
            HashChainAuditLog(self.root / "audit.jsonl", app_private_root=self.root)
        )
        self.assertEqual(self.store.apply_app_limits_to(engine), 1)
        decision = engine.evaluate(
            package_name="com.instagram.android",
            used_minutes_today=25,
            overlay_permission_granted=False,
        )
        self.assertTrue(decision.blocked)
        self.assertEqual(decision.reason, "daily_limit_exceeded")


class TestOrchestratorToolWiring(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.seo = SeoAuditor(fetcher=lambda _url: GOOD_HTML)
        self.rules = PersonalRulesStore(self.root / "rules.json")
        self.orch = Orchestrator(
            seo_auditor=self.seo,
            personal_rule_store=self.rules,
            plugin_store_path=self.root / "plugins.json",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_unwired_default_has_no_seo_or_rules_tools(self):
        orch = Orchestrator()
        self.assertNotIn("seo_audit_url", orch.registry.names())
        self.assertNotIn("personal_rule_list", orch.registry.names())
        skill_names = {s.name for s in orch.skills.all()}
        self.assertNotIn("seo_audit", skill_names)
        self.assertNotIn("personal_algorithm", skill_names)

    def test_wired_registers_tools_and_skills_with_exact_manifests(self):
        names = self.orch.registry.names()
        for tool in (
            "seo_audit_url",
            "personal_rule_set_app_limit",
            "personal_rule_remove",
            "personal_rule_list",
            "personal_rule_evaluate",
        ):
            self.assertIn(tool, names)
        seo_manifest = self.orch.skill_gate.manifest_for("seo_audit")
        self.assertEqual(seo_manifest["permissions"], seo_manifest["required_permissions"])
        rules_manifest = self.orch.skill_gate.manifest_for("personal_algorithm")
        self.assertEqual(
            rules_manifest["permissions"], rules_manifest["required_permissions"]
        )

    def test_seo_tool_confirm_flow_with_fake_fetcher(self):
        args = {"url": "https://example.com/garden", "keywords": "gardening"}
        first = self.orch.execute_verified("seo_audit_url", dict(args))
        self.assertEqual(_status_value(first), Status.NEEDS_CONFIRMATION.value)
        self.assertEqual(self.seo.audit(), [])
        token = self.orch.defer_call("seo_audit_url", dict(args))
        turn = self.orch.confirm(token)
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertEqual(turn.tool, "seo_audit_url")
        self.assertIn("SEO audit for example.com:", turn.spoken)
        self.assertEqual(len(self.seo.audit()), 1)

    def test_rules_tool_confirm_flow_and_verifiers(self):
        set_args = {"package_name": "instagram", "daily_limit_minutes": 20}
        first = self.orch.execute_verified(
            "personal_rule_set_app_limit", dict(set_args)
        )
        self.assertEqual(_status_value(first), Status.NEEDS_CONFIRMATION.value)
        token = self.orch.defer_call("personal_rule_set_app_limit", dict(set_args))
        turn = self.orch.confirm(token)
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertIn("app-limit:com-instagram-android", turn.spoken)

        listed = self.orch.execute_verified("personal_rule_list", {})
        self.assertEqual(_status_value(listed), Status.SUCCEEDED.value)
        self.assertIn("com.instagram.android 20 min/day", listed.payload)

        evaluated = self.orch.execute_verified(
            "personal_rule_evaluate",
            {"package_name": "com.instagram.android", "used_minutes_today": 25},
        )
        self.assertEqual(_status_value(evaluated), Status.SUCCEEDED.value)
        self.assertIn("block (daily_limit_exceeded, 0 min left)", evaluated.payload)

        rule_id = self.rules.list_rules()[0]["id"]
        remove_args = {"rule_id": rule_id}
        token = self.orch.defer_call("personal_rule_remove", dict(remove_args))
        turn = self.orch.confirm(token)
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertEqual(self.rules.list_rules(), [])


class TestPluginManifestValidation(unittest.TestCase):
    def test_rejects_code_unknown_step_outside_and_permission_mismatch(self):
        spec = _word_plugin()
        spec["code"] = "run_something()"
        errors, manifest = validate_plugin_manifest(
            spec, ["word_count", "send_note"]
        )
        self.assertIsNone(manifest)
        self.assertTrue(any(e.startswith("forbidden_field:code") for e in errors))

        spec = _word_plugin()
        spec["surprise"] = 1
        errors, _manifest = validate_plugin_manifest(spec, ["word_count"])
        self.assertTrue(any(e == "unknown_field:surprise" for e in errors))

        spec = _word_plugin()
        spec["steps"] = [{"tool": "send_note", "args": {"text": "x"}}]
        errors, _manifest = validate_plugin_manifest(
            spec, ["word_count", "send_note"]
        )
        self.assertIn("step_tool_not_in_manifest", errors)

        spec = _seo_plugin()
        spec["tools"] = ["send_note", "seo_audit_url"]
        spec["steps"] = [{"tool": "seo_audit_url", "args": {"url": "{url}"}}]
        spec["permissions"] = ["notes.write"]
        errors, _manifest = validate_plugin_manifest(
            spec, ["send_note", "seo_audit_url"]
        )
        self.assertIn("permission_union_mismatch", errors)

    def test_rejects_unmapped_tool(self):
        spec = _word_plugin()
        spec["tools"] = ["mystery_tool"]
        spec["steps"] = [{"tool": "mystery_tool", "args": {}}]
        errors, manifest = validate_plugin_manifest(
            spec, ["word_count", "mystery_tool"]
        )
        self.assertIsNone(manifest)
        self.assertIn("unmapped_tool:mystery_tool", errors)


class TestPluginManagerViaOrchestrator(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plugin_path = self.root / "plugins.json"
        self.orch = Orchestrator(
            seo_auditor=SeoAuditor(fetcher=lambda _url: GOOD_HTML),
            personal_rule_store=PersonalRulesStore(self.root / "rules.json"),
            plugin_store_path=self.plugin_path,
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_install_run_disabled_unknown_and_remove(self):
        self.assertTrue(self.orch.install_plugin(_word_plugin())["ok"])
        ran = self.orch.run_plugin("word_counter", {"text": "hello brave new world"})
        self.assertEqual(ran["status"], "completed")
        self.assertEqual(
            self.orch.run_plugin("nope")["reason"], "unknown_plugin"
        )
        self.assertTrue(self.orch.install_plugin(_word_plugin(enabled=False))["ok"] is False)
        disabled = _word_plugin(name="word_counter_off", enabled=False)
        self.assertTrue(self.orch.install_plugin(disabled)["ok"])
        self.assertEqual(
            self.orch.run_plugin("word_counter_off", {"text": "hi"})["reason"],
            "plugin_disabled",
        )
        self.assertTrue(self.orch.plugins.remove("word_counter")["ok"])
        self.assertIsNone(self.orch.plugins.get("word_counter"))
        self.assertEqual(
            self.orch.run_plugin("word_counter", {"text": "hi"})["reason"],
            "unknown_plugin",
        )
        kinds = [e["kind"] for e in self.orch.plugins.audit()]
        self.assertIn("plugin_removed", kinds)

    def test_confirmation_resume_after_orchestrator_confirm(self):
        self.assertTrue(self.orch.install_plugin(_note_plugin())["ok"])
        ran = self.orch.run_plugin("note_saver", {"text": "hello note"})
        self.assertEqual(ran["status"], "needs_confirmation")
        turn = self.orch.confirm(ran["token"])
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        resumed = self.orch.resume_plugin()
        self.assertEqual(resumed["status"], "completed")
        self.assertEqual(resumed["steps"][0]["tool"], "send_note")

    def test_multi_step_resume_keeps_completed_steps(self):
        spec = {
            "name": "count_then_save",
            "version": "1.0",
            "description": "Count words then save the text as a note.",
            "tools": ["word_count", "send_note"],
            "permissions": ["notes.write"],
            "steps": [
                {"tool": "word_count", "args": {"text": "{text}"}},
                {"tool": "send_note", "args": {"text": "{text}"}},
            ],
            "tags": ["text", "notes"],
            "enabled": True,
        }
        self.assertTrue(self.orch.install_plugin(spec)["ok"])
        ran = self.orch.run_plugin("count_then_save", {"text": "one two three"})
        self.assertEqual(ran["status"], "needs_confirmation")
        self.assertEqual(ran["steps"][0]["tool"], "word_count")
        turn = self.orch.confirm(ran["token"])
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        resumed = self.orch.resume_plugin()
        self.assertEqual(resumed["status"], "completed")
        # Resume reports the confirmed step plus any remaining steps;
        # the already-completed first step was reported by run() above.
        self.assertEqual([s["tool"] for s in resumed["steps"]], ["send_note"])

    def test_update_lands_disabled_and_same_version_refused(self):
        self.assertTrue(self.orch.install_plugin(_word_plugin())["ok"])
        same = self.orch.plugins.update(_word_plugin(version="1.0"))
        self.assertEqual(same["reason"], "same_version_and_pin")
        updated = self.orch.plugins.update(_word_plugin(version="1.1"))
        self.assertTrue(updated["ok"])
        self.assertFalse(self.orch.plugins.get("word_counter")["enabled"])
        self.assertEqual(
            self.orch.run_plugin("word_counter", {"text": "hi"})["reason"],
            "plugin_disabled",
        )

    def test_persistence_reload_in_new_orchestrator(self):
        self.assertTrue(self.orch.install_plugin(_word_plugin())["ok"])
        fresh = Orchestrator(
            seo_auditor=SeoAuditor(fetcher=lambda _url: GOOD_HTML),
            personal_rule_store=PersonalRulesStore(self.root / "rules.json"),
            plugin_store_path=self.plugin_path,
        )
        self.assertIsNotNone(fresh.plugins.get("word_counter"))
        self.assertEqual(fresh.plugins_status()["installed"], 1)
        self.assertEqual(
            fresh.run_plugin("word_counter", {"text": "a b c"})["status"],
            "completed",
        )


class _FakeSource:
    def __init__(self, candidates):
        self._candidates = candidates

    def search(self, _query):
        return self._candidates

    def fetch(self, candidate):
        return candidate


class _BoomSource:
    def search(self, _query):
        raise AssertionError("source must not be fetched for an installed skill")


def _candidate(license_name="MIT", manifest=None):
    return {
        "name": "example/seo-plugin",
        "source_url": "https://github.com/example/seo-plugin",
        "license": license_name,
        "size_bytes": 1024,
        "pin": "abc1234def",
        "manifest": manifest if manifest is not None else _seo_plugin(),
        "description": "SEO audit plugin",
    }


class TestAcquisition(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.orch = Orchestrator(
            seo_auditor=SeoAuditor(fetcher=lambda _url: GOOD_HTML),
            personal_rule_store=PersonalRulesStore(self.root / "rules.json"),
            plugin_store_path=self.root / "plugins.json",
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_preview_installs_nothing_then_confirm_installs(self):
        preview = acquire_skill(
            self.orch.plugins, "seo checker", _FakeSource([_candidate()])
        )
        self.assertEqual(preview["status"], "preview")
        self.assertTrue(preview["candidates"][0]["ok"])
        self.assertTrue(preview["candidates"][0]["network"])
        self.assertFalse(preview["candidates"][0]["remote_code_executed"])
        self.assertIsNone(self.orch.plugins.get("seo_checker"))

        installed = acquire_skill(
            self.orch.plugins,
            "seo checker",
            _FakeSource([_candidate()]),
            confirmed=True,
        )
        self.assertEqual(installed["status"], "installed")
        record = self.orch.plugins.get("seo_checker")
        self.assertIsNotNone(record)
        self.assertFalse(record["enabled"])
        self.assertEqual(record["source"]["license"], "MIT")
        self.assertEqual(record["source"]["pin"], "abc1234def")

    def test_already_installed_reuse_never_fetches(self):
        self.assertTrue(self.orch.install_plugin(_seo_plugin())["ok"])
        reused = acquire_skill(self.orch.plugins, "seo_checker", _BoomSource())
        self.assertEqual(reused["status"], "already_installed")
        self.assertFalse(reused["fetched"])

    def test_rejected_license_is_pattern_rebuild_only(self):
        evaluated = evaluate_candidate(
            _candidate(license_name="GPL-3.0"),
            self.orch.registry.names(),
        )
        self.assertFalse(evaluated["ok"])
        self.assertTrue(evaluated["pattern_rebuild_available"])
        self.assertTrue(
            any(r.startswith("license_not_allowed:") for r in evaluated["reasons"])
        )
        rejected = acquire_skill(
            self.orch.plugins,
            "seo checker",
            _FakeSource([_candidate(license_name="GPL-3.0")]),
            confirmed=True,
        )
        self.assertEqual(rejected["status"], "rejected")
        self.assertTrue(rejected["pattern_rebuild_available"])
        self.assertIsNone(self.orch.plugins.get("seo_checker"))

    def test_no_source_is_unavailable(self):
        result = acquire_skill(self.orch.plugins, "zzzqqq nothing", None)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["reason"], "no_candidate_source")
        self.assertFalse(result["fetched"])


class TestGitHubCandidateSource(unittest.TestCase):
    def test_search_fetch_pin_and_manifest_with_fake_transport(self):
        manifest = _seo_plugin()
        sha = "a1b2c3d4e5f6"

        def transport(url):
            if "api.github.com/search/repositories" in url:
                return json.dumps(
                    {
                        "items": [
                            {
                                "full_name": "example/seo-plugin",
                                "html_url": "https://github.com/example/seo-plugin",
                                "license": {"spdx_id": "MIT"},
                                "size": 12,
                                "description": "SEO plugin",
                            }
                        ]
                    }
                ).encode()
            if "/commits/HEAD" in url:
                return json.dumps({"sha": sha}).encode()
            if "raw.githubusercontent.com" in url:
                return json.dumps(manifest).encode()
            raise AssertionError(url)

        source = GitHubCandidateSource(transport)
        found = source.search("seo plugin")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["license"], "MIT")
        self.assertEqual(found[0]["size_bytes"], 12 * 1024)
        self.assertEqual(found[0]["pin"], "")
        fetched = source.fetch(found[0])
        self.assertEqual(fetched["pin"], sha)
        self.assertEqual(fetched["manifest"], manifest)
        self.assertEqual(fetched["fetch_error"], "")

    def test_fetch_error_paths_fail_closed(self):
        source = GitHubCandidateSource(lambda _url: b"{}")
        bad = source.fetch({"source_url": "https://example.com/only"})
        self.assertEqual(bad["fetch_error"], "bad_source_url")

        def transport(url):
            if "/commits/HEAD" in url:
                return json.dumps({"sha": "a1b2c3d4e5f6"}).encode()
            return json.dumps([]).encode()

        not_object = GitHubCandidateSource(transport).fetch(
            {"source_url": "https://github.com/example/seo-plugin"}
        )
        self.assertEqual(not_object["fetch_error"], "manifest_not_an_object")


class TestHubAndBridgeWiring(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        bridge.close_storage()
        self._tmp.cleanup()

    def test_parse_seo_intent_keeps_repo_intent(self):
        seo = parse_jumi_command("seo audit koro https://example.com/page")
        self.assertEqual(seo.intent, "seo_audit")
        repo = parse_jumi_command(
            "github repo check https://github.com/example/demo"
        )
        self.assertEqual(repo.intent, "pocket_inspect_repo")

    def test_hub_seo_audit_and_rule_persistence(self):
        hub = JumiHub(
            self.root, seo_auditor=SeoAuditor(fetcher=lambda _url: GOOD_HTML)
        )
        audited = hub.execute_command("seo audit koro https://example.com/garden")
        self.assertEqual(audited.intent, "seo_audit")
        self.assertEqual(audited.status, "audited")
        self.assertGreaterEqual(audited.detail["score"], 90)
        self.assertIn(
            "google_ranking_position",
            audited.detail["unverifiable_without_provider"],
        )
        limited = hub.execute_command("Instagram 20 min limit dao")
        self.assertEqual(limited.status, "configured")
        self.assertEqual(len(hub.personal_rules.list_rules()), 1)
        # An explicit hub "set limit" updates the prior limit in place.
        updated = hub.execute_command("Instagram 30 min limit dao")
        self.assertEqual(updated.status, "configured")
        self.assertEqual(len(hub.personal_rules.list_rules()), 1)
        self.assertEqual(
            hub.personal_rules.list_rules()[0]["daily_limit_minutes"], 30
        )

    def test_bridge_configure_statuses_handle_and_close(self):
        self.assertTrue(
            bridge.configure_storage(memory_path=str(self.root / "memory.db"))
        )
        self.assertTrue(bridge.seo_audit_status()["configured"])
        self.assertTrue(bridge.personal_rules_status()["configured"])
        self.assertTrue(bridge.skills_plugins_status()["configured"])
        bridge._SEO_AUDITOR = SeoAuditor(fetcher=lambda _url: GOOD_HTML)
        reply = bridge.handle("seo audit koro https://example.com/garden", False)
        self.assertEqual(set(reply.keys()), {"spoken", "status", "pending_token"})
        self.assertEqual(reply["status"], "succeeded")
        self.assertIn("SEO audit sesh", reply["spoken"])
        self.assertIn("Ranking claim kori ni", reply["spoken"])
        self.assertEqual(bridge.seo_audit_status()["audits_run"], 1)

        reply = bridge.handle("Instagram 20 min limit dao", False)
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(len(bridge._PERSONAL_RULES.list_rules()), 1)
        self.assertEqual(bridge.personal_rules_status()["rule_count"], 1)
        reply = bridge.handle("Instagram 30 min limit dao", False)
        self.assertEqual(reply["status"], "succeeded")
        self.assertEqual(
            bridge._PERSONAL_RULES.list_rules()[0]["daily_limit_minutes"], 30
        )

        bridge.close_storage()
        self.assertFalse(bridge.seo_audit_status()["ok"])
        self.assertFalse(bridge.personal_rules_status()["ok"])


class TestSafeHttpsFetchAndRollback(unittest.TestCase):
    """Redirect/final-URL discipline for the #1/#4 default fetchers,
    GitHub pin provenance, and rules save-failure rollback."""

    def test_redirect_handler_rejects_unsafe_hops(self):
        from jumi_runtime.tools import _ValidatedRedirectHandler

        bad_urls = [
            "http://example.com/downgrade",
            "https://192.168.1.1/private",
            "https://10.0.0.5/private",
            "https://user:pass@example.com/creds",
            "https://example.com:8443/port",
            "https://localhost/admin",
            "https://printer.local/x",
        ]
        for bad in bad_urls:
            handler = _ValidatedRedirectHandler()
            with self.assertRaises(PermissionDenied, msg=bad):
                handler.redirect_request(None, None, 302, "Found", {}, bad)

    def test_redirect_handler_allows_public_https_and_caps_chain(self):
        import urllib.request

        from jumi_runtime.tools import _ValidatedRedirectHandler

        handler = _ValidatedRedirectHandler(max_redirects=3)
        req = urllib.request.Request("https://example.com/a")
        nxt = handler.redirect_request(
            req, None, 302, "Found", {}, "https://example.org/b"
        )
        self.assertIsNotNone(nxt)
        self.assertEqual(nxt.full_url, "https://example.org/b")
        for _ in range(2):
            handler.redirect_request(
                req, None, 302, "Found", {}, "https://example.org/b"
            )
        with self.assertRaises(PermissionDenied):
            handler.redirect_request(
                req, None, 302, "Found", {}, "https://example.org/b"
            )

    def test_open_validated_https_rejects_bad_initial_and_final_url(self):
        from unittest import mock

        import jumi_runtime.tools as tools_mod

        closed = []

        class _FakeResp:
            def geturl(self):
                return "https://192.168.0.1/final"

            def close(self):
                closed.append(True)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class _FakeOpener:
            def open(self, request, timeout=None):
                return _FakeResp()

        with self.assertRaises(PermissionDenied):
            tools_mod.open_validated_https("https://10.0.0.1/x")
        with mock.patch.object(
            tools_mod.urllib.request, "build_opener", return_value=_FakeOpener()
        ):
            with self.assertRaises(PermissionDenied):
                tools_mod.open_validated_https("https://example.com/page")
        self.assertEqual(closed, [True])

    def test_default_fetchers_go_through_validated_opener(self):
        from unittest import mock

        import jumi_runtime.plugins as plugins_mod
        import jumi_runtime.seo_audit as seo_mod

        class _FakeResp:
            def __init__(self, data):
                self._data = data

            def read(self, n=-1):
                return self._data if n < 0 else self._data[:n]

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        with mock.patch.object(
            seo_mod, "open_validated_https",
            return_value=_FakeResp(b"<html>ok</html>"),
        ) as fake:
            self.assertEqual(
                seo_mod._urllib_fetch("https://example.com/"), "<html>ok</html>"
            )
            fake.assert_called_once()
        with mock.patch.object(
            plugins_mod, "open_validated_https",
            return_value=_FakeResp(b"{}"),
        ) as fake:
            self.assertEqual(
                plugins_mod._urllib_transport("https://api.github.com/x"), b"{}"
            )
            fake.assert_called_once()

    def test_github_fetch_rejects_non_github_host_without_fetching(self):
        calls = []

        def transport(url):
            calls.append(url)
            return b"{}"

        source = GitHubCandidateSource(transport=transport)
        out = source.fetch(
            {"source_url": "https://example.com/owner/repo", "name": "x"}
        )
        self.assertEqual(out.get("fetch_error"), "bad_source_host")
        self.assertEqual(calls, [])

    def test_rules_save_failure_restores_replaced_disabled_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = PersonalRulesStore(Path(tmp) / "rules.json")
            store.add_app_limit("com.example.app", 20)
            rule_id = store.list_rules()[0]["id"]
            store.set_enabled(rule_id, False)

            def boom():
                raise OSError("disk full")

            store._save = boom
            try:
                with self.assertRaises(PermissionDenied):
                    store.add_app_limit("com.example.app", 45)
            finally:
                del store.__dict__["_save"]
            rules = store.list_rules()
            self.assertEqual(len(rules), 1)
            self.assertEqual(rules[0]["daily_limit_minutes"], 20)
            self.assertFalse(rules[0]["enabled"])


if __name__ == "__main__":
    unittest.main()

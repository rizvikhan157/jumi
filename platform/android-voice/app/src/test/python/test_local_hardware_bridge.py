"""Owner item #9: Local Hardware Bridge.

Every transport is injected (fake SSDP sockets, fake HTTP openers,
fake devices): no test touches a network, and no real-device
control is claimed from these code-side tests. What is proven here
is the gate: nothing pairs, commands or reports success without
explicit approval, a paired LAN device, an allowlisted command and
a device state re-read proving the expected effect.
"""

from __future__ import annotations

import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.hardware_bridge import (
    ALLOWED_COMMANDS,
    HttpSsdpTransport,
    LocalHardwareBridge,
    parse_hardware_command,
    validate_control_url,
)
from jumi_runtime.jumi_hub import JumiHub
from jumi_runtime.jumi_hub.hub import parse_jumi_command
from jumi_runtime.orchestrator import Orchestrator
from jumi_runtime.policy import ALLOW, CONFIRM, ToolPolicyTable
from jumi_runtime.security import Outcome, PermissionDenied, Status
from jumi_runtime.skill_manifest import required_permission_for


def _status_value(outcome):
    raw = getattr(outcome, "status", outcome)
    return getattr(raw, "value", raw)


class FakeDeviceTransport:
    """A fake paired LAN device with honest cause and effect."""

    def __init__(self, candidates=None, apply_effects=True, ack_ok=True, fail_send=False):
        self.state = {"power": "off", "volume": 30, "muted": False, "playback": "paused"}
        self.sent = []
        self.apply_effects = apply_effects
        self.ack_ok = ack_ok
        self.fail_send = fail_send
        self.candidates = candidates if candidates is not None else [
            {"device_key": "tv1", "name": "Living Room TV",
             "control_url": "http://192.168.1.50:8080/control"},
            {"device_key": "tv2", "name": "Bedroom TV",
             "control_url": "http://192.168.1.60:8080/control"},
        ]

    def discover(self, timeout_seconds=3.0):
        return [dict(c) for c in self.candidates]

    def send(self, device, command, value):
        self.sent.append((device["device_key"], command, value))
        if self.fail_send:
            raise OSError("device unreachable")
        if self.apply_effects:
            s = self.state
            if command == "power_on":
                s["power"] = "on"
            elif command == "power_off":
                s["power"] = "off"
            elif command == "volume_up":
                s["volume"] = min(100, s["volume"] + 10)
            elif command == "volume_down":
                s["volume"] = max(0, s["volume"] - 10)
            elif command == "volume_set":
                s["volume"] = value
            elif command == "mute_toggle":
                s["muted"] = not s["muted"]
            elif command == "play":
                s["playback"] = "playing"
            elif command == "pause":
                s["playback"] = "paused"
        return {"ok": self.ack_ok}

    def query_state(self, device):
        return dict(self.state)


def _paired_bridge(tmp_root, transport=None):
    transport = transport or FakeDeviceTransport()
    bridge = LocalHardwareBridge(Path(tmp_root) / "hardware.json", transport=transport)
    bridge.discover_text()
    return bridge, transport


class TestValidateControlUrl(unittest.TestCase):
    def test_lan_http_url_ok(self):
        normalized, host, port = validate_control_url("http://192.168.1.50:8080/control")
        self.assertEqual(host, "192.168.1.50")
        self.assertEqual(port, 8080)
        self.assertEqual(normalized, "http://192.168.1.50:8080/control")

    def test_public_ip_refused(self):
        with self.assertRaises(PermissionDenied):
            validate_control_url("http://8.8.8.8/control")

    def test_hostname_refused(self):
        with self.assertRaises(PermissionDenied):
            validate_control_url("http://tv.local/control")

    def test_loopback_and_https_and_credentials_refused(self):
        for url in (
            "http://127.0.0.1/control",
            "https://192.168.1.50/control",
            "http://user:pass@192.168.1.50/control",
            "http://0.0.0.0/control",
            "ftp://192.168.1.50/control",
        ):
            with self.assertRaises(PermissionDenied, msg=url):
                validate_control_url(url)


class TestBridgeFailClosed(unittest.TestCase):
    def test_no_transport_refuses_discover_state_command(self):
        bridge = LocalHardwareBridge()
        with self.assertRaises(PermissionDenied):
            bridge.discover_text()
        # Pairing the registry itself still works without a transport,
        # but nothing can be commanded through it.
        bridge.pair_text(control_url="http://192.168.1.50:8080/control",
                         user_confirmed=True)
        with self.assertRaises(PermissionDenied):
            bridge.state_text("192.168.1.50:8080")
        with self.assertRaises(PermissionDenied):
            bridge.command_text("192.168.1.50:8080", "power_on")

    def test_unpaired_and_unknown_commands_refused_before_transport(self):
        transport = FakeDeviceTransport()
        bridge = LocalHardwareBridge(transport=transport)
        with self.assertRaises(PermissionDenied):
            bridge.command_text("tv1", "power_on")
        bridge.discover_text()
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        with self.assertRaises(PermissionDenied):
            bridge.command_text("tv1", "factory_reset")
        with self.assertRaises(PermissionDenied):
            bridge.command_text("tv1", "reboot")
        self.assertEqual(transport.sent, [])

    def test_status_is_honest(self):
        bridge = LocalHardwareBridge()
        status = bridge.status()
        self.assertFalse(status["real_hardware_verified"])
        self.assertFalse(status["transport_configured"])
        self.assertEqual(set(status["commands_allowed"]), set(ALLOWED_COMMANDS))


class TestPairing(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_pair_requires_explicit_confirmation(self):
        bridge, _t = _paired_bridge(self.root)
        with self.assertRaises(PermissionDenied):
            bridge.pair_text(device_key="tv1", user_confirmed=False)
        with self.assertRaises(PermissionDenied):
            bridge.pair_text(device_key="tv1")  # default is unconfirmed
        self.assertEqual(bridge.list_devices(), [])

    def test_pair_undiscovered_key_refused(self):
        bridge = LocalHardwareBridge(transport=FakeDeviceTransport())
        with self.assertRaises(PermissionDenied):
            bridge.pair_text(device_key="tv1", user_confirmed=True)

    def test_pair_discovered_then_duplicate_refused(self):
        bridge, _t = _paired_bridge(self.root)
        payload = bridge.pair_text(device_key="tv1", user_confirmed=True)
        self.assertEqual(payload, "hardware device paired: Living Room TV (tv1)")
        with self.assertRaises(PermissionDenied):
            bridge.pair_text(device_key="tv1", user_confirmed=True)

    def test_pair_explicit_lan_url_and_public_url_refused(self):
        bridge = LocalHardwareBridge(self.root / "h.json",
                                     transport=FakeDeviceTransport())
        payload = bridge.pair_text(control_url="http://10.0.0.9:9000/ctl",
                                   name="Router TV", user_confirmed=True)
        self.assertEqual(payload, "hardware device paired: Router TV (10.0.0.9:9000)")
        with self.assertRaises(PermissionDenied):
            bridge.pair_text(control_url="http://8.8.8.8/ctl", user_confirmed=True)

    def test_pairing_persists_and_reloads(self):
        bridge, _t = _paired_bridge(self.root)
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        fresh = LocalHardwareBridge(self.root / "hardware.json",
                                    transport=FakeDeviceTransport())
        self.assertEqual([d["device_key"] for d in fresh.list_devices()], ["tv1"])
        self.assertTrue(fresh.status()["persisted"])

    def test_corrupt_store_loads_empty_flagged(self):
        path = self.root / "hardware.json"
        path.write_text("{not json", encoding="utf-8")
        bridge = LocalHardwareBridge(path, transport=FakeDeviceTransport())
        self.assertEqual(bridge.list_devices(), [])
        self.assertTrue(bridge.status()["load_error"])

    def test_save_failure_rolls_back_ram(self):
        bridge, _t = _paired_bridge(self.root)
        with mock.patch.object(LocalHardwareBridge, "_save", side_effect=OSError("disk")):
            with self.assertRaises(PermissionDenied):
                bridge.pair_text(device_key="tv1", user_confirmed=True)
        self.assertEqual(bridge.list_devices(), [])
        # Disk agrees with RAM (still empty), and a retry works.
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        self.assertEqual(len(bridge.list_devices()), 1)

    def test_unpair_removes_and_persists(self):
        bridge, _t = _paired_bridge(self.root)
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        self.assertEqual(bridge.unpair_text("tv1"), "hardware device unpaired: tv1")
        with self.assertRaises(PermissionDenied):
            bridge.unpair_text("tv1")
        fresh = LocalHardwareBridge(self.root / "hardware.json",
                                    transport=FakeDeviceTransport())
        self.assertEqual(fresh.list_devices(), [])


class TestDiscoveryFiltering(unittest.TestCase):
    def test_non_lan_candidates_never_offered(self):
        transport = FakeDeviceTransport(candidates=[
            {"device_key": "good", "name": "TV",
             "control_url": "http://192.168.1.50/control"},
            {"device_key": "pub", "name": "Internet",
             "control_url": "http://8.8.8.8/control"},
            {"device_key": "host", "name": "Named",
             "control_url": "http://tv.local/control"},
            {"device_key": "bad", "name": "Broken", "control_url": "not a url"},
        ])
        bridge = LocalHardwareBridge(transport=transport)
        payload = bridge.discover_text()
        self.assertIn("1 device(s)", payload)
        self.assertIn("192.168.1.50", payload)
        self.assertNotIn("8.8.8.8", payload)
        self.assertEqual(len(bridge._discovered), 1)


class TestCommandPostcondition(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.bridge, self.transport = _paired_bridge(self._tmp.name)
        self.bridge.pair_text(device_key="tv1", user_confirmed=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_power_and_volume_commands_verified(self):
        self.assertEqual(
            self.bridge.command_text("tv1", "power_on"),
            "hardware command verified: power_on on tv1 (power=on)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "volume_up"),
            "hardware command verified: volume_up on tv1 (volume 30->40)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "volume_set", "55"),
            "hardware command verified: volume_set on tv1 (volume=55)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "volume_down"),
            "hardware command verified: volume_down on tv1 (volume 55->45)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "mute_toggle"),
            "hardware command verified: mute_toggle on tv1 (muted=True)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "play"),
            "hardware command verified: play on tv1 (playback=playing)",
        )
        self.assertEqual(
            self.bridge.command_text("tv1", "pause"),
            "hardware command verified: pause on tv1 (playback=paused)",
        )

    def test_ack_without_effect_is_refused(self):
        transport = FakeDeviceTransport(apply_effects=False)
        bridge = LocalHardwareBridge(transport=transport)
        bridge.discover_text()
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        with self.assertRaises(PermissionDenied) as ctx:
            bridge.command_text("tv1", "power_on")
        self.assertIn("postcondition failed", str(ctx.exception))
        rows = bridge.audit()
        post = [r for r in rows if r["action"] == "postcondition"]
        self.assertTrue(post and post[-1]["ok"] is False)

    def test_ack_not_ok_refused(self):
        transport = FakeDeviceTransport(ack_ok=False)
        bridge = LocalHardwareBridge(transport=transport)
        bridge.discover_text()
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        with self.assertRaises(PermissionDenied):
            bridge.command_text("tv1", "power_on")

    def test_send_failure_refused(self):
        transport = FakeDeviceTransport(fail_send=True)
        bridge = LocalHardwareBridge(transport=transport)
        bridge.discover_text()
        bridge.pair_text(device_key="tv1", user_confirmed=True)
        with self.assertRaises(PermissionDenied):
            bridge.command_text("tv1", "power_on")

    def test_value_validation(self):
        with self.assertRaises(PermissionDenied):
            self.bridge.command_text("tv1", "volume_set", "101")
        with self.assertRaises(PermissionDenied):
            self.bridge.command_text("tv1", "volume_set")
        with self.assertRaises(PermissionDenied):
            self.bridge.command_text("tv1", "power_on", "5")
        self.assertEqual(self.transport.sent, [])

    def test_state_text_format(self):
        payload = self.bridge.state_text("tv1")
        self.assertEqual(
            payload,
            "hardware state tv1: power=off volume=30 muted=False playback=paused input=unknown",
        )

    def test_revoke_disables_until_repaired(self):
        self.assertEqual(self.bridge.revoke_all(), 1)
        with self.assertRaises(PermissionDenied):
            self.bridge.command_text("tv1", "power_on")
        # Re-pairing the same discovered device with explicit
        # confirmation re-enables it.
        self.bridge.pair_text(device_key="tv1", user_confirmed=True)
        self.assertIn("verified", self.bridge.command_text("tv1", "power_on"))


class _FakeSocket:
    def __init__(self, datagrams):
        self._datagrams = list(datagrams)
        self.sent = []
        self.closed = False

    def settimeout(self, _seconds):
        pass

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def recvfrom(self, _size):
        if not self._datagrams:
            raise socket.timeout()
        return self._datagrams.pop(0), ("239.255.255.250", 1900)

    def close(self):
        self.closed = True


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self, _n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


class _FakeOpener:
    def __init__(self, responder):
        self._responder = responder
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append(request)
        return _FakeResponse(self._responder(request))


class TestHttpSsdpTransport(unittest.TestCase):
    def test_ssdp_discovery_keeps_only_lan_candidates(self):
        datagrams = [
            b"HTTP/1.1 200 OK\r\nLOCATION: http://192.168.1.50:8080/desc.xml\r\n"
            b"USN: uuid:tv-1\r\nSERVER: Linux/1 UPnP/1.0\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nLOCATION: http://8.8.8.8/desc.xml\r\n"
            b"USN: uuid:internet\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nLOCATION: http://192.168.1.50:8080/desc.xml\r\n"
            b"USN: uuid:tv-1\r\n\r\n",
            b"garbage datagram",
        ]
        sock = _FakeSocket(datagrams)
        transport = HttpSsdpTransport(socket_factory=lambda: sock)
        found = transport.discover(2.0)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["device_key"], "uuid:tv-1")
        self.assertEqual(found[0]["address"], "192.168.1.50")
        self.assertTrue(sock.closed)
        self.assertIn(b"M-SEARCH", sock.sent[0][0])

    def test_send_and_state_over_http_json(self):
        seen = {}

        def responder(request):
            seen.setdefault("calls", []).append(
                (request.get_method(), request.full_url, request.data)
            )
            if request.get_method() == "POST":
                return b'{"ok": true}'
            return b'{"power": "on", "volume": 40, "muted": false, "playback": "paused"}'

        opener = _FakeOpener(responder)
        transport = HttpSsdpTransport(opener_factory=lambda: opener)
        device = {"control_url": "http://192.168.1.50:8080/control"}
        ack = transport.send(device, "power_on", None)
        self.assertEqual(ack, {"ok": True})
        state = transport.query_state(device)
        self.assertEqual(state["power"], "on")
        methods = [c[0] for c in seen["calls"]]
        self.assertEqual(methods, ["POST", "GET"])
        self.assertEqual(seen["calls"][1][1], "http://192.168.1.50:8080/control/state")
        self.assertEqual(json.loads(seen["calls"][0][2])["command"], "power_on")

    def test_redirects_are_refused_by_construction(self):
        from jumi_runtime.hardware_bridge import _NoRedirectHandler

        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(None, None, 302, None, None, "http://192.168.1.9/x")
        )

    def test_public_control_url_refused_at_send_time(self):
        transport = HttpSsdpTransport(opener_factory=lambda: _FakeOpener(lambda r: b"{}"))
        with self.assertRaises(PermissionDenied):
            transport.send({"control_url": "http://8.8.8.8/control"}, "power_on", None)


class TestOrchestratorWiring(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.transport = FakeDeviceTransport()
        self.bridge_obj = LocalHardwareBridge(self.root / "hardware.json",
                                              transport=self.transport)
        self.orch = Orchestrator(hardware_bridge=self.bridge_obj)

    def tearDown(self):
        self._tmp.cleanup()

    def _gated(self, tool, args):
        first = self.orch.execute_verified(tool, dict(args))
        self.assertEqual(_status_value(first), Status.NEEDS_CONFIRMATION.value)
        return self.orch.confirm(self.orch.defer_call(tool, dict(args)))

    def test_unwired_default_has_no_hardware_tools_or_skill(self):
        orch = Orchestrator()
        self.assertFalse(any(n.startswith("hardware_") for n in orch.registry.names()))
        self.assertNotIn("local_hardware", {s.name for s in orch.skills.all()})

    def test_wired_registers_tools_skill_and_policy(self):
        for tool in (
            "hardware_device_discover", "hardware_device_pair",
            "hardware_device_unpair", "hardware_device_list",
            "hardware_device_state", "hardware_device_command",
        ):
            self.assertIn(tool, self.orch.registry.names())
        manifest = self.orch.skill_gate.manifest_for("local_hardware")
        self.assertEqual(manifest["permissions"], manifest["required_permissions"])
        table = ToolPolicyTable.builtin()
        for tool in ("hardware_device_discover", "hardware_device_pair",
                     "hardware_device_unpair", "hardware_device_state",
                     "hardware_device_command"):
            self.assertEqual(table.get(tool).decision, CONFIRM, tool)
        self.assertEqual(table.get("hardware_device_list").decision, ALLOW)
        mapped, perm = required_permission_for("hardware_device_command")
        self.assertTrue(mapped)
        self.assertEqual(perm, "hardware.write")
        mapped, perm = required_permission_for("hardware_device_list")
        self.assertTrue(mapped)
        self.assertEqual(perm, "hardware.read")

    def test_discover_pair_command_state_confirm_flows(self):
        turn = self._gated("hardware_device_discover", {})
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertIn("Living Room TV", turn.spoken)

        turn = self._gated("hardware_device_pair",
                           {"device_key": "tv1", "user_confirmed": True})
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertIn("hardware device paired: Living Room TV (tv1)", turn.spoken)

        turn = self._gated("hardware_device_command",
                           {"device_key": "tv1", "command": "power_on"})
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertIn("hardware command verified: power_on on tv1 (power=on)",
                      turn.spoken)

        turn = self._gated("hardware_device_state", {"device_key": "tv1"})
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertIn("power=on", turn.spoken)

        listed = self.orch.execute_verified("hardware_device_list", {})
        self.assertEqual(_status_value(listed), Status.SUCCEEDED.value)
        self.assertIn("Living Room TV", listed.payload)

        turn = self._gated("hardware_device_unpair", {"device_key": "tv1"})
        self.assertEqual(_status_value(turn), Status.SUCCEEDED.value)
        self.assertEqual(self.bridge_obj.list_devices(), [])

    def test_tampered_payload_never_verifies(self):
        self.bridge_obj.discover_text()
        self.bridge_obj.pair_text(device_key="tv1", user_confirmed=True)
        payload = self.bridge_obj.command_text("tv1", "power_on")
        check = self.orch.registry.verifiers()["hardware_device_command"]
        args = {"device_key": "tv1", "command": "power_on"}
        good = check(dict(args), Outcome(Status.SUCCEEDED, "ok", payload))
        self.assertEqual(_status_value(good), Status.SUCCEEDED.value)
        bad = check(dict(args), Outcome(Status.SUCCEEDED, "ok", payload + " forged"))
        self.assertEqual(_status_value(bad), Status.FAILED.value)
        other = check({"device_key": "tv1", "command": "power_off"},
                      Outcome(Status.SUCCEEDED, "ok", payload))
        self.assertEqual(_status_value(other), Status.FAILED.value)


class TestHardwareCommandParser(unittest.TestCase):
    DEVICES = [
        {"device_key": "tv1", "name": "Living Room TV"},
        {"device_key": "tv2", "name": "Bedroom TV"},
    ]

    def test_banglish_and_bangla_phrases(self):
        cases = {
            "tv on koro": ("power_on", None),
            "tv bondho koro": ("power_off", None),
            "volume barao": ("volume_up", None),
            "volume komao": ("volume_down", None),
            "volume 50 dao": ("volume_set", 50),
            "tv mute koro": ("mute_toggle", None),
            "play koro": ("play", None),
            "pause koro": ("pause", None),
        }
        for text, expected in cases.items():
            spec = parse_hardware_command(text, devices=self.DEVICES)
            self.assertIsNotNone(spec, text)
            self.assertEqual((spec["command"], spec["value"]), expected, text)

    def test_named_device_wins_and_unnamed_is_ambiguous(self):
        spec = parse_hardware_command("bedroom tv on koro", devices=self.DEVICES)
        self.assertEqual(spec["device_key"], "tv2")
        self.assertFalse(spec["ambiguous"])
        spec = parse_hardware_command("tv on koro", devices=self.DEVICES)
        self.assertTrue(spec["ambiguous"])
        spec = parse_hardware_command("tv on koro", devices=self.DEVICES[:1])
        self.assertEqual(spec["device_key"], "tv1")

    def test_non_hardware_text_is_none(self):
        self.assertIsNone(parse_hardware_command("hello kmn acho", devices=self.DEVICES))
        self.assertIsNone(parse_hardware_command("open youtube", devices=self.DEVICES))


class TestHubWiring(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.transport = FakeDeviceTransport()
        self.bridge_obj = LocalHardwareBridge(self.root / "hardware.json",
                                              transport=self.transport)
        self.hub = JumiHub(self.root, hardware_bridge=self.bridge_obj)

    def tearDown(self):
        self._tmp.cleanup()

    def test_parse_intents(self):
        self.assertEqual(parse_jumi_command("tv on koro").intent, "hardware_command")
        self.assertEqual(parse_jumi_command("volume barao").intent, "hardware_command")
        self.assertEqual(parse_jumi_command("hardware device dekhao").intent,
                         "hardware_list")

    def test_named_command_verified_and_ambiguous_blocked(self):
        self.bridge_obj.discover_text()
        self.bridge_obj.pair_text(device_key="tv1", user_confirmed=True)
        self.bridge_obj.pair_text(device_key="tv2", user_confirmed=True)
        result = self.hub.execute_command("living room tv on koro")
        self.assertEqual(result.status, "command_verified")
        self.assertEqual(result.detail["device_key"], "tv1")
        self.assertEqual(self.transport.state["power"], "on")
        result = self.hub.execute_command("tv on koro")
        self.assertEqual(result.status, "blocked:ambiguous_hardware_device")

    def test_list_and_master_revoke(self):
        self.bridge_obj.discover_text()
        self.bridge_obj.pair_text(device_key="tv1", user_confirmed=True)
        result = self.hub.execute_command("hardware device dekhao")
        self.assertEqual(result.status, "listed")
        self.assertIn("Living Room TV", result.detail["text"])
        revoked = self.hub.master_revoke_all()
        self.assertEqual(revoked["hardware_devices_revoked"], 1)
        with self.assertRaises(PermissionDenied):
            self.bridge_obj.command_text("tv1", "power_on")


if __name__ == "__main__":
    unittest.main()

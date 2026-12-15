"""Slice 64: local-LAN transport for the slice-58 pairing flow.

Stdlib-only (http.server/http.client, CPython PSF-2.0): no new
transport dependency. Carries already-signed pairing/shared-project
envelopes between two Jumi devices on the same local network:

  * POST /v1/invite   body = pair_invite envelope text -> receiver
    delegates to accept_pairing_invite, returns pair_accept.
  * POST /v1/envelope body = any signed envelope text -> receiver
    delegates to import_shared_envelope.
  * GET  /v1/status   content-free liveness reply.

Invariants: handler does no gate logic; every access flows through
PairingBook verification then flow receive_*/gateway/ledger checks.
Personal memory stays blocked (only PROJECT sync traverses). Revoke
is immediate via existing ledger/gateway. Audit metadata-only:
access log suppressed, bodies never logged, replies whitelist only.
Plain HTTP on a trusted LAN only: integrity is the pairing HMAC,
confidentiality is NOT provided (envelope text visible on LAN).
QR/copied-text manual handoff remains working fallback.
Cloud relay intentionally not built: needs account/server
commitments outside local-first; see slice-64 audit record.
"""
from __future__ import annotations
import http.client
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import urlsplit

MAX_BODY_BYTES = 65536
_MAX_RESPONSE_BYTES = 262144
_RESPONSE_KEYS = ("ok","reason","flow_id","project_id","state","grant_present","entry_id","grant_id","pairing_id","kind","envelope","consumed")
HandlerFn = Callable[[str], dict[str, Any]]

def _whitelist(resp: Any) -> dict[str, Any]:
    if not isinstance(resp, dict):
        return {"ok": False, "reason": "failed"}
    return {k: resp[k] for k in _RESPONSE_KEYS if k in resp}

def _display_host(bind_host: str) -> str:
    if bind_host and bind_host not in ("0.0.0.0", "::"):
        return bind_host
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"

def make_handler(accept_invite: HandlerFn, import_envelope: HandlerFn):
    class LanPairingHandler(BaseHTTPRequestHandler):
        server_version = "JumiLan/1"
        protocol_version = "HTTP/1.1"
        def log_message(self, format, *args):
            return None
        def _reply(self, status, payload):
            body = json.dumps(payload, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if self.path.split("?",1)[0] == "/v1/status":
                self._reply(200, {"ok": True, "service": "jumi-lan", "running": True})
            else:
                self._reply(404, {"ok": False, "reason": "not_found"})
        def do_POST(self):
            path = self.path.split("?",1)[0]
            if path not in ("/v1/invite","/v1/envelope"):
                self._reply(404, {"ok": False, "reason": "not_found"}); return
            raw = self.headers.get("Content-Length")
            try:
                length = int(raw)
            except (TypeError, ValueError):
                self._reply(400, {"ok": False, "reason": "bad_length"}); return
            if length < 0:
                self._reply(400, {"ok": False, "reason": "bad_length"}); return
            if length > MAX_BODY_BYTES:
                self.close_connection = True
                self._reply(413, {"ok": False, "reason": "too_large"}); return
            data = self.rfile.read(length) if length else b""
            try:
                text = data.decode("utf-8")
            except Exception:
                self._reply(400, {"ok": False, "reason": "bad_encoding"}); return
            if not text.strip():
                self._reply(400, {"ok": False, "reason": "empty"}); return
            fn = accept_invite if path == "/v1/invite" else import_envelope
            try:
                resp = fn(text)
            except Exception:
                self._reply(500, {"ok": False, "reason": "failed"}); return
            if not isinstance(resp, dict):
                self._reply(500, {"ok": False, "reason": "failed"}); return
            payload = _whitelist(resp)
            self._reply(200 if payload.get("ok") else 403, payload)
    return LanPairingHandler

class LanPairingServer:
    """Threaded stdlib HTTP server bound to host-supplied address."""
    def __init__(self, host, port, accept_invite, import_envelope):
        self._host = host or "0.0.0.0"
        self._handler = make_handler(accept_invite, import_envelope)
        self._server = ThreadingHTTPServer((self._host, int(port)), self._handler)
        self._server.daemon_threads = True
        self._thread = None
    @property
    def port(self):
        return int(self._server.server_address[1])
    @property
    def host(self):
        return str(self._server.server_address[0])
    @property
    def url(self):
        return "http://%s:%d" % (_display_host(self._host), self.port)
    def start(self):
        if self._thread is not None:
            return self
        t = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        t.start(); self._thread = t; return self
    def stop(self):
        if self._thread is None:
            try: self._server.server_close()
            except Exception: pass
            return
        try: self._server.shutdown()
        except Exception: pass
        try: self._server.server_close()
        except Exception: pass
        self._thread.join(timeout=5)
        self._thread = None
    def __enter__(self): return self.start()
    def __exit__(self, *exc): self.stop()

def _parse_base(base_url):
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("bad_url")
    text = base_url.strip()
    if "://" not in text:
        text = "http://" + text
    parts = urlsplit(text)
    if parts.scheme == "https":
        raise ValueError("lan_https_unsupported")
    if parts.scheme != "http" or not parts.hostname:
        raise ValueError("bad_url")
    host = parts.hostname
    port = parts.port or 80
    return host, int(port)

def _request(base_url, method, path, body_text=None, timeout=10):
    try:
        host, port = _parse_base(base_url)
    except ValueError as exc:
        return 0, {"ok": False, "reason": str(exc) or "bad_url"}
    except Exception:
        return 0, {"ok": False, "reason": "bad_url"}
    body = body_text.encode("utf-8") if isinstance(body_text, str) else None
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request(method, path, body=body, headers={"Content-Type":"text/plain; charset=utf-8"} if body else {})
        resp = conn.getresponse()
        raw = resp.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return int(resp.status), {"ok": False, "reason": "too_large"}
        try:
            parsed = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            return int(resp.status), {"ok": False, "reason": "bad_response"}
        if not isinstance(parsed, dict):
            return int(resp.status), {"ok": False, "reason": "bad_response"}
        return int(resp.status), _whitelist(parsed) | {k:v for k,v in parsed.items() if k in ("service","running")}
    except Exception:
        return 0, {"ok": False, "reason": "unreachable"}
    finally:
        try: conn.close()
        except Exception: pass

def send_pairing_invite(base_url, envelope_text, timeout=10):
    return _request(base_url, "POST", "/v1/invite", envelope_text, timeout=timeout)

def send_shared_envelope(base_url, envelope_text, timeout=10):
    return _request(base_url, "POST", "/v1/envelope", envelope_text, timeout=timeout)

def lan_status(base_url, timeout=10):
    return _request(base_url, "GET", "/v1/status", None, timeout=timeout)

"""Peer end-to-end encrypted sync packets (beast slice 69).

Scope is deliberately narrow: this module encrypts/decrypts ONE
project-sync text between two already-paired Jumis. It does not
replace the slice-58 signed-envelope transport, the slice-48
permission ledger, or the slice-49 flow gates. The orchestrator
only calls it for PROJECT entries after all local maker/importer
checks, and the receiver still runs the shipped `receive_sync`
gate on the decrypted text.

Crypto is proven library code from the existing `cryptography`
closure (Chaquopy 42.0.8 wheel in the APK / CPython 44.0.3 in CI):
X25519 key agreement + HKDF-SHA256 session-key derivation +
AES-256-GCM per-message encryption with a fresh 12-byte nonce.
No homebrew primitives. If the library cannot load here, every
operation fails closed - there is no plaintext fallback inside an
E2E packet.

Trust binding:
  * AAD canonically binds version, algorithm, flow, pairing,
    sender, recipient, message id and project id. Any mismatch,
    wrong key or tampered ciphertext fails the whole packet.
  * Encrypt requires, on the sender's ledger, `can_collaborate`
    write for the sender AND read for the recipient. Decrypt
    requires, on the receiver's ledger, `can_collaborate` write
    for the sender AND read for the local Jumi. No ledger means
    no E2E (default deny).
  * Peer public keys are pinned by jumi id. A different key for an
    already-pinned peer is rejected (`peer_key_changed`) until the
    pin is explicitly revoked, so a silent key swap cannot pass.
  * Replay is NOT re-implemented here: the signed-envelope layer
    consumes each message id / sequence before decrypt is asked
    for, so a replayed packet never reaches this book twice.

Custody: the private key lives only in this object's memory (or in
bytes a host explicitly hands the constructor). It is never
logged, audited, exported, returned by a public dict, or put in
a packet. `export_state` carries public pins + content-free audit
only; restoring the SAME identity requires the host to supply the
same device-held private bytes again at construction.

Slice 83: the PUBLIC pins alone (`export_pins`, no audit, never any
private material) may ride the host snapshot alongside the other
books, so a pin survives process restart on the same device. The
snapshot section binds the local fingerprint: restoring it under a
different identity fails closed instead of silently re-pinning
somebody else's key.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import threading
from typing import Any, Callable

PACKET_VERSION = 1
E2E_ALGORITHM = "X25519+AES-256-GCM"
MAX_PLAINTEXT_BYTES = 65536

_PACKET_FIELDS = frozenset(
    {"jumi_e2e", "v", "alg", "msg_id", "nonce", "ct", "peer_pub_fp"}
)


def _clean_id(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _fingerprint(public_raw: bytes) -> str:
    return hashlib.sha256(public_raw).hexdigest()[:16]


def validate_peer_pins_state(state: Any) -> dict[str, Any]:
    """Validate a slice-83 public-pins snapshot section, fail closed.

    Structural checks always run (version, ids, 32-byte base64 public
    keys); when the cryptography closure loads, every key must also
    parse as a real X25519 public key. Returns a clean copy carrying
    only public material - never a private key, never an audit.
    Raises ValueError("bad_peer_e2e_pins") on anything malformed.
    """
    if not isinstance(state, dict) or state.get("version") != 1:
        raise ValueError("bad_peer_e2e_pins")
    local = _clean_id(state.get("local_jumi"))
    fingerprint = state.get("local_fingerprint")
    if not local or not isinstance(fingerprint, str):
        raise ValueError("bad_peer_e2e_pins")
    peers = state.get("peers")
    if not isinstance(peers, dict):
        raise ValueError("bad_peer_e2e_pins")
    clean_peers: dict[str, str] = {}
    for peer, encoded in peers.items():
        peer_id = _clean_id(peer)
        if not peer_id or peer_id == local or not isinstance(encoded, str):
            raise ValueError("bad_peer_e2e_pins")
        try:
            raw = base64.b64decode(encoded.strip(), validate=True)
        except Exception as exc:  # noqa: BLE001 - malformed pin
            raise ValueError("bad_peer_e2e_pins") from exc
        if len(raw) != 32:
            raise ValueError("bad_peer_e2e_pins")
        clean_peers[peer_id] = base64.b64encode(raw).decode("ascii")
    try:
        _xp, x_public, _aes, _hkdf, _hashes, _enc, _fmt = _load_crypto()
    except Exception:  # noqa: BLE001 - structural validation still ran
        x_public = None
    if x_public is not None:
        for raw_b64 in clean_peers.values():
            try:
                x_public.from_public_bytes(base64.b64decode(raw_b64))
            except Exception as exc:  # noqa: BLE001
                raise ValueError("bad_peer_e2e_pins") from exc
    return {
        "version": 1,
        "local_jumi": local,
        "local_fingerprint": fingerprint.strip(),
        "peers": clean_peers,
    }


def _load_crypto():
    """Import the proven primitives. Raises ValueError, generic only."""
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric.x25519 import (
            X25519PrivateKey,
            X25519PublicKey,
        )
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            PublicFormat,
        )
    except Exception as exc:  # noqa: BLE001 - missing wheel: fail closed
        raise ValueError("e2e_unavailable") from exc
    return X25519PrivateKey, X25519PublicKey, AESGCM, HKDF, hashes, Encoding, PublicFormat


def _aad(
    *, flow_id: str, pairing_id: str, sender_jumi: str,
    recipient_jumi: str, msg_id: str, project_id: str,
) -> bytes:
    return _canonical(
        {
            "v": PACKET_VERSION,
            "alg": E2E_ALGORITHM,
            "flow_id": _clean_id(flow_id),
            "pairing_id": _clean_id(pairing_id),
            "sender_jumi": _clean_id(sender_jumi),
            "recipient_jumi": _clean_id(recipient_jumi),
            "msg_id": _clean_id(msg_id),
            "project_id": _clean_id(project_id),
        }
    )


class PeerE2EBook:
    """One device's X25519 identity + pinned peer public keys.

    RAM-only by design in this slice: a host that wants the same
    identity after reopen must hand the same device-held private
    bytes to the constructor again (never through chat/audit).
    """

    def __init__(
        self,
        local_jumi: Any,
        private_key_bytes: Any = None,
        ledger: Any = None,
        *,
        clock: Callable[[], float] | None = None,
        audit_cap: int = 1000,
    ) -> None:
        local = _clean_id(local_jumi)
        if not local:
            raise ValueError("bad_local_jumi")
        self.local_jumi = local
        self._ledger = ledger
        self._clock = clock or time.time
        self._audit_cap = max(1, int(audit_cap))
        self._peers: dict[str, str] = {}
        self._session_keys: dict[tuple[str, str], bytes] = {}
        # Defense in depth: signed PairingBook envelopes already reject
        # replay, but the packet API is also public to trusted host code.
        # Keep a bounded per-process replay window so direct/re-entrant
        # decrypt calls cannot accept the same authenticated packet twice.
        self._seen_packets: set[tuple[str, str, str]] = set()
        self._seen_packet_order: list[tuple[str, str, str]] = []
        self._replay_lock = threading.Lock()
        self._seen_packet_cap = 4096
        self._audit: list[dict[str, Any]] = []
        self._audit_seq = 0
        self._private: Any = None
        self._unavailable = False
        try:
            (
                x_private, _x_public, _aesgcm, _hkdf, _hashes,
                _encoding, _pub_format,
            ) = _load_crypto()
            if private_key_bytes is None:
                self._private = x_private.generate()
            elif isinstance(private_key_bytes, (bytes, bytearray)) and len(private_key_bytes) == 32:
                self._private = x_private.from_private_bytes(bytes(private_key_bytes))
            else:
                raise ValueError("bad_e2e_private_key")
        except Exception:  # noqa: BLE001 - fail closed, never plaintext
            self._private = None
            self._unavailable = True

    # -- identity -----------------------------------------------------------

    def available(self) -> bool:
        return self._private is not None and not self._unavailable

    def _public_raw(self) -> bytes:
        if self._private is None:
            return b""
        _xp, _xpub, _aes, _hkdf, _hashes, encoding, pub_format = _load_crypto()
        return self._private.public_key().public_bytes(
            encoding.Raw, pub_format.Raw
        )

    def public_key_b64(self) -> str:
        """Shareable public key (the ONLY key material that may leave)."""
        if not self.available():
            return ""
        try:
            return base64.b64encode(self._public_raw()).decode("ascii")
        except Exception:  # noqa: BLE001
            return ""

    def local_fingerprint(self) -> str:
        raw = self._public_raw() if self.available() else b""
        return _fingerprint(raw) if raw else ""

    def peer_fingerprint(self, peer_jumi: Any) -> str:
        raw = self._peer_raw(peer_jumi)
        return _fingerprint(raw) if raw else ""

    def _peer_raw(self, peer_jumi: Any) -> bytes:
        pinned = self._peers.get(_clean_id(peer_jumi), "")
        if not pinned:
            return b""
        try:
            raw = base64.b64decode(pinned, validate=True)
        except Exception:  # noqa: BLE001
            return b""
        return raw if len(raw) == 32 else b""

    def status_dict(self) -> dict[str, Any]:
        """Content-free status: fingerprints only, never key bytes."""
        return {
            "configured": True,
            "available": self.available(),
            "local_fingerprint": self.local_fingerprint(),
            "peers": [
                {
                    "peer_jumi": peer,
                    "fingerprint": self.peer_fingerprint(peer),
                }
                for peer in sorted(self._peers)
            ],
        }

    # -- audit (metadata only: ids/flow/msg/reason, never content) ----------

    def _now(self) -> float:
        try:
            return float(self._clock())
        except Exception:  # noqa: BLE001
            return time.time()

    def _record_audit(
        self, kind: str, *, peer_jumi: str = "", project_id: str = "",
        flow_id: str = "", pairing_id: str = "", msg_id: str = "",
        reason: str = "",
    ) -> None:
        self._audit_seq += 1
        self._audit.append(
            {
                "seq": self._audit_seq,
                "kind": kind,
                "peer_jumi": _clean_id(peer_jumi),
                "project_id": _clean_id(project_id),
                "flow_id": _clean_id(flow_id),
                "pairing_id": _clean_id(pairing_id),
                "msg_id": _clean_id(msg_id),
                "reason": _clean_id(reason),
                "at": self._now(),
            }
        )
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(event) for event in self._audit]

    # -- pinning --------------------------------------------------------------

    def register_peer(self, peer_jumi: Any, public_key_b64: Any) -> tuple[bool, str]:
        peer = _clean_id(peer_jumi)
        if not peer or peer == self.local_jumi:
            return False, "bad_peer_jumi"
        if not self.available():
            return False, "e2e_unavailable"
        if not isinstance(public_key_b64, str):
            return False, "bad_peer_key"
        try:
            raw = base64.b64decode(public_key_b64.strip(), validate=True)
        except Exception:  # noqa: BLE001
            return False, "bad_peer_key"
        if len(raw) != 32:
            return False, "bad_peer_key"
        # Validate it really is an X25519 public key before pinning.
        try:
            _xp, x_public, _aes, _hkdf, _hashes, _enc, _fmt = _load_crypto()
            x_public.from_public_bytes(raw)
        except Exception:  # noqa: BLE001
            return False, "bad_peer_key"
        pinned = self._peers.get(peer, "")
        encoded = base64.b64encode(raw).decode("ascii")
        if pinned:
            if pinned == encoded:
                return True, "ok"
            self._record_audit(
                "peer_key_rejected", peer_jumi=peer, reason="peer_key_changed"
            )
            return False, "peer_key_changed"
        self._peers[peer] = encoded
        self._record_audit("peer_key_registered", peer_jumi=peer)
        return True, "ok"

    def revoke_peer(self, peer_jumi: Any) -> bool:
        peer = _clean_id(peer_jumi)
        if peer not in self._peers:
            return False
        del self._peers[peer]
        for key in [k for k in self._session_keys if k[0] == peer]:
            del self._session_keys[key]
        self._record_audit("peer_key_revoked", peer_jumi=peer)
        return True

    # -- grants (existing ledger semantics, nothing invented) ------------------

    def _grant_ok(self, project_id: str, actor: str, action: str) -> bool:
        if self._ledger is None:
            return False
        checker = getattr(self._ledger, "can_collaborate", None)
        if not callable(checker):
            return False
        try:
            return bool(checker(project_id, actor, action))
        except Exception:  # noqa: BLE001 - a faulty ledger denies
            return False

    # -- session keys ----------------------------------------------------------

    def _session_key(self, peer_jumi: str) -> bytes:
        raw = self._peer_raw(peer_jumi)
        if not raw or self._private is None:
            raise ValueError("e2e_unavailable")
        cache_key = (peer_jumi, _fingerprint(raw))
        cached = self._session_keys.get(cache_key)
        if cached is not None:
            return cached
        _xp, x_public, _aes, hkdf_cls, hashes, _enc, _fmt = _load_crypto()
        shared = self._private.exchange(x_public.from_public_bytes(raw))
        low, high = sorted([self.local_jumi, peer_jumi])
        info = _canonical(
            {"v": PACKET_VERSION, "alg": E2E_ALGORITHM, "a": low, "b": high}
        )
        key = hkdf_cls(
            algorithm=hashes.SHA256(), length=32, salt=None, info=info
        ).derive(shared)
        self._session_keys[cache_key] = key
        return key

    # -- encrypt / decrypt -------------------------------------------------------

    def encrypt_text(
        self, text: Any, *, recipient_jumi: Any, flow_id: Any,
        pairing_id: Any, msg_id: Any, project_id: Any,
    ) -> tuple[dict[str, Any] | None, str]:
        recipient = _clean_id(recipient_jumi)
        flow = _clean_id(flow_id)
        pairing = _clean_id(pairing_id)
        msg = _clean_id(msg_id)
        project = _clean_id(project_id)
        meta = {
            "peer_jumi": recipient, "project_id": project,
            "flow_id": flow, "pairing_id": pairing, "msg_id": msg,
        }
        if (
            not recipient or recipient == self.local_jumi or not flow
            or not pairing or not msg or not project
        ):
            self._record_audit("e2e_encrypt_failed", reason="bad_e2e_context", **meta)
            return None, "bad_e2e_context"
        if not isinstance(text, str):
            self._record_audit("e2e_encrypt_failed", reason="bad_text", **meta)
            return None, "bad_text"
        plain = text.encode("utf-8")
        if len(plain) > MAX_PLAINTEXT_BYTES:
            self._record_audit("e2e_encrypt_failed", reason="text_too_large", **meta)
            return None, "text_too_large"
        if not self.available():
            self._record_audit("e2e_encrypt_failed", reason="e2e_unavailable", **meta)
            return None, "e2e_unavailable"
        if not self._peer_raw(recipient):
            self._record_audit("e2e_encrypt_failed", reason="peer_key_missing", **meta)
            return None, "peer_key_missing"
        if not (
            self._grant_ok(project, self.local_jumi, "write")
            and self._grant_ok(project, recipient, "read")
        ):
            self._record_audit("e2e_encrypt_failed", reason="e2e_not_granted", **meta)
            return None, "e2e_not_granted"
        try:
            _xp, _xpub, aesgcm_cls, _hkdf, _hashes, _enc, _fmt = _load_crypto()
            nonce = os.urandom(12)
            aad = _aad(
                flow_id=flow, pairing_id=pairing, sender_jumi=self.local_jumi,
                recipient_jumi=recipient, msg_id=msg, project_id=project,
            )
            ciphertext = aesgcm_cls(self._session_key(recipient)).encrypt(
                nonce, plain, aad
            )
        except Exception:  # noqa: BLE001 - fail closed, generic reason
            self._record_audit("e2e_encrypt_failed", reason="e2e_unavailable", **meta)
            return None, "e2e_unavailable"
        # peer_pub_fp is the SENDER's public-key fingerprint: the
        # receiver checks it against its pinned key for the sender.
        packet = {
            "jumi_e2e": 1,
            "v": PACKET_VERSION,
            "alg": E2E_ALGORITHM,
            "msg_id": msg,
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ct": base64.b64encode(ciphertext).decode("ascii"),
            "peer_pub_fp": self.local_fingerprint(),
        }
        self._record_audit("e2e_encrypted", **meta)
        return packet, "ok"

    def decrypt_packet(
        self, packet: Any, *, sender_jumi: Any, recipient_jumi: Any,
        flow_id: Any, pairing_id: Any, msg_id: Any, project_id: Any,
    ) -> tuple[str | None, str]:
        sender = _clean_id(sender_jumi)
        recipient = _clean_id(recipient_jumi)
        flow = _clean_id(flow_id)
        pairing = _clean_id(pairing_id)
        msg = _clean_id(msg_id)
        project = _clean_id(project_id)
        meta = {
            "peer_jumi": sender, "project_id": project,
            "flow_id": flow, "pairing_id": pairing, "msg_id": msg,
        }

        def _fail(reason: str) -> tuple[None, str]:
            # One generic reason leaves the chat: callers cannot probe
            # WHICH check failed. The audit reason stays local metadata.
            self._record_audit("e2e_decrypt_failed", reason=reason, **meta)
            return None, "e2e_decrypt_failed"

        if (
            not sender or sender == self.local_jumi or recipient != self.local_jumi
            or not flow or not pairing or not msg or not project
        ):
            return _fail("bad_e2e_context")
        if not isinstance(packet, dict) or set(packet.keys()) != _PACKET_FIELDS:
            return _fail("bad_packet")
        if (
            packet.get("jumi_e2e") != 1
            or packet.get("v") != PACKET_VERSION
            or packet.get("alg") != E2E_ALGORITHM
            or packet.get("msg_id") != msg
        ):
            return _fail("bad_packet")
        if not self.available():
            return _fail("e2e_unavailable")
        pinned_raw = self._peer_raw(sender)
        if not pinned_raw:
            return _fail("peer_key_missing")
        if packet.get("peer_pub_fp") != _fingerprint(pinned_raw):
            return _fail("peer_key_mismatch")
        if not (
            self._grant_ok(project, sender, "write")
            and self._grant_ok(project, self.local_jumi, "read")
        ):
            return _fail("e2e_not_granted")
        replay_key = (sender, pairing, msg)
        try:
            nonce = base64.b64decode(str(packet["nonce"]), validate=True)
            ciphertext = base64.b64decode(str(packet["ct"]), validate=True)
            if len(nonce) != 12 or not ciphertext or len(ciphertext) > MAX_PLAINTEXT_BYTES + 16:
                return _fail("bad_packet")
            _xp, _xpub, aesgcm_cls, _hkdf, _hashes, _enc, _fmt = _load_crypto()
            aad = _aad(
                flow_id=flow, pairing_id=pairing, sender_jumi=sender,
                recipient_jumi=recipient, msg_id=msg, project_id=project,
            )
            # Hold the lock through authentication so concurrent copies
            # cannot both pass the replay check. Failed/tampered packets do
            # not consume the message id.
            with self._replay_lock:
                if replay_key in self._seen_packets:
                    return _fail("replayed_packet")
                plain = aesgcm_cls(self._session_key(sender)).decrypt(
                    nonce, ciphertext, aad
                )
                if len(plain) > MAX_PLAINTEXT_BYTES:
                    return _fail("bad_packet")
                decoded = plain.decode("utf-8")
                self._seen_packets.add(replay_key)
                self._seen_packet_order.append(replay_key)
                if len(self._seen_packet_order) > self._seen_packet_cap:
                    expired = self._seen_packet_order.pop(0)
                    self._seen_packets.discard(expired)
            return decoded, "ok"
        except Exception:  # noqa: BLE001 - wrong key/tamper/AAD: fail closed
            return _fail("e2e_decrypt_failed")

    # -- host snapshot (public pins + audit only, NEVER the private key) --------

    def export_pins(self) -> dict[str, Any]:
        """Slice 83: public-pins-only snapshot section for the host.

        Carries the local fingerprint (identity binding) + pinned
        peer PUBLIC keys. Never the private key, never packet or
        entry content; audit stays in memory/export_state only.
        """
        return {
            "version": 1,
            "local_jumi": self.local_jumi,
            "local_fingerprint": self.local_fingerprint(),
            "peers": dict(self._peers),
        }

    def restore_pins(self, state: Any) -> bool:
        """Slice 83: restore validated public pins, validate-then-swap.

        Fails closed (False, current pins untouched) when the section
        is malformed, names another local identity, binds a different
        local fingerprint, or would silently change an already-pinned
        peer key. A changed pin still needs revoke + re-register.
        """
        try:
            clean = validate_peer_pins_state(state)
        except Exception:  # noqa: BLE001 - malformed section
            return False
        if clean["local_jumi"] != self.local_jumi:
            return False
        mine = self.local_fingerprint()
        bound = clean["local_fingerprint"]
        if mine and bound and mine != bound:
            return False
        for peer, encoded in clean["peers"].items():
            pinned = self._peers.get(peer, "")
            if pinned and pinned != encoded:
                return False
        self._peers.update(clean["peers"])
        self._record_audit("peer_pins_restored", reason=str(len(clean["peers"])))
        return True

    def export_state(self) -> dict[str, Any]:
        return {
            "version": 1,
            "local_jumi": self.local_jumi,
            "peers": dict(self._peers),
            "audit": [dict(event) for event in self._audit],
        }

    @classmethod
    def import_state(
        cls, state: Any, ledger: Any = None, *,
        clock: Callable[[], float] | None = None,
        private_key_bytes: Any = None,
        audit_cap: int = 1000,
    ) -> "PeerE2EBook":
        """Rebuild pins/audit. The SAME identity needs the host to
        supply `private_key_bytes` again; without it a fresh keypair
        is generated and old packets will no longer decrypt."""
        if not isinstance(state, dict) or state.get("version") != 1:
            raise ValueError("bad_peer_e2e_state")
        peers = state.get("peers")
        audit = state.get("audit")
        if not isinstance(peers, dict) or not isinstance(audit, list):
            raise ValueError("bad_peer_e2e_state")
        book = cls(
            state.get("local_jumi"), private_key_bytes=private_key_bytes,
            ledger=ledger, clock=clock, audit_cap=audit_cap,
        )
        for peer, encoded in peers.items():
            ok, _reason = book.register_peer(peer, encoded)
            if not ok:
                raise ValueError("bad_peer_e2e_state")
        clean_audit: list[dict[str, Any]] = []
        for event in audit:
            if not isinstance(event, dict):
                raise ValueError("bad_peer_e2e_state")
            clean_audit.append(
                {
                    "seq": int(event.get("seq") or len(clean_audit) + 1),
                    "kind": _clean_id(event.get("kind")),
                    "peer_jumi": _clean_id(event.get("peer_jumi")),
                    "project_id": _clean_id(event.get("project_id")),
                    "flow_id": _clean_id(event.get("flow_id")),
                    "pairing_id": _clean_id(event.get("pairing_id")),
                    "msg_id": _clean_id(event.get("msg_id")),
                    "reason": _clean_id(event.get("reason")),
                    "at": float(event.get("at") or 0.0),
                }
            )
        book._audit = clean_audit[-book._audit_cap:]
        book._audit_seq = max([e["seq"] for e in book._audit], default=0)
        return book

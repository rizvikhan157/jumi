"""Signed-envelope pairing book (beast slice 58) - manual handoff only.

Implements the slice-57 design (`docs/OPEN_SOURCE_REUSE_AUDIT.md`,
"Slice 57"): ONE MVP channel, manual QR/code handoff of signed
envelopes (the same envelope travels as copied/file text for long
entries). No sockets, no discovery, no relay, no server, no account:
stdlib `hmac`/`hashlib`/`json` only, and no manifest permission
arrives with this module (the QR scanning UI and its CAMERA
permission stay a later, separate slice).

Rules enforced here (the slice-57 invariants):

  * Default deny. Pairing needs explicit local approval on BOTH
    sides (invite -> accept -> confirm) before a pairing exists, and
    pairing establishes identity + permission scope only - it grants
    nothing. Project grants stay separate ledger grants, mirrored
    through `NetworkPermissionLedger.import_grant` and re-checked on
    the receiving books before any write.
  * The pairing secret is SHA-256(nonce A + nonce B + both jumi ids
    + pairing id). Audits and public records carry only a SHA-256
    fingerprint prefix - never a nonce, secret or body. The secret
    itself lives only in this book (and, when a host supplies one,
    in the host's own shared-books snapshot file) so a reopened book
    can keep signing; it never leaves through a return value.
  * Every later message is one signed envelope: canonical JSON with
    fields `v`, `msg_id`, `pairing_id`, `seq` (per-sender monotonic),
    `kind`, `sender_jumi`, `recipient_jumi`, `project_id`,
    `flow_id_hint`, `issued_at_epoch`, `expires_at_epoch`, `body`,
    `sig`. `sig` is HMAC-SHA256 over the canonical JSON without
    `sig`, verified with `hmac.compare_digest`. Expiry is
    host-supplied epoch seconds; expired, tampered, wrong-pairing,
    wrong-recipient or replayed envelopes are rejected
    content-free. Out-of-order is fail-closed (`out_of_order`): the
    sender re-presents envelopes in order - no buffering state.
  * Envelope kinds map onto the shipped single-device operations;
    the receiver re-checks locally and importing never skips a gate.
    Only PROJECT-scope sync bodies traverse (enforced at the maker
    in `orchestrator.py`, re-checked by the flow importer).

RAM + host snapshot only, like the other books. Timestamps are
host-supplied epoch seconds (the one clock comparable across two
devices); the shipped monotonic flow/ledger TTLs stay local.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
import time
from dataclasses import dataclass, replace
from typing import Any, Callable

ENVELOPE_VERSION = 1

PAIR_INVITE = "pair_invite"
PAIR_ACCEPT = "pair_accept"
PAIR_CONFIRM = "pair_confirm"

ENVELOPE_KINDS = frozenset(
    {
        PAIR_INVITE,
        PAIR_ACCEPT,
        PAIR_CONFIRM,
        "invite",
        "check",
        "check_result",
        "approve",
        "decline",
        "create",
        "grant",
        "sync",
        "revoke",
        "revoke_grant",
        "forget",
    }
)

_HANDSHAKE_UNSIGNED = frozenset({PAIR_INVITE, PAIR_ACCEPT})

_STATE_PENDING = "pending"
_STATE_PAIRED = "paired"
_STATE_DECLINED = "declined"
_STATE_EXPIRED = "expired"
_STATE_REVOKED = "revoked"
_STATES = frozenset(
    {_STATE_PENDING, _STATE_PAIRED, _STATE_DECLINED, _STATE_EXPIRED, _STATE_REVOKED}
)

_ENVELOPE_FIELDS = frozenset(
    {
        "v", "msg_id", "pairing_id", "seq", "kind", "sender_jumi",
        "recipient_jumi", "project_id", "flow_id_hint",
        "issued_at_epoch", "expires_at_epoch", "body", "sig",
    }
)

_FINGERPRINT_PREFIX = 16
_SEEN_CAP_DEFAULT = 512


def _clean_id(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _finite_epoch(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _fingerprint(secret: bytes) -> str:
    return hashlib.sha256(secret).hexdigest()[:_FINGERPRINT_PREFIX]


def derive_pairing_secret(
    nonce_a: str, nonce_b: str, initiator_jumi: str,
    responder_jumi: str, pairing_id: str,
) -> bytes:
    """SHA-256(nonce A + nonce B + both jumi ids + pairing id)."""
    material = "|".join(
        [
            _clean_id(nonce_a),
            _clean_id(nonce_b),
            _clean_id(initiator_jumi),
            _clean_id(responder_jumi),
            _clean_id(pairing_id),
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).digest()


@dataclass(frozen=True)
class PairingRecord:
    """One pairing from this device's side. Public views never carry
    the secret or either nonce - only the fingerprint prefix."""

    pairing_id: str
    initiator_jumi: str
    responder_jumi: str
    local_jumi: str
    peer_jumi: str
    state: str = _STATE_PENDING
    secret_fingerprint: str = ""
    expires_at_epoch: float | None = None
    created_at_epoch: float = 0.0
    # Book-internal only (never in audits/returns): the derived secret
    # and, while pending, the initiator nonce still to be combined.
    _secret_hex: str = ""
    _pending_nonce_a: str = ""

    def public_dict(self) -> dict[str, Any]:
        return {
            "pairing_id": self.pairing_id,
            "initiator_jumi": self.initiator_jumi,
            "responder_jumi": self.responder_jumi,
            "local_jumi": self.local_jumi,
            "peer_jumi": self.peer_jumi,
            "state": self.state,
            "secret_fingerprint": self.secret_fingerprint,
            "expires_at_epoch": self.expires_at_epoch,
            "created_at_epoch": self.created_at_epoch,
        }

    def export_dict(self) -> dict[str, Any]:
        """Snapshot form (host file only - carries the secret so a
        reopened book can keep signing; audits never see this)."""
        data = self.public_dict()
        data["secret_hex"] = self._secret_hex
        data["pending_nonce_a"] = self._pending_nonce_a
        return data


class PairingBook:
    """RAM pairing + envelope book for one device. Fails closed."""

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        audit_cap: int = 1000,
        seen_cap: int = _SEEN_CAP_DEFAULT,
    ) -> None:
        self._clock = clock or time.time
        self._audit_cap = max(1, int(audit_cap))
        self._seen_cap = max(1, int(seen_cap))
        self._records: dict[str, PairingRecord] = {}
        # (pairing_id, sender) -> next expected seq (starts at 1;
        # handshake envelopes ride seq 0 and are never sequenced).
        self._next_seq: dict[tuple[str, str], int] = {}
        self._seen: dict[str, list[str]] = {}
        self._pair_seq = 0
        self._audit: list[dict[str, Any]] = []
        self._audit_seq = 0

    def _now(self, now_epoch: float | None) -> float:
        if now_epoch is None:
            return float(self._clock())
        return float(now_epoch)

    def _record_audit(self, kind: str, record: PairingRecord, actor: str, at: float) -> None:
        self._audit_seq += 1
        self._audit.append(
            {
                "seq": self._audit_seq,
                "kind": kind,
                "pairing_id": record.pairing_id,
                "actor": actor,
                "local_jumi": record.local_jumi,
                "peer_jumi": record.peer_jumi,
                "state": record.state,
                "secret_fingerprint": record.secret_fingerprint,
                "at": at,
            }
        )
        while len(self._audit) > self._audit_cap:
            del self._audit[0]

    def _save(self, record: PairingRecord) -> PairingRecord:
        self._records[record.pairing_id] = record
        return record

    def _apply_expiry(self, record: PairingRecord, now: float) -> PairingRecord:
        if record.state != _STATE_PENDING:
            return record
        if record.expires_at_epoch is None or record.expires_at_epoch > now:
            return record
        updated = replace(record, state=_STATE_EXPIRED)
        self._save(updated)
        self._record_audit("pairing_expired", updated, updated.local_jumi, now)
        return updated

    def get_record(self, pairing_id: Any, *, now_epoch: float | None = None) -> PairingRecord | None:
        record = self._records.get(_clean_id(pairing_id))
        if record is None:
            return None
        return self._apply_expiry(record, self._now(now_epoch))

    def find_pairing(self, local_jumi: Any, peer_jumi: Any, *, now_epoch: float | None = None) -> PairingRecord | None:
        local = _clean_id(local_jumi)
        peer = _clean_id(peer_jumi)
        if not local or not peer or local == peer:
            return None
        for pairing_id in list(self._records.keys()):
            record = self.get_record(pairing_id, now_epoch=now_epoch)
            if record is not None and record.local_jumi == local and record.peer_jumi == peer:
                return record
        return None

    # -- slice 100: pairing SAS (short authentication string) --------------
    def sas_code(self, pairing_id: Any) -> str:
        """Slice 100: 6-digit SAS for one pairing, or "" fail-closed.

        Both sides derive the same pairing secret during the
        handshake, so both derive the same code without either side
        sending it anywhere: the owner reads the code on one Jumi
        and types/confirms it on the other (Bluetooth-style SAS
        comparison). The code is HMAC over the pairing id under the
        pairing secret, reduced to 6 digits. Only the code ever
        leaves this book - never the secret, never a nonce. A
        pairing with no derived secret yet (invite still pending)
        honestly returns "".
        """
        record = self.get_record(pairing_id)
        if (
            record is None or not record._secret_hex
            or record.state in (_STATE_EXPIRED, _STATE_DECLINED, _STATE_REVOKED)
        ):
            return ""
        try:
            secret = bytes.fromhex(record._secret_hex)
        except ValueError:
            return ""
        digest = hmac.new(
            secret,
            f"jumi-pairing-sas-v1:{record.pairing_id}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return f"{int.from_bytes(digest[:4], 'big') % 1_000_000:06d}"

    def sas_code_for_peer(
        self, local_jumi: Any, peer_jumi: Any
    ) -> tuple[str, str]:
        """(pairing_id, sas_code) for the local<->peer pairing.

        Pairing id is "" when no such pairing exists; the code is
        "" until that pairing has derived its secret.
        """
        record = self.find_pairing(local_jumi, peer_jumi)
        if record is None:
            return "", ""
        return record.pairing_id, self.sas_code(record.pairing_id)

    def records(self) -> list[PairingRecord]:
        return list(self._records.values())

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(event) for event in self._audit]

    # -- handshake ---------------------------------------------------------
    # pair_invite (nonce A, expiry) -> pair_accept (nonce B) ->
    # pair_confirm (signed). The first two are unsigned bootstrap -
    # the shared secret cannot exist yet; pair_confirm and every
    # later envelope are HMAC-signed with the derived secret.

    def fresh_pairing_id(self) -> str:
        self._pair_seq += 1
        return f"pair-{self._pair_seq}-{secrets.token_hex(3)}"

    @staticmethod
    def fresh_nonce() -> str:
        return secrets.token_hex(16)

    def begin_invite(
        self, local_jumi: Any, peer_jumi: Any, pairing_id: Any,
        nonce_a: Any, expires_at_epoch: Any, *, now_epoch: float | None = None,
    ) -> tuple[PairingRecord | None, str]:
        local = _clean_id(local_jumi)
        peer = _clean_id(peer_jumi)
        pid = _clean_id(pairing_id)
        nonce = _clean_id(nonce_a)
        expires = _finite_epoch(expires_at_epoch)
        now = self._now(now_epoch)
        if not pid or not nonce:
            return None, "pairing_id_required"
        if not local or not peer or local == peer:
            return None, "peer_required"
        if expires is None or expires <= now:
            return None, "bad_expiry"
        if pid in self._records:
            return None, "pairing_exists"
        record = PairingRecord(
            pairing_id=pid, initiator_jumi=local, responder_jumi=peer,
            local_jumi=local, peer_jumi=peer, state=_STATE_PENDING,
            expires_at_epoch=expires, created_at_epoch=now,
            _pending_nonce_a=nonce,
        )
        self._save(record)
        self._record_audit("pairing_invite_created", record, local, now)
        return record, "ok"

    def accept_invite(
        self, local_jumi: Any, initiator_jumi: Any, pairing_id: Any,
        nonce_a: Any, nonce_b: Any, expires_at_epoch: Any,
        *, now_epoch: float | None = None,
    ) -> tuple[PairingRecord | None, str]:
        local = _clean_id(local_jumi)
        initiator = _clean_id(initiator_jumi)
        pid = _clean_id(pairing_id)
        nonce_a_clean = _clean_id(nonce_a)
        nonce_b_clean = _clean_id(nonce_b)
        expires = _finite_epoch(expires_at_epoch)
        now = self._now(now_epoch)
        if not pid or not nonce_a_clean or not nonce_b_clean:
            return None, "pairing_id_required"
        if not local or not initiator or local == initiator:
            return None, "peer_required"
        if expires is None or expires <= now:
            return None, "expired"
        existing = self._records.get(pid)
        if existing is not None:
            existing = self._apply_expiry(existing, now)
            if existing.state == _STATE_EXPIRED:
                return None, "expired"
            return None, "pairing_exists"
        secret = derive_pairing_secret(nonce_a_clean, nonce_b_clean, initiator, local, pid)
        record = PairingRecord(
            pairing_id=pid, initiator_jumi=initiator, responder_jumi=local,
            local_jumi=local, peer_jumi=initiator, state=_STATE_PENDING,
            secret_fingerprint=_fingerprint(secret),
            expires_at_epoch=expires, created_at_epoch=now,
            _secret_hex=secret.hex(),
        )
        self._save(record)
        self._record_audit("pairing_accept_created", record, local, now)
        return record, "ok"

    def confirm_local(
        self, pairing_id: Any, nonce_b: Any, responder_jumi: Any,
        *, now_epoch: float | None = None,
    ) -> tuple[PairingRecord | None, str]:
        """Initiator side: fold nonce B in, mark paired, emit confirm."""
        pid = _clean_id(pairing_id)
        now = self._now(now_epoch)
        record = self.get_record(pid, now_epoch=now)
        if record is None:
            return None, "unknown_pairing"
        if record.state == _STATE_EXPIRED:
            return None, "expired"
        if record.state != _STATE_PENDING:
            return None, "pairing_not_pending"
        if _clean_id(responder_jumi) != record.peer_jumi:
            return None, "wrong_peer"
        nonce_b_clean = _clean_id(nonce_b)
        if not nonce_b_clean or not record._pending_nonce_a:
            return None, "pairing_id_required"
        secret = derive_pairing_secret(
            record._pending_nonce_a, nonce_b_clean,
            record.initiator_jumi, record.responder_jumi, pid,
        )
        updated = replace(
            record, state=_STATE_PAIRED,
            secret_fingerprint=_fingerprint(secret),
            _secret_hex=secret.hex(), _pending_nonce_a="",
        )
        self._save(updated)
        self._record_audit("pairing_paired", updated, updated.local_jumi, now)
        return updated, "ok"

    def mark_paired_by_confirm(
        self, pairing_id: Any, *, now_epoch: float | None = None
    ) -> tuple[PairingRecord | None, str]:
        """Responder side: signed pair_confirm verified by the caller."""
        pid = _clean_id(pairing_id)
        now = self._now(now_epoch)
        record = self.get_record(pid, now_epoch=now)
        if record is None:
            return None, "unknown_pairing"
        if record.state == _STATE_EXPIRED:
            return None, "expired"
        if record.state == _STATE_PAIRED:
            return record, "ok"
        if record.state != _STATE_PENDING or not record._secret_hex:
            return None, "pairing_not_pending"
        updated = replace(record, state=_STATE_PAIRED)
        self._save(updated)
        self._record_audit("pairing_paired", updated, updated.local_jumi, now)
        return updated, "ok"

    def decline_pairing(
        self, pairing_id: Any, *, now_epoch: float | None = None
    ) -> tuple[PairingRecord | None, str]:
        pid = _clean_id(pairing_id)
        now = self._now(now_epoch)
        record = self.get_record(pid, now_epoch=now)
        if record is None:
            return None, "unknown_pairing"
        if record.state != _STATE_PENDING:
            return None, "pairing_not_pending"
        updated = replace(record, state=_STATE_DECLINED)
        self._save(updated)
        self._record_audit("pairing_declined", updated, updated.local_jumi, now)
        return updated, "ok"

    def peek_next_seq(self, record: PairingRecord) -> int:
        """Next application seq for this record, without assigning it.

        Slice 69: the E2E layer binds its AAD to the envelope msg_id
        BEFORE `make_envelope` assigns the sequence, so the maker
        peeks the exact seq `make_envelope` is about to use
        (`{pairing_id}:{local_jumi}:{seq}`). Handshake envelopes
        ride seq 0 and are unaffected. Returns 0 for a missing
        record (fail-closed at the caller).
        """
        if record is None:
            return 0
        return int(
            self._next_seq.get((record.pairing_id, record.local_jumi), 1)
        )

    # -- envelopes ----------------------------------------------------------

    @staticmethod
    def _sign(secret_hex: str, payload: dict[str, Any]) -> str:
        secret = bytes.fromhex(secret_hex)
        return hmac.new(secret, _canonical(payload), hashlib.sha256).hexdigest()

    def _signable(self, envelope: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in envelope.items() if k != "sig"}

    def make_handshake_envelope(
        self, record: PairingRecord, kind: str, body: dict[str, Any],
        *, now_epoch: float | None = None,
    ) -> dict[str, Any]:
        """Unsigned bootstrap envelope (pair_invite / pair_accept)."""
        now = self._now(now_epoch)
        expires = record.expires_at_epoch if record.expires_at_epoch is not None else now + 600.0
        return {
            "v": ENVELOPE_VERSION,
            "msg_id": f"{kind}-{record.pairing_id}",
            "pairing_id": record.pairing_id,
            "seq": 0,
            "kind": kind,
            "sender_jumi": record.local_jumi,
            "recipient_jumi": record.peer_jumi,
            "project_id": "",
            "flow_id_hint": "",
            "issued_at_epoch": now,
            "expires_at_epoch": expires,
            "body": dict(body),
            "sig": "",
        }

    def make_confirm_envelope(
        self, record: PairingRecord, *, now_epoch: float | None = None
    ) -> dict[str, Any]:
        """Signed pair_confirm (initiator -> responder, both paired)."""
        now = self._now(now_epoch)
        expires = record.expires_at_epoch if record.expires_at_epoch is not None else now + 600.0
        envelope: dict[str, Any] = {
            "v": ENVELOPE_VERSION,
            "msg_id": f"pair_confirm-{record.pairing_id}",
            "pairing_id": record.pairing_id,
            "seq": 0,
            "kind": PAIR_CONFIRM,
            "sender_jumi": record.local_jumi,
            "recipient_jumi": record.peer_jumi,
            "project_id": "",
            "flow_id_hint": "",
            "issued_at_epoch": now,
            "expires_at_epoch": expires,
            "body": {},
            "sig": "",
        }
        envelope["sig"] = self._sign(record._secret_hex, self._signable(envelope))
        return envelope

    def make_envelope(
        self,
        record: PairingRecord,
        kind: str,
        body: dict[str, Any],
        *,
        project_id: str = "",
        flow_id_hint: str = "",
        ttl_seconds: float = 600.0,
        now_epoch: float | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """One signed application envelope. Paired records only.

        Assigns the next per-sender sequence. The caller must persist
        the book after a successful make (or the sequence would be
        reused after a reopen) - the bridge does this.
        """
        if record is None or record.state != _STATE_PAIRED or not record._secret_hex:
            return None, "pairing_not_paired"
        if kind not in ENVELOPE_KINDS or kind in _HANDSHAKE_UNSIGNED or kind == PAIR_CONFIRM:
            return None, "unknown_kind"
        ttl = _finite_epoch(ttl_seconds)
        if ttl is None or ttl <= 0:
            return None, "bad_expiry"
        now = self._now(now_epoch)
        key = (record.pairing_id, record.local_jumi)
        seq = self._next_seq.get(key, 1)
        envelope: dict[str, Any] = {
            "v": ENVELOPE_VERSION,
            "msg_id": f"{record.pairing_id}:{record.local_jumi}:{seq}",
            "pairing_id": record.pairing_id,
            "seq": seq,
            "kind": kind,
            "sender_jumi": record.local_jumi,
            "recipient_jumi": record.peer_jumi,
            "project_id": _clean_id(project_id),
            "flow_id_hint": _clean_id(flow_id_hint),
            "issued_at_epoch": now,
            "expires_at_epoch": now + ttl,
            "body": dict(body),
            "sig": "",
        }
        envelope["sig"] = self._sign(record._secret_hex, self._signable(envelope))
        self._next_seq[key] = seq + 1
        self._record_audit("envelope_made", record, record.local_jumi, now)
        return envelope, "ok"

    @staticmethod
    def envelope_to_text(envelope: dict[str, Any]) -> str:
        """Canonical JSON text - the QR/file handoff payload."""
        return json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @staticmethod
    def parse_envelope(raw: Any) -> tuple[dict[str, Any] | None, str]:
        if isinstance(raw, dict):
            envelope = raw
        elif isinstance(raw, str):
            try:
                envelope = json.loads(raw)
            except (TypeError, ValueError):
                return None, "bad_envelope"
        else:
            return None, "bad_envelope"
        if not isinstance(envelope, dict):
            return None, "bad_envelope"
        if set(envelope.keys()) != set(_ENVELOPE_FIELDS):
            return None, "bad_envelope"
        if envelope.get("v") != ENVELOPE_VERSION:
            return None, "bad_envelope"
        kind = envelope.get("kind")
        if kind not in ENVELOPE_KINDS:
            return None, "unknown_kind"
        # Type discipline: ids are strings, seq is a real int, epochs
        # are finite numbers, body is a dict, sig is a string.
        for field in ("msg_id", "pairing_id", "sender_jumi", "recipient_jumi", "project_id", "flow_id_hint", "sig"):
            if not isinstance(envelope.get(field), str):
                return None, "bad_envelope"
        seq = envelope.get("seq")
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            return None, "bad_envelope"
        if _finite_epoch(envelope.get("issued_at_epoch")) is None:
            return None, "bad_envelope"
        if _finite_epoch(envelope.get("expires_at_epoch")) is None:
            return None, "bad_envelope"
        if not isinstance(envelope.get("body"), dict):
            return None, "bad_envelope"
        if not _clean_id(envelope.get("msg_id")) or not _clean_id(envelope.get("pairing_id")):
            return None, "bad_envelope"
        if not _clean_id(envelope.get("sender_jumi")) or not _clean_id(envelope.get("recipient_jumi")):
            return None, "bad_envelope"
        return envelope, "ok"

    def verify_signed_signature(self, envelope: dict[str, Any]) -> bool:
        record = self._records.get(_clean_id(envelope.get("pairing_id")))
        if record is None or not record._secret_hex:
            return False
        expected = self._sign(record._secret_hex, self._signable(envelope))
        sig = envelope.get("sig")
        if not isinstance(sig, str) or not sig:
            return False
        return hmac.compare_digest(expected, sig)

    def verify_envelope(
        self, envelope: dict[str, Any], *, now_epoch: float | None = None
    ) -> tuple[dict[str, Any] | None, str, PairingRecord | None]:
        """Full transport-layer verification. Does NOT consume.

        Order is fail-closed and content-free: pairing known, sender
        is the recorded peer, recipient is this device, not expired,
        signature valid, not replayed, sequence exactly next. The
        caller consumes (see `consume`) once verification passes.
        """
        now = self._now(now_epoch)
        kind = envelope.get("kind")
        pid = _clean_id(envelope.get("pairing_id"))
        record = self.get_record(pid, now_epoch=now)
        if record is None:
            return None, "unknown_pairing", None
        if record.state == _STATE_EXPIRED:
            return None, "expired", record
        # pair_confirm is the one signed envelope allowed while the
        # responder record is still pending; everything else needs a
        # completed pairing on this side too.
        if kind == PAIR_CONFIRM:
            if record.state not in (_STATE_PENDING, _STATE_PAIRED):
                return None, "pairing_not_paired", record
        elif record.state != _STATE_PAIRED:
            return None, "pairing_not_paired", record
        if _clean_id(envelope.get("sender_jumi")) != record.peer_jumi:
            return None, "wrong_peer", record
        if _clean_id(envelope.get("recipient_jumi")) != record.local_jumi:
            return None, "wrong_recipient", record
        expires = _finite_epoch(envelope.get("expires_at_epoch"))
        if expires is None or expires < now:
            return None, "expired", record
        if not self.verify_signed_signature(envelope):
            return None, "bad_signature", record
        if kind == PAIR_CONFIRM:
            return envelope, "ok", record
        msg_id = _clean_id(envelope.get("msg_id"))
        if msg_id in self._seen.get(pid, []):
            return None, "replayed", record
        expected_seq = self._next_seq.get((pid, record.peer_jumi), 1)
        if envelope.get("seq") != expected_seq:
            return None, "out_of_order", record
        return envelope, "ok", record

    def consume_envelope(self, envelope: dict[str, Any]) -> None:
        """Mark a verified envelope seen and advance its sender seq."""
        pid = _clean_id(envelope.get("pairing_id"))
        sender = _clean_id(envelope.get("sender_jumi"))
        msg_id = _clean_id(envelope.get("msg_id"))
        seen = self._seen.setdefault(pid, [])
        if msg_id and msg_id not in seen:
            seen.append(msg_id)
            while len(seen) > self._seen_cap:
                del seen[0]
        key = (pid, sender)
        seq = envelope.get("seq")
        if isinstance(seq, int) and not isinstance(seq, bool):
            self._next_seq[key] = seq + 1

    # -- snapshot ------------------------------------------------------------

    def export_state(self) -> dict[str, Any]:
        return {
            "audit_cap": self._audit_cap,
            "seen_cap": self._seen_cap,
            "pair_seq": self._pair_seq,
            "audit_seq": self._audit_seq,
            "records": [r.export_dict() for r in self._records.values()],
            "next_seq": [
                {"pairing_id": pid, "sender_jumi": sender, "next_seq": nxt}
                for (pid, sender), nxt in sorted(self._next_seq.items())
            ],
            "seen": {pid: list(ids) for pid, ids in self._seen.items()},
            "audit": [dict(event) for event in self._audit],
        }

    @classmethod
    def import_state(
        cls, state: Any, clock: Callable[[], float] | None = None
    ) -> "PairingBook":
        if not isinstance(state, dict):
            raise ValueError("bad_pairing_state")
        try:
            audit_cap = int(state["audit_cap"])
            seen_cap = int(state["seen_cap"])
            pair_seq = int(state["pair_seq"])
            audit_seq = int(state["audit_seq"])
            raw_records = state["records"]
            raw_next = state["next_seq"]
            raw_seen = state["seen"]
            raw_audit = state["audit"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("bad_pairing_state") from exc
        if audit_cap < 1 or seen_cap < 1 or pair_seq < 0 or audit_seq < 0:
            raise ValueError("bad_pairing_state")
        if not isinstance(raw_records, list) or not isinstance(raw_next, list):
            raise ValueError("bad_pairing_state")
        if not isinstance(raw_seen, dict) or not isinstance(raw_audit, list):
            raise ValueError("bad_pairing_state")
        records: dict[str, PairingRecord] = {}
        for raw in raw_records:
            if not isinstance(raw, dict):
                raise ValueError("bad_pairing_state")
            state_value = raw.get("state")
            if state_value not in _STATES:
                raise ValueError("bad_pairing_state")
            pid = _clean_id(raw.get("pairing_id"))
            if not pid or pid in records:
                raise ValueError("bad_pairing_state")
            expires = raw.get("expires_at_epoch")
            if expires is not None:
                expires = _finite_epoch(expires)
                if expires is None:
                    raise ValueError("bad_pairing_state")
            try:
                created = _finite_epoch(raw.get("created_at_epoch", 0.0))
                if created is None:
                    raise ValueError("bad_pairing_state")
                records[pid] = PairingRecord(
                    pairing_id=pid,
                    initiator_jumi=_clean_id(raw.get("initiator_jumi")),
                    responder_jumi=_clean_id(raw.get("responder_jumi")),
                    local_jumi=_clean_id(raw.get("local_jumi")),
                    peer_jumi=_clean_id(raw.get("peer_jumi")),
                    state=state_value,
                    secret_fingerprint=_clean_id(raw.get("secret_fingerprint")),
                    expires_at_epoch=expires,
                    created_at_epoch=created,
                    _secret_hex=_clean_id(raw.get("secret_hex")),
                    _pending_nonce_a=_clean_id(raw.get("pending_nonce_a")),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_pairing_state") from exc
            if not records[pid].local_jumi or not records[pid].peer_jumi:
                raise ValueError("bad_pairing_state")
        next_seq: dict[tuple[str, str], int] = {}
        for raw in raw_next:
            if not isinstance(raw, dict):
                raise ValueError("bad_pairing_state")
            pid = _clean_id(raw.get("pairing_id"))
            sender = _clean_id(raw.get("sender_jumi"))
            try:
                nxt = int(raw["next_seq"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("bad_pairing_state") from exc
            if not pid or not sender or nxt < 1:
                raise ValueError("bad_pairing_state")
            next_seq[(pid, sender)] = nxt
        seen: dict[str, list[str]] = {}
        for pid, ids in raw_seen.items():
            if not isinstance(pid, str) or not isinstance(ids, list):
                raise ValueError("bad_pairing_state")
            if not all(isinstance(x, str) for x in ids):
                raise ValueError("bad_pairing_state")
            seen[pid] = list(ids)
        audit: list[dict[str, Any]] = []
        for event in raw_audit:
            if not isinstance(event, dict):
                raise ValueError("bad_pairing_state")
            audit.append(dict(event))
        book = cls(clock=clock, audit_cap=audit_cap, seen_cap=seen_cap)
        book._records = records
        book._next_seq = next_seq
        book._seen = seen
        book._pair_seq = pair_seq
        book._audit = audit
        book._audit_seq = audit_seq
        return book

    def has_network_surface(self) -> bool:
        """Explicit, testable statement: no sockets/relay live here.

        Envelopes move only when a human carries the text between
        devices (QR display, copied text, file) - this book never
        transmits anything itself.
        """
        return False

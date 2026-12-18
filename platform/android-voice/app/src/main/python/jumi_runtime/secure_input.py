"""Slice 70: bounded secure send box (one-time codes only, in-memory).

Owner order: a pass/code must never travel as a normal chat bubble.
This module is the Python-side core of that box. It is deliberately
narrower than a generic password vault:

  * A request exists only while a Python-side active step registers a
    one-shot consumer for it (`begin`). No pending request means no
    entry affordance anywhere: `status_dict` then reports
    `has_pending=False` and submit/cancel fail closed.
  * A pending request expires after `PENDING_TTL_SECONDS` (slice
    82). Expiry is checked lazily at every entry point against an
    injectable monotonic clock; an expired request is dropped
    through the same metadata-only audit path, calls no consumer,
    frees the single slot, and can never be submitted or cancelled
    under its old id (`request_expired`).
  * The entered value is handed to that one consumer exactly once,
    at submit time, and is retained nowhere in this box afterwards -
    not in the pending record, not in the audit trail (metadata
    only), not in any export/snapshot surface (there is none here).
    The pending record structurally has no value field at all.
  * Durable secrets are REFUSED (`no_secure_custody`) in the shipped
    state. Slice 95 adapted: a durable secret may proceed only when a
    Keystore-backed custody registry is supplied, every owner
    decision is closed, and submit first stores the value through
    that backend's `put` (failing closed, consumer untouched, if
    storage fails); otherwise the refusal above stands. Audit of the
    Jumi closure at this slice found no Android Keystore-backed (or
    otherwise encrypted-at-rest, site-bound) credential custody in
    Jumi itself, and this box must not invent one or borrow custody
    from another product. A masked sheet that stored a password in
    plaintext would be worse than refusing, so durable kinds -
    including Google passwords - do not get an entry surface here.
  * Refused outright, storing nothing, whatever the kind: bank /
    credit-union / brokerage sign-in fields, non-Google email
    account passwords, and Social Security / ITIN / tax-id style
    numbers. Those steps stay the person's own on the provider site.

Nothing here is reachable from chat transcript text. The bridge
surfaces (`secure_input_status`, `submit_secure_input`,
`cancel_secure_input`) are host-invoked only, return metadata only,
and never echo the entered value back. Peer sync (slice 69 E2E or
legacy plain) never carries this value: it never enters memory,
the orchestrator, or any envelope.

No device/Pixel claim is made or implied.
"""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Callable

KIND_ONE_TIME_CODE = "one_time_code"
KIND_DURABLE_SECRET = "durable_secret"
_KINDS = (KIND_ONE_TIME_CODE, KIND_DURABLE_SECRET)

_TOUCH_TARGET_DP = 48
_MAX_META_CHARS = 200
_MAX_VALUE_CHARS = 512
# Slice 105: durable values follow the custody backend limit (4096);
# one-time codes keep the tight 512 cap.
_MAX_DURABLE_VALUE_CHARS = 4096

# Slice 82: a pending request lives at most this long. Checked
# lazily at every box entry point, so no timer thread is needed
# and tests inject a fake clock instead of sleeping.
PENDING_TTL_SECONDS = 300.0

_TAX_OR_SOCIAL_MARKERS = (
    "social security",
    "social-security",
    "social insurance",
    "social-insurance",
    "itin",
    "tax id",
    "tax-id",
    "taxpayer",
)
_BANK_MARKERS = (
    "bank",
    "credit union",
    "brokerage",
    "investment account",
)
# Non-Google mail providers / generic mail destinations. A durable
# password field for one of these is refused before custody is even
# considered; Google destinations fall through to `no_secure_custody`
# because Jumi has no custody to save them into in this slice.
_NON_GOOGLE_MAIL_MARKERS = (
    "outlook",
    "hotmail",
    "live.com",
    "yahoo",
    "icloud",
    "proton",
    "aol.",
    "zoho",
    "mail.",
    "email password",
    "e-mail password",
)


# Slice 100: fixed one-time-code targets. The target id is the whole
# authority surface (pattern adapted from an audited upstream
# fixed credential-target catalog; see
# docs/OPEN_SOURCE_REUSE_AUDIT.md, Slice 100 - no upstream code
# copied, this catalog and its wording are original Jumi code):
# a host step names a target id, never free-text label/site,
# so transcript text can never aim the secure sheet at a new
# destination. Durable secrets have no target here and stay refused
# `no_secure_custody`.
#: Slice 105 durable-secret catalog. Kind is the authority; the
#: destination is the owner-typed site (validated by classify_refusal
#: + the custody backend: bank/non-Google-mail/tax-social sites are
#: refused before any entry surface opens). Only the two closed
#: owner-decision types exist here - nothing else can be saved.
DURABLE_SECRET_TARGETS: dict[str, dict[str, str]] = {
    "site_bound_service_login": {
        "field_label": "Service password",
        "purpose": "Save this site login in the phone's secure vault (Keystore, fingerprint to unlock).",
        "submit_label": "Save login securely",
    },
    "api_key": {
        "field_label": "API key",
        "purpose": "Save this API key in the phone's secure vault (Keystore, fingerprint to unlock).",
        "submit_label": "Save API key securely",
    },
}


ONE_TIME_CODE_TARGETS: dict[str, dict[str, str]] = {
    "pairing_sas": {
        "field_label": "Pairing code",
        "destination": "other Jumi",
        "purpose": (
            "Type the 6-digit code shown on the other Jumi to "
            "verify this pairing."
        ),
        "submit_label": "Verify pairing code",
    },
}


def classify_refusal(
    field_label: Any, destination: Any, kind: Any
) -> str:
    """Return a refusal reason for a forbidden class, else "".

    Pure classification over the request *metadata* (label/site/kind)
    only - never over any entered value.
    """
    label = field_label.lower() if isinstance(field_label, str) else ""
    dest = destination.lower() if isinstance(destination, str) else ""
    text = f"{label} {dest}"
    if any(marker in text for marker in _TAX_OR_SOCIAL_MARKERS) or (
        "ssn" in label.split()
    ):
        return "refused_tax_or_social_number"
    if any(marker in text for marker in _BANK_MARKERS):
        return "refused_bank_signin"
    if kind == KIND_DURABLE_SECRET and "google" not in dest:
        if any(marker in text for marker in _NON_GOOGLE_MAIL_MARKERS):
            return "refused_non_google_email_password"
    return ""


@dataclass
class _Pending:
    request_id: str
    kind: str
    field_label: str
    destination: str
    purpose: str
    submit_label: str
    consumer: Callable[[str], Any] = field(repr=False)
    created_at: float = 0.0


class SecureInputBox:
    """Single in-memory pending secure-input request.

    One pending request at a time. The value exists only for the
    duration of the `submit` call that hands it to the registered
    one-shot consumer; this object never stores it.
    """

    def __init__(
        self, clock: Any = None,
        ttl_seconds: float = PENDING_TTL_SECONDS,
        custody: Any = None,
    ) -> None:
        self._pending: _Pending | None = None
        self._audit: list[dict[str, Any]] = []
        # Slice 95: durable secrets are allowed only when a real
        # Keystore-backed custody registry is supplied AND all owner
        # decisions are closed. Default None = shipped refusal.
        self._custody = custody
        self._clock = clock if callable(clock) else time.monotonic
        try:
            ttl = float(ttl_seconds)
        except (TypeError, ValueError):
            ttl = PENDING_TTL_SECONDS
        self._ttl_seconds = ttl if ttl > 0 else PENDING_TTL_SECONDS

    # -- lifecycle -----------------------------------------------------

    def reset(self) -> None:
        """Drop any pending request and the metadata audit trail."""
        self._pending = None
        self._audit = []

    @property
    def has_pending(self) -> bool:
        self._take_expired()
        return self._pending is not None

    def _now(self) -> float:
        try:
            return float(self._clock())
        except Exception:  # noqa: BLE001 - broken clock never extends life
            return time.monotonic()

    def _take_expired(self) -> _Pending | None:
        """Drop the pending request iff its TTL has elapsed (slice 82).

        Returns the expired record (already removed and audited
        metadata-only) or None. The consumer is never called.
        """
        pending = self._pending
        if pending is None:
            return None
        if self._now() - pending.created_at < self._ttl_seconds:
            return None
        self._pending = None
        self._record(pending, "expired", "request_expired")
        return pending

    def _record(self, pending: _Pending, outcome: str, reason: str) -> None:
        # Metadata only: ids, kind, label/site and outcome. Never a value.
        self._audit.append(
            {
                "request_id": pending.request_id,
                "kind": pending.kind,
                "field_label": pending.field_label,
                "destination": pending.destination,
                "outcome": outcome,
                "reason": reason,
            }
        )

    def audit_events(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._audit]


    def _durable_backend(self) -> Any:
        """Backend for a durable submit, or None (fail closed).

        Prefers ``custody.backend()`` on a registry; falls back to a
        custody object that itself carries ``put``. The caller still
        requires ``keystore_backed is True`` and a callable ``put``.
        """
        custody = self._custody
        if custody is None:
            return None
        backend_method = getattr(custody, "backend", None)
        if callable(backend_method):
            try:
                backend = backend_method()
            except Exception:  # noqa: BLE001 - fault fails closed
                return None
            if backend is not None:
                return backend
        if callable(getattr(custody, "put", None)):
            return custody
        return None

    # -- begin -----------------------------------------------------------

    def begin(
        self,
        kind: Any,
        field_label: Any,
        destination: Any,
        purpose: Any,
        submit_label: Any,
        consumer: Any,
    ) -> tuple[bool, str, str]:
        """Register a pending request from a real active step.

        Returns `(ok, reason, request_id)`. Refusals create nothing:
        forbidden classes are refused first, durable secrets are
        refused for lack of genuine Jumi custody, a missing consumer
        means there is no active step to apply a value to, and a
        second concurrent request is rejected rather than queued.
        An expired pending request is dropped first (slice 82), so
        its slot is free; an unexpired one still rejects a second.
        """
        self._take_expired()
        meta = (kind, field_label, destination, purpose, submit_label)
        if not all(isinstance(m, str) and m.strip() for m in meta):
            return False, "invalid_request", ""
        if any(len(str(m)) > _MAX_META_CHARS for m in meta):
            return False, "invalid_request", ""
        if kind not in _KINDS:
            return False, "unknown_kind", ""
        refusal = classify_refusal(field_label, destination, kind)
        if refusal:
            return False, refusal, ""
        if kind == KIND_DURABLE_SECRET:
            # Slice 95: durable secrets need a real Keystore-backed
            # custody registry AND all owner decisions closed. The
            # shipped box passes custody=None, so this stays the
            # honest refusal `no_secure_custody`.
            from .secure_custody import durable_allowed
            if not durable_allowed(self._custody):
                return False, "no_secure_custody", ""
        if not callable(consumer):
            return False, "no_active_step", ""
        if self._pending is not None:
            return False, "already_pending", ""
        pending = _Pending(
            request_id=f"sic_{secrets.token_hex(8)}",
            kind=str(kind),
            field_label=str(field_label).strip(),
            destination=str(destination).strip(),
            purpose=str(purpose).strip(),
            submit_label=str(submit_label).strip(),
            consumer=consumer,
            created_at=self._now(),
        )
        self._pending = pending
        self._record(pending, "begun", "ok")
        return True, "ok", pending.request_id

    def request_one_time_code(
        self, target_id: Any, consumer: Any
    ) -> tuple[bool, str, str]:
        """Register a pending request from the fixed target catalog.

        Slice 100: the shipped active step behind the secure sheet.
        Only catalog target ids can create a request this way (an
        unknown id refuses `unknown_target` and creates nothing);
        the metadata always comes from the catalog, never from the
        caller. Same one-time, in-memory, fail-closed contract as
        `begin`: the value is handed to the one consumer exactly
        once and retained nowhere else.
        """
        target = ONE_TIME_CODE_TARGETS.get(str(target_id or ""))
        if target is None:
            return False, "unknown_target", ""
        return self.begin(
            KIND_ONE_TIME_CODE,
            target["field_label"],
            target["destination"],
            target["purpose"],
            target["submit_label"],
            consumer,
        )

    def request_durable_secret(
        self, kind: Any, site: Any, consumer: Any
    ) -> tuple[bool, str, str]:
        """Register a pending durable-secret request (Slice 105).

        ``kind`` must be a catalog id (site_bound_service_login /
        api_key); anything else refuses ``unknown_durable_kind``.
        ``site`` is the owner-typed destination, still refused by
        classify_refusal for bank/non-Google-mail/tax-social sites,
        and by begin() with ``no_secure_custody`` until a real
        Keystore backend is registered. On submit the value is
        stored via the backend BEFORE the consumer runs (existing
        durable path); this box still retains nothing.
        """
        target = DURABLE_SECRET_TARGETS.get(str(kind or ""))
        if target is None:
            return False, "unknown_durable_kind", ""
        if not isinstance(site, str) or not site.strip():
            return False, "invalid_request", ""
        return self.begin(
            KIND_DURABLE_SECRET,
            target["field_label"],
            site.strip(),
            target["purpose"],
            target["submit_label"],
            consumer,
        )

    # -- status ------------------------------------------------------------

    def status_dict(self) -> dict[str, Any]:
        """Content-free descriptor for the entry sheet, if any.

        With no pending request this is the empty descriptor the UI
        must treat as "show no secure entry affordance". An expired
        pending request is dropped first (slice 82), so the sheet
        disappears instead of waiting forever.
        """
        self._take_expired()
        base: dict[str, Any] = {
            "has_pending": False,
            "request_id": "",
            "kind": "",
            "field_label": "",
            "destination": "",
            "purpose": "",
            "submit_label": "",
            "expires_in_seconds": 0,
            "touch_target_dp": _TOUCH_TARGET_DP,
        }
        pending = self._pending
        if pending is None:
            return base
        return {
            "has_pending": True,
            "request_id": pending.request_id,
            "kind": pending.kind,
            "field_label": pending.field_label,
            "destination": pending.destination,
            "purpose": pending.purpose,
            "submit_label": pending.submit_label,
            "expires_in_seconds": max(
                0,
                int(self._ttl_seconds - (self._now() - pending.created_at)),
            ),
            "touch_target_dp": _TOUCH_TARGET_DP,
        }

    # -- submit / cancel ---------------------------------------------------

    def submit(
        self, request_id: Any, value: Any
    ) -> tuple[bool, str, str]:
        """Hand `value` to the pending consumer exactly once.

        The request is consumed before the consumer runs, so a
        consumer failure fails closed and the same id can never be
        replayed. The value is not stored by this box at any point;
        the local reference is dropped in `finally`. An expired
        pending request fails closed as `request_expired` and its
        consumer never runs (slice 82).
        """
        expired = self._take_expired()
        if expired is not None:
            return False, "request_expired", expired.request_id
        pending = self._pending
        if pending is None:
            return False, "no_pending_request", ""
        if not isinstance(request_id, str) or request_id != pending.request_id:
            return False, "request_id_mismatch", pending.request_id
        if not isinstance(value, str) or not value.strip():
            return False, "empty_value", pending.request_id
        _cap = (
            _MAX_DURABLE_VALUE_CHARS
            if pending.kind == KIND_DURABLE_SECRET
            else _MAX_VALUE_CHARS
        )
        if len(value) > _cap:
            return False, "value_too_long", pending.request_id
        self._pending = None
        consumer = pending.consumer
        backend = None
        stored_handle: Any = None
        if pending.kind == KIND_DURABLE_SECRET:
            # Slice 95 adapted fix: recheck custody at submit time and
            # actually store via custody.put BEFORE the consumer runs.
            # The external proposal handed the value to the consumer
            # once and never stored it, which would have silently lost
            # a durable secret once owner decisions were closed.
            from .secure_custody import durable_allowed

            if not durable_allowed(self._custody):
                self._record(pending, "submitted", "no_secure_custody")
                return False, "no_secure_custody", pending.request_id
            backend = self._durable_backend()
            if (
                backend is None
                or getattr(backend, "keystore_backed", False) is not True
                or not callable(getattr(backend, "put", None))
            ):
                self._record(pending, "submitted", "custody_store_failed")
                return False, "custody_store_failed", pending.request_id
            try:
                stored_handle = backend.put(
                    pending.kind, pending.destination, value
                )
            except Exception:  # noqa: BLE001 - fail closed, consumer untouched
                self._record(pending, "submitted", "custody_store_failed")
                return False, "custody_store_failed", pending.request_id
            if stored_handle is None or stored_handle == "":
                self._record(pending, "submitted", "custody_store_failed")
                return False, "custody_store_failed", pending.request_id
        try:
            consumer(value)
        except Exception:  # noqa: BLE001 - fail closed, never retry same id
            if stored_handle is not None and backend is not None:
                try:
                    delete = getattr(backend, "delete", None)
                    if callable(delete):
                        delete(stored_handle)
                except Exception:  # noqa: BLE001 - best-effort rollback
                    pass
            self._record(pending, "submitted", "consumer_failed")
            return False, "consumer_failed", pending.request_id
        finally:
            value = None  # drop the local reference either way
        self._record(pending, "submitted", "ok")
        return True, "ok", pending.request_id

    def cancel(self, request_id: Any) -> tuple[bool, str, str]:
        """Drop the pending request without calling its consumer."""
        expired = self._take_expired()
        if expired is not None:
            return False, "request_expired", expired.request_id
        pending = self._pending
        if pending is None:
            return False, "no_pending_request", ""
        if not isinstance(request_id, str) or request_id != pending.request_id:
            return False, "request_id_mismatch", pending.request_id
        self._pending = None
        self._record(pending, "cancelled", "ok")
        return True, "ok", pending.request_id


__all__ = [
    "KIND_DURABLE_SECRET",
    "ONE_TIME_CODE_TARGETS",
    "KIND_ONE_TIME_CODE",
    "PENDING_TTL_SECONDS",
    "SecureInputBox",
    "classify_refusal",
]

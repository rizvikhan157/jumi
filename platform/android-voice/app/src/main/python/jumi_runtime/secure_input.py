"""Slice 70: bounded secure send box (one-time codes only, in-memory).

Owner order: a pass/code must never travel as a normal chat bubble.
This module is the Python-side core of that box. It is deliberately
narrower than a generic password vault:

  * A request exists only while a Python-side active step registers a
    one-shot consumer for it (`begin`). No pending request means no
    entry affordance anywhere: `status_dict` then reports
    `has_pending=False` and submit/cancel fail closed.
  * The entered value is handed to that one consumer exactly once,
    at submit time, and is retained nowhere in this box afterwards -
    not in the pending record, not in the audit trail (metadata
    only), not in any export/snapshot surface (there is none here).
    The pending record structurally has no value field at all.
  * Durable secrets are REFUSED (`no_secure_custody`). Audit of the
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
from dataclasses import dataclass, field
from typing import Any, Callable

KIND_ONE_TIME_CODE = "one_time_code"
KIND_DURABLE_SECRET = "durable_secret"
_KINDS = (KIND_ONE_TIME_CODE, KIND_DURABLE_SECRET)

_TOUCH_TARGET_DP = 48
_MAX_META_CHARS = 200
_MAX_VALUE_CHARS = 512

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


class SecureInputBox:
    """Single in-memory pending secure-input request.

    One pending request at a time. The value exists only for the
    duration of the `submit` call that hands it to the registered
    one-shot consumer; this object never stores it.
    """

    def __init__(self) -> None:
        self._pending: _Pending | None = None
        self._audit: list[dict[str, Any]] = []

    # -- lifecycle -----------------------------------------------------

    def reset(self) -> None:
        """Drop any pending request and the metadata audit trail."""
        self._pending = None
        self._audit = []

    @property
    def has_pending(self) -> bool:
        return self._pending is not None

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
        """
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
            # No Keystore-backed (or otherwise genuinely encrypted,
            # site-bound) custody exists in Jumi at this slice.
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
        )
        self._pending = pending
        self._record(pending, "begun", "ok")
        return True, "ok", pending.request_id

    # -- status ------------------------------------------------------------

    def status_dict(self) -> dict[str, Any]:
        """Content-free descriptor for the entry sheet, if any.

        With no pending request this is the empty descriptor the UI
        must treat as "show no secure entry affordance".
        """
        base: dict[str, Any] = {
            "has_pending": False,
            "request_id": "",
            "kind": "",
            "field_label": "",
            "destination": "",
            "purpose": "",
            "submit_label": "",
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
        the local reference is dropped in `finally`.
        """
        pending = self._pending
        if pending is None:
            return False, "no_pending_request", ""
        if not isinstance(request_id, str) or request_id != pending.request_id:
            return False, "request_id_mismatch", pending.request_id
        if not isinstance(value, str) or not value.strip():
            return False, "empty_value", pending.request_id
        if len(value) > _MAX_VALUE_CHARS:
            return False, "value_too_long", pending.request_id
        self._pending = None
        consumer = pending.consumer
        try:
            consumer(value)
        except Exception:  # noqa: BLE001 - fail closed, never retry same id
            self._record(pending, "submitted", "consumer_failed")
            return False, "consumer_failed", pending.request_id
        finally:
            value = None  # drop the local reference either way
        self._record(pending, "submitted", "ok")
        return True, "ok", pending.request_id

    def cancel(self, request_id: Any) -> tuple[bool, str, str]:
        """Drop the pending request without calling its consumer."""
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
    "KIND_ONE_TIME_CODE",
    "SecureInputBox",
    "classify_refusal",
]

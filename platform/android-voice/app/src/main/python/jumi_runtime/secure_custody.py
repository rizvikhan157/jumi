"""Slice 95: durable-custody contract for the secure box (design + honest refusal).

Owner order (Slice 95): "Sandbox / secure box done properly: design
Android Keystore-backed durable custody, fix no_secure_custody
honestly, bring secure sheet into normal flow behind the permission
gate. No fake custody claim."

This module is the *contract* half of that order. It does NOT ship a
Keystore backend: the Android Keystore is a platform API reachable
only from Kotlin, and this Python runtime has no attested Keystore
handle to bind to. Inventing a Python-side "encrypted" store (a key
in the same file, a hard-coded key, a base64 blob) would be fake
custody, which the owner explicitly forbade. So the shipped state
stays an honest refusal:

    custody_status() -> {"available": False,
                         "reason": "no_secure_custody", ...}

What this module DOES provide, so the next slice can plug a real
backend in without touching the box:

  * ``CustodyBackend`` - the exact surface a Keystore-backed
    implementation must satisfy: ``keystore_backed`` (True only for
    a real Android Keystore / StrongBox handle), ``available()``,
    ``put(kind, site, value) -> handle``, ``get(handle) -> value``,
    ``delete(handle) -> bool``. A backend that is not
    ``keystore_backed`` is refused by ``CustodyRegistry`` - a
    plaintext or software-key store can never be registered as
    custody.
  * ``CustodyRegistry`` - holds at most one backend; ``register``
    refuses anything not explicitly keystore-backed and refuses a
    second backend; ``status()`` reports the honest state.
  * ``OWNER_DECISIONS`` - the three owner decisions. On 18 Dec 2026
    the owner ordered the remaining work completed today, closing
    them with the recommended package (per-use biometric-bound
    unlock; backup loss accepted with a loud warning and no recovery
    passphrase in v1; site-bound service login + API key only, with
    bank, non-Google email password and SSN still refused). Closing
    the decisions alone stores nothing: ``durable_allowed()`` still
    requires a real registered backend, and the shipped registry has
    none, so durable secrets stay refused until the Kotlin
    BiometricPrompt registration is proven on a device.

The secure box (``secure_input.py``) keeps refusing durable secrets
with ``no_secure_custody`` until a real backend is registered AND
all owner decisions are closed. One-time codes are unaffected.

Slice 104: a real host backend can now be registered by the Android
host (Kotlin KeystoreCustody behind BiometricPrompt). Host installs
without a custody bridge keep the empty shipped registry and the
honest refusal below. No device/Pixel claim is made or implied by
the Python half alone; the Kotlin prompt flow is proven only on a
real device later by the owner. No network, no new dependency.
"""

from __future__ import annotations

import secrets
from typing import Any, Protocol, runtime_checkable

# The three owner decisions flagged by the Slice 95 order. CLOSED on
# 18 Dec 2026 by the owner's completion order, using the recommended
# package recorded in the journal. A closed decision alone does not
# store anything: durable custody still needs a real registered
# Keystore backend, which the shipped registry does not have.
OWNER_DECISIONS: dict[str, str] = {
    "unlock_policy": (
        "CLOSED 2026-12-18: per-use unlock, biometric-bound"
    ),
    "backup_recovery": (
        "CLOSED 2026-12-18: backup loss accepted with loud warning; "
        "no recovery passphrase in v1"
    ),
    "allowed_secret_types": (
        "CLOSED 2026-12-18: site-bound service login + API key only; "
        "bank, non-Google email password and SSN stay refused"
    ),
}

# Approved allowlist of durable secret types (closed 18 Dec 2026).
# The box's existing refusal classes (bank, non-Google email password,
# tax/social number) are never lifted by this list. The old proposed
# name is kept for compatibility with shipped surfaces.
PROPOSED_DURABLE_TYPES = ("site_bound_service_login", "api_key")
APPROVED_DURABLE_TYPES = PROPOSED_DURABLE_TYPES


@runtime_checkable
class CustodyBackend(Protocol):
    """Surface a real Keystore-backed custody implementation must meet."""

    keystore_backed: bool

    def available(self) -> bool:  # pragma: no cover - protocol only
        ...

    def put(self, kind: str, site: str, value: str) -> str:  # pragma: no cover
        ...

    def get(self, handle: str) -> str | None:  # pragma: no cover
        ...

    def delete(self, handle: str) -> bool:  # pragma: no cover
        ...

    def list_entries(self) -> list[dict[str, str]]:  # pragma: no cover
        """Metadata only: handle/kind/site rows, never ciphertext."""
        ...


class CustodyRegistry:
    """At most one custody backend; refuses anything not Keystore-backed."""

    def __init__(self) -> None:
        self._backend: Any = None

    def register(self, backend: Any) -> tuple[bool, str]:
        """Register a backend only if it is genuinely Keystore-backed.

        A backend that does not declare ``keystore_backed is True``
        (a plaintext store, a software-key store, a stub) is refused
        with ``not_keystore_backed`` (Slice 96: a backend whose
        ``keystore_backed`` property raises is refused the same way,
        fail closed, and never registers). A second backend is refused
        with ``custody_already_registered``.
        """
        if backend is None:
            return False, "no_backend"
        try:
            backed = getattr(backend, "keystore_backed", False) is True
        except Exception:  # noqa: BLE001 - a throwing property fails closed
            backed = False
        if not backed:
            return False, "not_keystore_backed"
        if self._backend is not None:
            return False, "custody_already_registered"
        self._backend = backend
        return True, "ok"

    def backend(self) -> Any:
        return self._backend

    def clear(self) -> None:
        """Drop any registered backend (host reconfigure/close)."""
        self._backend = None

    def available(self) -> bool:
        backend = self._backend
        if backend is None:
            return False
        try:
            return bool(backend.available())
        except Exception:  # noqa: BLE001 - fault fails closed
            return False

    def list_entries(self) -> list[dict[str, str]]:
        """Sanitized metadata rows from the backend, or [].

        Only handle/kind/site survive: any ciphertext or extra field
        a backend returns is dropped here, and any fault is [].
        """
        backend = self._backend
        if backend is None:
            return []
        try:
            rows = backend.list_entries()  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - fault fails closed
            return []
        return _sanitize_custody_rows(rows)

    def status(self) -> dict[str, Any]:
        """Honest custody state. Shipped installs report unavailable."""
        available = self.available()
        try:
            biometric_bound = bool(
                getattr(self._backend, "biometric_bound", False) is True
            )
        except Exception:  # noqa: BLE001 - fault fails closed
            biometric_bound = False
        return {
            "available": available,
            "reason": "ok" if available else "no_secure_custody",
            "registered": self._backend is not None,
            "biometric_bound": biometric_bound,
            "keystore_backed": bool(
                getattr(self._backend, "keystore_backed", False) is True
            ),
            "owner_decisions_open": sorted(
                k for k, v in OWNER_DECISIONS.items() if v.startswith("OPEN")
            ),
            "proposed_durable_types": list(PROPOSED_DURABLE_TYPES),
            "approved_durable_types": list(APPROVED_DURABLE_TYPES),
        }


def durable_allowed(registry: CustodyRegistry | None) -> bool:
    """True only when a real backend is registered AND no decision is open."""
    if registry is None or not registry.available():
        return False
    if any(v.startswith("OPEN") for v in OWNER_DECISIONS.values()):
        return False
    return True



# Slice 104: host Keystore custody backend (original Jumi code).
# The real Android Keystore lives only in Kotlin; this Python half
# is a thin fail-closed adapter over the host bridge object the
# Kotlin host passes to configure_storage. Bridge surface (all
# host-side, never reachable from transcript text):
#   custodyKeystoreBacked() -> bool
#   custodyBiometricAvailable() -> bool
#   custodyEncrypt(value) -> base64 ciphertext string
#   custodyDecrypt(base64) -> plaintext string
#   custodyStore(handle, kind, site, ciphertext_b64) -> bool
#   custodyLoad(handle) -> base64 ciphertext string or None
#   custodyDelete(handle) -> bool
# Encrypt/decrypt on the host require a freshly biometric-
# authenticated cipher; without one the host raises and this
# adapter fails closed. No value, handle or ciphertext is put in
# chat, audit, memory or status dicts.
_MAX_CUSTODY_VALUE_CHARS = 4096
_MAX_CUSTODY_SITE_CHARS = 200
_REFUSED_CUSTODY_MARKERS = (
    "bank",
    "credit union",
    "brokerage",
    "investment account",
    "social security",
    "social-security",
    "social insurance",
    "itin",
    "tax id",
    "tax-id",
    "taxpayer",
    "outlook",
    "hotmail",
    "yahoo",
    "icloud",
    "proton",
    "zoho",
)


def _sanitize_custody_rows(rows: Any) -> list[dict[str, str]]:
    """Keep only handle/kind/site strings; drop everything else."""
    if not isinstance(rows, (list, tuple)):
        return []
    out: list[dict[str, str]] = []
    for row in rows[:200]:
        if not isinstance(row, dict):
            continue
        handle = row.get("handle")
        kind = row.get("kind")
        site = row.get("site")
        if not isinstance(handle, str) or not handle.startswith("custody_"):
            continue
        if len(handle) > 80:
            continue
        if kind not in ("durable_secret", *APPROVED_DURABLE_TYPES):
            continue
        if not isinstance(site, str):
            continue
        site_text = site.strip()
        if not site_text or len(site_text) > _MAX_CUSTODY_SITE_CHARS:
            continue
        if any(m in site_text.lower() for m in _REFUSED_CUSTODY_MARKERS):
            continue
        out.append({"handle": handle, "kind": str(kind), "site": site_text})
    return out


class HostKeystoreCustodyBackend:
    """CustodyBackend adapter over a Kotlin Keystore bridge.

    Registered only by the Android host at configure time. Host
    test installs (no bridge) never construct this, so the shipped
    registry stays honestly unavailable there.
    """

    biometric_bound = True

    def __init__(self, bridge: Any) -> None:
        self._bridge = bridge

    @property
    def keystore_backed(self) -> bool:
        bridge = self._bridge
        if bridge is None:
            return False
        try:
            method = getattr(bridge, "custodyKeystoreBacked", None)
            if not callable(method):
                return False
            return bool(method()) is True
        except Exception:  # noqa: BLE001 - fault fails closed
            return False

    def _bridge_call(self, name: str, *args: Any) -> Any:
        method = getattr(self._bridge, name, None)
        if not callable(method):
            raise ValueError("custody_bridge_missing")
        return method(*args)

    def available(self) -> bool:
        if not self.keystore_backed:
            return False
        try:
            method = getattr(self._bridge, "custodyBiometricAvailable", None)
            if not callable(method):
                return False
            return bool(method()) is True
        except Exception:  # noqa: BLE001 - fault fails closed
            return False

    def put(self, kind: str, site: str, value: str) -> str:
        if not isinstance(kind, str) or kind not in (
            "durable_secret",
            *APPROVED_DURABLE_TYPES,
        ):
            raise ValueError("custody_kind_refused")
        if not isinstance(site, str) or not site.strip():
            raise ValueError("custody_site_refused")
        site_text = site.strip()
        if len(site_text) > _MAX_CUSTODY_SITE_CHARS:
            raise ValueError("custody_site_refused")
        lowered = site_text.lower()
        if any(marker in lowered for marker in _REFUSED_CUSTODY_MARKERS):
            raise ValueError("custody_site_refused")
        if not isinstance(value, str) or not value:
            raise ValueError("custody_value_refused")
        if len(value) > _MAX_CUSTODY_VALUE_CHARS:
            raise ValueError("custody_value_refused")
        if not self.available():
            raise ValueError("custody_unavailable")
        ciphertext = self._bridge_call("custodyEncrypt", value)
        if not isinstance(ciphertext, str) or not ciphertext.strip():
            raise ValueError("custody_store_failed")
        handle = "custody_" + secrets.token_hex(16)
        stored = self._bridge_call(
            "custodyStore", handle, kind, site_text, ciphertext
        )
        if not stored:
            raise ValueError("custody_store_failed")
        return handle

    def get(self, handle: str) -> str | None:
        if not isinstance(handle, str) or not handle.strip():
            return None
        try:
            ciphertext = self._bridge_call("custodyLoad", handle.strip())
            if not isinstance(ciphertext, str) or not ciphertext.strip():
                return None
            plain = self._bridge_call("custodyDecrypt", ciphertext)
            if not isinstance(plain, str) or not plain:
                return None
            return plain
        except Exception:  # noqa: BLE001 - unauthenticated/faulty read fails closed
            return None

    def delete(self, handle: str) -> bool:
        if not isinstance(handle, str) or not handle.strip():
            return False
        try:
            return bool(self._bridge_call("custodyDelete", handle.strip()))
        except Exception:  # noqa: BLE001 - fault fails closed
            return False

    def list_entries(self) -> list[dict[str, str]]:
        """Metadata rows via host custodyListEntriesJson, or [].

        The host JSON carries handle/kind/site only; this adapter
        re-validates and drops any ciphertext-shaped extra field.
        Never raises.
        """
        try:
            raw = self._bridge_call("custodyListEntriesJson")
            if not isinstance(raw, str) or not raw.strip():
                return []
            import json

            parsed = json.loads(raw)
        except Exception:  # noqa: BLE001 - fault fails closed
            return []
        return _sanitize_custody_rows(parsed)


def register_host_custody_backend(
    bridge: Any, registry: CustodyRegistry | None = None
) -> tuple[bool, str]:
    """Register the Kotlin host custody bridge into a registry.

    Clears any previous backend first, so reconfigure/close is
    honest. A missing or non-Keystore-backed bridge leaves the
    registry empty (durable secrets stay refused).
    """
    reg = SHIPPED_CUSTODY if registry is None else registry
    reg.clear()
    if bridge is None:
        return False, "no_bridge"
    return reg.register(HostKeystoreCustodyBackend(bridge))


# The shipped registry: empty until the Android host registers its
# Kotlin Keystore bridge at configure time (Slice 104). Host test
# installs without a bridge keep this honest refusal.
SHIPPED_CUSTODY = CustodyRegistry()


def custody_status() -> dict[str, Any]:
    """Content-free custody status for the host (no secret, no handle)."""
    return SHIPPED_CUSTODY.status()


__all__ = [
    "CustodyBackend",
    "CustodyRegistry",
    "HostKeystoreCustodyBackend",
    "OWNER_DECISIONS",
    "APPROVED_DURABLE_TYPES",
    "PROPOSED_DURABLE_TYPES",
    "SHIPPED_CUSTODY",
    "custody_status",
    "durable_allowed",
    "register_host_custody_backend",
]

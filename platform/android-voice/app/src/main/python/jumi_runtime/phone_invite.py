"""Slice 138: on-device phone-number invite helpers.

Jumi has no account server and no central directory, so there is
no Wabi-style lookup by phone number and none is claimed here.
Contacts are read on the phone only after the owner taps Load
and grants READ_CONTACTS; this module only cleans, dedupes and
searches that local list and builds the share text for the
already-shipped public-only QR E2E invite link.

Honesty boundaries (enforced by construction):
  * build_share_text takes a link and a display name only - it
    has no number parameter, so a phone number can never be
    placed in the invite payload, the share text, logs or relay.
  * The invite link itself carries only PUBLIC key material
    (see qr_e2e_link); scanning/pasting it pins a peer key and
    creates no grant by itself.
  * A contact row is a local address-book entry, not a verified
    Jumi identity: a number is never identity proof here.
"""

from __future__ import annotations

import re
from typing import Any

_MAX_CONTACTS = 300
_MAX_NAME_CHARS = 120
_MAX_LINK_CHARS = 4096
_INVITE_PREFIX = "jumi://pair-e2e?i="
_DIGITS_RE = re.compile(r"\D")
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _clean_name(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    name = _CTRL_RE.sub(" ", value)
    name = " ".join(name.split())
    return name[:_MAX_NAME_CHARS]


def normalize_phone(value: Any) -> str:
    """Normalize one phone number to a comparable string, or "".

    Bangladeshi local numbers (exactly 11 digits starting 01)
    become +880...; an explicit + or 00 international prefix is
    kept. Anything that is not 7-15 digits after cleaning is
    refused ("") rather than guessed at.
    """
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return ""
    text = value.strip().translate(str.maketrans("", "", " \t-()./"))
    if not text:
        return ""
    international = False
    if text.startswith("+"):
        international = True
        text = text[1:]
    elif text.startswith("00"):
        international = True
        text = text[2:]
    if not text.isdigit():
        return ""
    if not international and len(text) == 11 and text.startswith("01"):
        return "+88" + text
    if not international and len(text) == 13 and text.startswith("880"):
        return "+" + text
    if len(text) < 7 or len(text) > 15:
        return ""
    return ("+" + text) if international else text


def _entry_name(entry: dict[str, Any]) -> str:
    for key in ("name", "display_name", "displayName"):
        name = _clean_name(entry.get(key))
        if name:
            return name
    return ""


def _entry_number(entry: dict[str, Any]) -> str:
    for key in ("number", "phone", "phone_number", "phoneNumber"):
        number = normalize_phone(entry.get(key))
        if number:
            return number
    return ""


def clean_contacts(items: Any, limit: int = _MAX_CONTACTS) -> list[dict[str, str]]:
    """Dedupe/sort raw address-book rows; invalid numbers drop out.

    Dedupe is by normalized number. A named row wins over an
    unnamed duplicate of the same number. Rows sort by name
    (number as tiebreak) and the result is capped at ``limit``.
    """
    if not isinstance(items, (list, tuple)):
        return []
    cap = _MAX_CONTACTS
    if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0:
        cap = min(limit, _MAX_CONTACTS)
    by_number: dict[str, dict[str, str]] = {}
    for entry in items:
        if not isinstance(entry, dict):
            continue
        number = _entry_number(entry)
        if not number:
            continue
        name = _entry_name(entry)
        existing = by_number.get(number)
        if existing is None:
            by_number[number] = {"name": name, "number": number}
        elif not existing["name"] and name:
            existing["name"] = name
    rows = list(by_number.values())
    rows.sort(key=lambda r: (r["name"].lower(), r["number"]))
    return rows[:cap]


def search_contacts(contacts: Any, query: Any) -> list[dict[str, str]]:
    """Substring search over the cleaned local list (name or digits)."""
    if not isinstance(contacts, (list, tuple)):
        return []
    text = _clean_name(query).lower() if isinstance(query, str) else ""
    digits = _DIGITS_RE.sub("", query) if isinstance(query, str) else ""
    if not text and not digits:
        return [dict(c) for c in contacts if isinstance(c, dict)]
    out: list[dict[str, str]] = []
    for entry in contacts:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").lower()
        number = str(entry.get("number") or "")
        number_digits = _DIGITS_RE.sub("", number)
        if (text and text in name) or (digits and digits in number_digits):
            out.append(dict(entry))
    return out


def build_share_text(link: Any, name: Any = "") -> str | None:
    """Share text for the public-only QR E2E invite link, or None.

    Takes ONLY the link and an optional display name - never a
    phone number - so no number can leak into the shared text.
    The link must be a shipped pair-e2e invite link; anything
    else (web URL, whitespace-carrying text) is refused.
    """
    if not isinstance(link, str):
        return None
    clean_link = link.strip()
    if (
        not clean_link
        or len(clean_link) > _MAX_LINK_CHARS
        or any(ch.isspace() for ch in clean_link)
        or _CTRL_RE.search(clean_link)
        or not clean_link.startswith(_INVITE_PREFIX)
    ):
        return None
    who = _clean_name(name)[:80]
    if who:
        return ("Join " + who + " on Jumi Network: open this invite "
                "link in Jumi to connect.\n" + clean_link)
    return ("Join me on Jumi Network: open this invite link in "
            "Jumi to connect.\n" + clean_link)


def invite_capabilities() -> dict[str, Any]:
    """Honest capability flags for the invite surface."""
    return {
        "local_contacts_only": True,
        "central_lookup": False,
        "silent_sms": False,
        "requires_app_on_recipient": True,
        "number_in_payload": False,
        "permission": "READ_CONTACTS",
        "invite_carries": "public_key_only",
    }

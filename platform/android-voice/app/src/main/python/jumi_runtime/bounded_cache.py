"""Slice 97: bounded in-process cache helpers (adapted from Hermes Agent).

Provenance (exact, verified at the pinned commit):

  * Upstream: NousResearch/hermes-agent
    https://github.com/NousResearch/hermes-agent
  * Pinned commit: 8638d83597e89a1f14c18b5059e7dafa42a9cc1b
  * File: agent/cache_bounds.py
  * License: MIT (LICENSE at that SHA, Copyright (c) 2025 Nous Research;
    the file's appended "Third-Party Credentials and Fork Notice" concerns
    Google Cloud OAuth client IDs only and does not apply to this module -
    no OAuth client, no credential, no network code is carried here).
  * Attribution: recorded in THIRD_PARTY_NOTICES.md (Slice 97 appendix).

What was copied and what was not:

  * ``drop_expired``, ``evict_oldest`` and ``publish_lru`` are copied
    verbatim from the upstream file (stdlib only: ``typing``).
  * ``live_loop_table`` (the asyncio event-loop table helper) is NOT
    copied: Jumi's runtime has no asyncio loop table and no gateway, so
    the helper has no caller here. Omitting it is deliberate, not an
    oversight.

Why this is phone-fit: the module is pure stdlib, ~40 lines, no I/O, no
threads, no network, no dependency. It bounds long-lived in-process
caches so a phone process cannot grow a dict without limit.

Wiring status in Jumi (Slice 97, adapted): UNWIRED. This module
  is present in tree with attribution and tests, but no runtime
  caller, no bridge caller and no Kotlin caller uses it today -
  references are limited to test_beast_slice97.py and the slice73
  guard exemption for this attributed file. It is dead until a real
  Jumi cache is wired to it, and must not be presented as
  functioning in the shipped app flow.

No device/Pixel claim is made or implied.
"""

from typing import Any, Callable


def drop_expired(values: dict, stamps: dict, ttl: float, now: float) -> None:
    """Pop every ``values`` key whose stamp (missing = 0, like the readers) is ``ttl`` old."""
    for key in [k for k in list(values) if now - stamps.get(k, 0) >= ttl]:
        values.pop(key, None)
        stamps.pop(key, None)


def evict_oldest(cache: dict, key: Any, stamp_of: Callable[[Any], float], limit: int, *siblings: dict) -> None:
    """Make room for a NEW ``key``: past ``limit``, drop the oldest-stamped key from ``cache`` and every sibling."""
    if key in cache or len(cache) < limit:
        return
    oldest = min(list(cache.items()), key=lambda item: stamp_of(item[1]))[0]
    for table in (cache, *siblings):
        table.pop(oldest, None)


def publish_lru(table: dict, key: Any, value: Any, limit: int, *siblings: dict) -> list:
    """Store ``key`` as most recently used; past ``limit``, drop the least recently used keys from
    ``table`` and every sibling. Returns the evicted keys (for companions that are not dicts)."""
    table.pop(key, None)
    table[key] = value
    evicted = []
    while len(table) > limit:
        stale = next(iter(table))
        evicted.append(stale)
        for scoped in (table, *siblings):
            scoped.pop(stale, None)
    return evicted


__all__ = ["drop_expired", "evict_oldest", "publish_lru"]

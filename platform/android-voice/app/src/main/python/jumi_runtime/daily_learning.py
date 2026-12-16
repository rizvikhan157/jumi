"""Slice 74: Hermes-style on-device learning, adapted to Jumi rules.

Pattern input only (Slice 73 audit): the Hermes learning-mutations
inspect/edit/delete journey and the OpenClaw self-learning review
loop vocabulary. No Hermes or OpenClaw code is vendored, copied or
imported here (Slice 73 verdicts stand); auto-apply is rejected.

Locked behavior:

* Learn only from Jumi's own local completed activity records the
  host supplies: verified task outcomes, user corrections and
  confirmed preferences. Unverified/failed activity teaches
  nothing. No cloud learning, no external fetch, no network.
* Honest trigger: ``session_time``. The Android closure has no
  WorkManager/AlarmManager scheduler, so there is no end-of-day,
  idle or charging background consolidation and no 24h claim. The
  host calls this service during a session; results label it.
* Learned writes land only in isolated ScopedMemoryStore
  categories via a separate explicit ``destination`` ("Save
  result to"). Nothing is defaulted; Shared never happens
  silently; there is no undifferentiated pool.
* Approval: first consolidation to a destination needs an owner
  choice on a preview - ``allow_once``, ``allow_session`` (exact
  destination only, until end_session/revoke) or ``deny``. Deny
  stores nothing and is never widened. After ``allow_session``
  the exact consented destination consolidates without
  re-prompting, with a Permission Receipt and metadata-only
  audit. Ungranted, denied, revoked, expired-preview and
  gateway-denied paths learn NOTHING.
* Idempotent (slice 91): deterministic key per candidate from
  source activity id + kind + destination + text. Re-runs store
  no duplicates, and that now holds across bridge reset /
  service recreate over the same store: the store carries
  candidate-key custody (hashes only, never text), and an
  existing-row fingerprint backstop covers rows restored from
  an older snapshot without custody. A user-deleted item is
  not resurrected by a re-run; dropping the books (a fresh
  store) drops custody with them, and re-storing after that
  genuine drop is acceptable by design.
* Inspect/edit/delete reuse existing scoped surfaces
  (entry_by_id / forget / clear / export), so learned items are
  removed from recall by the same forget and Export/Delete
  paths as any other memory. Slice 93 surfaces them to the
  owner on-device (host-invoked panel only, never chat):
  rediscovery after a restart uses store custody and the
  learning source prefix, only the owner's own learned rows
  qualify, and deleted/edited-away row fingerprints are
  tombstoned so no recreate can resurrect them.
* Audit is metadata only: trigger, destination, outcome, reason,
  counts. Never activity text, never activity ids.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import time
from typing import Any, Callable

try:
    from .memory import MAX_ENTRY_CHARS, ScopedMemoryStore  # noqa: F401
    from .security import redact
except Exception:  # noqa: BLE001 - test loader fallback
    from memory import MAX_ENTRY_CHARS, ScopedMemoryStore  # type: ignore
    from security import redact  # type: ignore

TRIGGER = "session_time"
PREVIEW_TTL_SECONDS = 600
MAX_RECORDS = 100

_KINDS = ("task_outcome", "user_correction", "confirmed_preference")
_DESTINATIONS = ("personal", "project", "shared", "temporary")
_CHOICES = ("allow_once", "allow_session", "deny")

_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]?){15}\d\b")
_CREDENTIAL_RES = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I),
    re.compile(r"\b(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]", re.I),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.I),
    re.compile(r"\b(?:sk-ant-|sk-proj-|sk-|ghp_|gho_|AKIA|AIza|xox[baprs]-)"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\."),
    re.compile(r"\b(?:ssn|itin|social security)\b", re.I),
)


def _credential_like(text: str) -> bool:
    """Same tested patterns as manual import; learning stores none."""
    if _SSN_RE.search(text):
        return True
    if any(p.search(text) for p in _CREDENTIAL_RES):
        return True
    digits = re.sub(r"\D", "", text)
    return bool(_CARD_RE.search(text)) and len(digits) >= 15 and len(digits) == 16


def _valid_destination(destination, project_id, shared_with,
                       participants, ttl_seconds, owner):
    dest = str(destination or "").strip().lower()
    if dest not in _DESTINATIONS:
        return False, "bad_destination", {}
    params = {}
    if dest == "project":
        pid = str(project_id or "").strip()
        people = [str(p).strip() for p in (participants or []) if str(p).strip()]
        if not pid or owner not in people:
            return False, "bad_project_destination", {}
        params = {"project_id": pid, "participants": people}
    elif dest == "shared":
        people = [str(p).strip() for p in (shared_with or []) if str(p).strip()]
        people = [p for p in people if p != owner]
        if not people:
            return False, "bad_shared_destination", {}
        params = {"shared_with": people}
    elif dest == "temporary":
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float)):
            return False, "bad_temporary_destination", {}
        if ttl_seconds != ttl_seconds or ttl_seconds in (float("inf"), float("-inf")):
            return False, "bad_temporary_destination", {}
        ttl = int(ttl_seconds)
        if ttl != ttl_seconds or ttl <= 0:
            return False, "bad_temporary_destination", {}
        params = {"ttl_seconds": ttl}
    return True, "ok", {"destination": dest, **params}


def _dest_key(dest: dict[str, Any]) -> tuple:
    return (
        dest.get("destination", ""),
        str(dest.get("project_id", "")),
        tuple(dest.get("shared_with", ()) or ()),
        tuple(dest.get("participants", ()) or ()),
    )


def _candidate_key(activity_id: str, kind: str, dest: dict[str, Any], text: str) -> str:
    raw = "\x00".join([activity_id, kind, repr(_dest_key(dest)), text])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _row_fingerprint(owner: str, scope_value: str, project_id: str,
                     shared_with, participants, source: str, text: str) -> str:
    """Slice 91 dedup fingerprint over an existing store row.

    Metadata + text hashed together; the digest itself carries no
    plaintext and is the only form ever compared or kept.
    """
    raw = "\x00".join([
        str(owner), str(scope_value), str(project_id or ""),
        ",".join(sorted(shared_with or ())),
        ",".join(sorted(participants or ())),
        str(source), str(text),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class DailyLearningService:
    """Session-time consolidation over host-supplied local activity."""

    def __init__(self, store_getter, gateway_getter=None,
                 owner_getter=None, clock=None) -> None:
        self._store_getter = store_getter
        self._gateway_getter = gateway_getter or (lambda: None)
        self._owner_getter = owner_getter or (lambda: "local")
        self._clock = clock or time.time
        self._pending = None
        self._audit = []
        self._session_consents = set()
        self._learned_keys = set()
        self._key_by_entry = {}

    # -- metadata-only audit ------------------------------------------
    def _record(self, outcome, reason, destination, stored=0,
                duplicates=0, skipped=0) -> None:
        self._audit.append({
            "kind": "daily_learning",
            "trigger": TRIGGER,
            "destination": destination or "",
            "outcome": outcome,
            "reason": reason,
            "stored_count": int(stored),
            "duplicate_count": int(duplicates),
            "skipped_count": int(skipped),
            "at": float(self._clock()),
        })
        if len(self._audit) > 1000:
            del self._audit[: len(self._audit) - 1000]

    def audit_events(self):
        return [dict(row) for row in self._audit]

    def has_network_surface(self) -> bool:
        return False

    def has_disk_surface(self) -> bool:
        return False

    def status_dict(self) -> dict[str, Any]:
        self._expire()
        return {
            "trigger": TRIGGER,
            "has_pending": self._pending is not None,
            "session_consents": len(self._session_consents),
            "learned_count": len(self._learned_keys),
        }

    def _expire(self) -> None:
        if self._pending is not None and float(self._clock()) > float(self._pending["expires_at"]):
            old = self._pending
            self._pending = None
            self._record("expired", "preview_expired", old["dest"]["destination"],
                         skipped=len(old["candidates"]))

    def end_session(self) -> None:
        self._pending = None
        self._session_consents.clear()
        self._record("session_ended", "ok", "")

    def revoke_consent(self, destination, *, project_id="", shared_with=(), participants=()) -> bool:
        owner = str(self._owner_getter() or "local")
        ok, _reason, dest = _valid_destination(
            destination, project_id, shared_with, participants, 3600
            if str(destination or "").strip().lower() == "temporary" else None, owner)
        if not ok:
            return False
        key = _dest_key(dest)
        if key in self._session_consents:
            self._session_consents.discard(key)
            self._record("consent_revoked", "ok", dest["destination"])
            return True
        return False

    # -- candidate building (stores nothing) ---------------------------
    def _build_pending(self, records, dest):
        skipped = {}

        def skip(reason):
            skipped[reason] = skipped.get(reason, 0) + 1

        if not isinstance(records, (list, tuple)):
            return None, "bad_records", skipped, []
        if len(records) > MAX_RECORDS:
            return None, "too_many_records", skipped, []
        candidates = []
        seen_keys = set()
        for record in records:
            if not isinstance(record, dict):
                skip("bad_record")
                continue
            kind = str(record.get("kind") or "").strip().lower()
            if kind not in _KINDS:
                skip("bad_kind")
                continue
            if record.get("verified") is not True:
                skip("unverified_activity")
                continue
            activity_id = str(record.get("activity_id") or "").strip()
            if not activity_id or len(activity_id) > 200:
                skip("missing_activity_id")
                continue
            text = record.get("text")
            if not isinstance(text, str) or not text.strip():
                skip("empty_text")
                continue
            clean = redact(text.strip())
            if not clean or len(clean) > MAX_ENTRY_CHARS:
                skip("item_too_long")
                continue
            if _credential_like(clean):
                skip("credential_like")
                continue
            key = _candidate_key(activity_id, kind, dest, clean)
            if key in seen_keys:
                skip("duplicate_in_batch")
                continue
            seen_keys.add(key)
            candidates.append({"key": key, "kind": kind, "text": clean})
        return candidates, "ok", skipped, candidates

    def _preview_dict(self, pending, reason="preview_ready", ok=True):
        rows = pending["candidates"] if pending else []
        return {
            "ok": ok,
            "reason": reason,
            "trigger": TRIGGER,
            "destination": pending["dest"]["destination"] if pending else "",
            "preview_id": pending["preview_id"] if pending else "",
            "has_pending": pending is not None,
            "eligible_count": len(rows),
            "skipped": dict(pending["skipped"]) if pending else {},
            "candidates": [dict(r) for r in rows],
        }

    def preview(self, records, destination, *, project_id="",
                shared_with=(), participants=(), ttl_seconds=None):
        owner = str(self._owner_getter() or "local")
        self._expire()
        ok_dest, dest_reason, dest = _valid_destination(
            destination, project_id, shared_with, participants, ttl_seconds, owner)
        if not ok_dest:
            self._record("refused", dest_reason, "")
            return {"ok": False, "reason": dest_reason, "trigger": TRIGGER,
                    "destination": "", "preview_id": "", "has_pending": False,
                    "eligible_count": 0, "skipped": {}, "candidates": []}
        candidates, reason, skipped, _c = self._build_pending(records, dest)
        if candidates is None:
            self._record("refused", reason, dest["destination"])
            return {"ok": False, "reason": reason, "trigger": TRIGGER,
                    "destination": dest["destination"], "preview_id": "",
                    "has_pending": False, "eligible_count": 0,
                    "skipped": skipped, "candidates": []}
        total_skipped = sum(skipped.values())
        if not candidates:
            self._record("refused", "no_eligible_items", dest["destination"],
                         skipped=total_skipped)
            return {"ok": False, "reason": "no_eligible_items", "trigger": TRIGGER,
                    "destination": dest["destination"], "preview_id": "",
                    "has_pending": False, "eligible_count": 0,
                    "skipped": skipped, "candidates": []}
        self._pending = {
            "preview_id": secrets.token_urlsafe(18),
            "dest": dest,
            "candidates": candidates,
            "skipped": skipped,
            "expires_at": float(self._clock()) + PREVIEW_TTL_SECONDS,
        }
        return self._preview_dict(self._pending)

    # -- slice 91: restart-safe dedup helpers ---------------------------
    @staticmethod
    def _custody_seen(store, key):
        fn = getattr(store, "learning_custody_seen", None)
        if not callable(fn):
            return False, None
        try:
            seen, entry_id = fn(key)
        except Exception:  # noqa: BLE001 - foreign store shape only
            return False, None
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            entry_id = None
        return bool(seen), entry_id

    @staticmethod
    def _custody_call(store, name, *args) -> None:
        fn = getattr(store, name, None)
        if callable(fn):
            try:
                fn(*args)
            except Exception:  # noqa: BLE001 - custody is best-effort shape only
                pass

    @staticmethod
    def _tombstone_seen(store, fingerprint, owner, scope_value,
                        project_id) -> bool:
        fn = getattr(store, "learning_tombstone_seen", None)
        if not callable(fn):
            return False
        try:
            return bool(fn(fingerprint, owner, scope_value, project_id))
        except Exception:  # noqa: BLE001 - foreign store shape only
            return False

    @staticmethod
    def _tombstone_record(store, fingerprint, owner, scope_value,
                          project_id) -> None:
        fn = getattr(store, "learning_tombstone_record", None)
        if callable(fn):
            try:
                fn(fingerprint, owner, scope_value, project_id)
            except Exception:  # noqa: BLE001 - tombstone is best-effort shape only
                pass

    @staticmethod
    def _entry_fingerprint(owner, entry) -> str:
        return _row_fingerprint(
            owner,
            getattr(getattr(entry, "scope", None), "value",
                    str(getattr(entry, "scope", ""))),
            getattr(entry, "project_id", ""),
            getattr(entry, "shared_with", ()),
            getattr(entry, "participants", ()),
            getattr(entry, "source", ""),
            getattr(entry, "text", ""),
        )

    def _existing_row_index(self, store, owner, dest_name, dest):
        """Fingerprint -> entry id for live rows in this destination.

        Backstop for rows restored from a pre-slice-91 snapshot
        (no custody records): identical (owner, scope, destination
        params, learning source, text) hashes to the candidate
        fingerprint, so re-consolidating the identical verified
        record after a restart still stores no duplicate.
        """
        index: dict[str, int] = {}
        recall = getattr(store, "recall", None)
        if not callable(recall):
            return index
        try:
            limit = int(getattr(store, "cap", 500) or 500)
            rows = recall(
                owner, "", scope=dest_name,
                project_id=(str(dest.get("project_id", ""))
                            if dest_name == "project" else None),
                limit=max(1000, limit), now=float(self._clock()),
            )
        except Exception:  # noqa: BLE001 - no index: legacy path stands
            return index
        for row in rows or []:
            try:
                if getattr(row, "owner", None) != owner:
                    continue
                fp = _row_fingerprint(
                    owner,
                    getattr(getattr(row, "scope", None), "value",
                            str(getattr(row, "scope", ""))),
                    getattr(row, "project_id", ""),
                    getattr(row, "shared_with", ()),
                    getattr(row, "participants", ()),
                    getattr(row, "source", ""),
                    getattr(row, "text", ""),
                )
                index.setdefault(fp, row.id)
            except Exception:  # noqa: BLE001 - a malformed row never blocks
                continue
        return index

    # -- execution (only after consent) ---------------------------------
    def _execute(self, pending):
        owner = str(self._owner_getter() or "local")
        store = self._store_getter()
        dest = pending["dest"]
        dest_name = dest["destination"]
        skipped_total = sum(pending["skipped"].values())
        base = {"ok": False, "trigger": TRIGGER, "destination": dest_name,
                "stored_count": 0, "duplicate_count": 0,
                "skipped_count": skipped_total, "preview_id": pending["preview_id"]}
        if store is None:
            self._record("refused", "store_unavailable", dest_name, skipped=skipped_total)
            return {**base, "reason": "store_unavailable"}
        gateway = self._gateway_getter()
        if gateway is not None:
            try:
                decision = gateway.check_memory(
                    owner, dest_name, "write",
                    project_id=str(dest.get("project_id", "")),
                    confirmed=True, now=float(self._clock()))
                allowed = bool(getattr(decision, "allowed", False))
            except Exception:  # noqa: BLE001
                allowed = False
            if not allowed:
                self._record("refused", "gateway_denied", dest_name, skipped=skipped_total)
                return {**base, "reason": "gateway_denied"}
        # Slice 91: same-service RAM keys, store-carried custody
        # (survives service recreate / bridge reset) and the
        # existing-row fingerprint backstop (survives snapshot
        # restore without custody) all dedup BEFORE any write.
        row_index = self._existing_row_index(store, owner, dest_name, dest)
        fresh = []
        duplicates = 0
        for cand in pending["candidates"]:
            key = cand["key"]
            if key in self._learned_keys:
                duplicates += 1
                continue
            seen, match_id = self._custody_seen(store, key)
            if not seen:
                fp = _row_fingerprint(
                    owner, dest_name, str(dest.get("project_id", "")),
                    tuple(dest.get("shared_with", ()) or ()),
                    tuple(dest.get("participants", ()) or ()),
                    "learning:" + cand["kind"], cand["text"],
                )
                # Slice 93: a row the owner deleted or edited away
                # on the panel stays deleted (fingerprint tombstone,
                # incl. pre-slice-91 rows that carry no custody key).
                if self._tombstone_seen(
                        store, fp, owner, dest_name,
                        str(dest.get("project_id", ""))):
                    duplicates += 1
                    self._learned_keys.add(key)
                    self._custody_call(
                        store, "learning_custody_record", key, owner,
                        dest_name, str(dest.get("project_id", "")), None)
                    continue
                match_id = row_index.get(fp)
                seen = match_id is not None
            if seen:
                duplicates += 1
                self._learned_keys.add(key)
                self._custody_call(
                    store, "learning_custody_record", key, owner,
                    dest_name, str(dest.get("project_id", "")), match_id)
                if isinstance(match_id, int) and not isinstance(match_id, bool):
                    try:
                        exists = store.entry_by_id(
                            match_id, now=float(self._clock()),
                            requester=owner) is not None
                    except Exception:  # noqa: BLE001
                        exists = False
                    if exists:
                        self._key_by_entry[match_id] = key
                continue
            fresh.append(cand)
        created = []
        for cand in fresh:
            kwargs = {"source": "learning:" + cand["kind"], "now": float(self._clock())}
            if dest_name == "project":
                kwargs["project_id"] = dest["project_id"]
                kwargs["participants"] = dest["participants"]
            elif dest_name == "shared":
                kwargs["shared_with"] = dest["shared_with"]
            elif dest_name == "temporary":
                kwargs["ttl_seconds"] = dest["ttl_seconds"]
            entry_id = store.remember(owner, cand["text"], dest_name, **kwargs)
            if not isinstance(entry_id, int) or entry_id < 0:
                for done_id, _k in created:
                    try:
                        store.forget(owner, done_id, confirmed=True, _gateway_checked=True)
                    except Exception:  # noqa: BLE001
                        pass
                self._record("refused", "store_refused", dest_name, skipped=skipped_total)
                return {**base, "reason": "store_refused"}
            created.append((entry_id, cand["key"]))
        for entry_id, key in created:
            self._learned_keys.add(key)
            self._key_by_entry[entry_id] = key
            self._custody_call(
                store, "learning_custody_record", key, owner, dest_name,
                str(dest.get("project_id", "")), entry_id)
        self._record("stored", "ok", dest_name, stored=len(created),
                     duplicates=duplicates, skipped=skipped_total)
        if dest_name == "shared":
            shared_externally = "%d people" % len(dest.get("shared_with", ()) or ())
        elif dest_name == "project":
            shared_externally = "%d people" % len(dest.get("participants", ()) or ())
        else:
            shared_externally = "Nothing"
        return {**base, "ok": True, "reason": "ok", "stored_count": len(created),
                "duplicate_count": duplicates, "has_pending": False,
                "receipt": {"completed_locally": True,
                            "shared_externally": shared_externally,
                            "trigger": TRIGGER, "destination": dest_name}}

    def confirm(self, preview_id, choice, *, confirmed_by_owner=False):
        owner = str(self._owner_getter() or "local")
        self._expire()
        pending = self._pending
        choice_e = str(choice or "").strip().lower()
        base = {"ok": False, "trigger": TRIGGER, "destination": "",
                "stored_count": 0, "duplicate_count": 0, "skipped_count": 0,
                "preview_id": str(preview_id or "")}
        if pending is None or str(preview_id or "") != pending["preview_id"]:
            return {**base, "reason": "no_pending_preview"}
        dest_name = pending["dest"]["destination"]
        base["destination"] = dest_name
        if choice_e not in _CHOICES:
            return {**base, "reason": "bad_choice"}
        if confirmed_by_owner is not True:
            self._record("refused", "owner_confirmation_required", dest_name)
            return {**base, "reason": "owner_confirmation_required"}
        if choice_e == "deny":
            self._pending = None
            self._record("denied", "owner_denied", dest_name,
                         skipped=sum(pending["skipped"].values()))
            return {**base, "ok": True, "reason": "denied", "has_pending": False}
        result = self._execute(pending)
        if result.get("ok"):
            self._pending = None
            if choice_e == "allow_session":
                self._session_consents.add(_dest_key(pending["dest"]))
        return result

    def consolidate(self, records, destination, *, project_id="",
                    shared_with=(), participants=(), ttl_seconds=None,
                    confirmed_by_owner=False):
        """Routine session-time path.

        Executes directly only under an existing exact-destination
        session consent. Otherwise returns approval_required with a
        stored measurable preview the owner can confirm or deny;
        nothing is written silently (Shared included).
        """
        owner = str(self._owner_getter() or "local")
        self._expire()
        ok_dest, dest_reason, dest = _valid_destination(
            destination, project_id, shared_with, participants, ttl_seconds, owner)
        if not ok_dest:
            self._record("refused", dest_reason, "")
            return {"ok": False, "reason": dest_reason, "trigger": TRIGGER,
                    "destination": "", "stored_count": 0, "duplicate_count": 0,
                    "skipped_count": 0}
        if _dest_key(dest) in self._session_consents:
            candidates, reason, skipped, _c = self._build_pending(records, dest)
            if candidates is None:
                self._record("refused", reason, dest["destination"])
                return {"ok": False, "reason": reason, "trigger": TRIGGER,
                        "destination": dest["destination"], "stored_count": 0,
                        "duplicate_count": 0, "skipped_count": sum(skipped.values())}
            if not candidates:
                self._record("refused", "no_eligible_items", dest["destination"],
                             skipped=sum(skipped.values()))
                return {"ok": False, "reason": "no_eligible_items", "trigger": TRIGGER,
                        "destination": dest["destination"], "stored_count": 0,
                        "duplicate_count": 0, "skipped_count": sum(skipped.values())}
            transient = {"preview_id": "", "dest": dest,
                         "candidates": candidates, "skipped": skipped,
                         "expires_at": float(self._clock()) + PREVIEW_TTL_SECONDS}
            return self._execute(transient)
        preview = self.preview(records, destination, project_id=project_id,
                               shared_with=shared_with, participants=participants,
                               ttl_seconds=ttl_seconds)
        if not preview.get("ok"):
            return {**preview, "stored_count": 0, "duplicate_count": 0,
                    "skipped_count": sum(preview.get("skipped", {}).values())}
        return {"ok": False, "reason": "approval_required", "trigger": TRIGGER,
                "destination": dest["destination"],
                "preview_id": preview["preview_id"], "preview": preview,
                "stored_count": 0, "duplicate_count": 0,
                "skipped_count": sum(preview.get("skipped", {}).values())}

    # -- inspect / edit / delete over existing scoped surfaces ----------
    # Slice 93: the panel-facing surface qualifies a row only when
    # it is the owner's OWN learned row - known to this service in
    # RAM, linked by store custody (survives service recreate /
    # bridge reset over the same store), or carrying the learning
    # source it was written with (pre-slice-91 snapshots, which
    # have no custody key yet). Anything else - another owner's
    # row (even a visible shared/project one), a manual/chat row,
    # an unknown id - fails closed as not found / False and stores
    # nothing. Custody keys found this way are adopted back into
    # RAM so later edit/delete tombstone + retarget exactly as in
    # the service that learned the row.
    def _learned_custody_ids(self, store, owner) -> set:
        fn = getattr(store, "learning_custody_entry_ids", None)
        if not callable(fn):
            return set()
        try:
            ids = fn(owner) or set()
        except Exception:  # noqa: BLE001 - foreign store shape only
            return set()
        return {
            i for i in ids
            if isinstance(i, int) and not isinstance(i, bool) and i >= 0
        }

    def _is_learned_row(self, store, owner, entry) -> bool:
        if entry is None or getattr(entry, "owner", None) != owner:
            return False
        if entry.id in self._key_by_entry:
            return True
        if entry.id in self._learned_custody_ids(store, owner):
            return True
        return str(getattr(entry, "source", "")).startswith("learning:")

    def _adopt_learned_row(self, store, entry) -> None:
        if entry.id in self._key_by_entry:
            return
        fn = getattr(store, "learning_custody_key_for_entry", None)
        key = ""
        if callable(fn):
            try:
                key = str(fn(entry.id) or "")
            except Exception:  # noqa: BLE001 - foreign store shape only
                key = ""
        if key:
            self._key_by_entry[entry.id] = key
            self._learned_keys.add(key)

    def _owner_learned_entry(self, entry_id):
        store = self._store_getter()
        owner = str(self._owner_getter() or "local")
        if store is None or isinstance(entry_id, bool) or not isinstance(entry_id, int):
            return None, None
        entry = store.entry_by_id(entry_id, now=float(self._clock()), requester=owner)
        if entry is None or not self._is_learned_row(store, owner, entry):
            return store, None
        self._adopt_learned_row(store, entry)
        return store, entry

    @staticmethod
    def _entry_dict(entry):
        return {
            "id": entry.id,
            "text": entry.text,
            "scope": getattr(entry.scope, "value", str(entry.scope)),
            "project_id": entry.project_id,
            "shared_with": list(entry.shared_with),
            "participants": list(entry.participants),
            "source": entry.source,
        }

    def inspect_learned(self, entry_id):
        _store, entry = self._owner_learned_entry(entry_id)
        return self._entry_dict(entry) if entry is not None else None

    def list_learned(self, scope=None):
        store = self._store_getter()
        owner = str(self._owner_getter() or "local")
        if store is None:
            return []
        try:
            limit = max(1000, int(getattr(store, "cap", 500) or 500))
        except Exception:  # noqa: BLE001 - foreign store shape only
            limit = 1000
        rows = store.recall(owner, scope=scope, limit=limit,
                            now=float(self._clock()))
        out = []
        for entry in rows or []:
            if self._is_learned_row(store, owner, entry):
                self._adopt_learned_row(store, entry)
                out.append(self._entry_dict(entry))
        return out

    def delete_learned(self, entry_id) -> bool:
        store, entry = self._owner_learned_entry(entry_id)
        owner = str(self._owner_getter() or "local")
        if store is None or entry is None:
            return False
        fingerprint = self._entry_fingerprint(owner, entry)
        dest_name = getattr(entry.scope, "value", str(entry.scope))
        # confirmed=True is the owner delete tap on this surface; the
        # store still owner/gateway-checks it. The deterministic key
        # stays in _learned_keys so a re-run cannot resurrect it.
        ok = store.forget(owner, entry.id, now=float(self._clock()), confirmed=True)
        if ok:
            self._key_by_entry.pop(entry.id, None)
            # Slice 91: custody key stays as a tombstone (detached
            # from the deleted row) so a restart cannot resurrect.
            self._custody_call(store, "learning_custody_detach", entry.id)
            # Slice 93: fingerprint tombstone covers rows with no
            # custody key (pre-slice-91 snapshots) the same way.
            self._tombstone_record(
                store, fingerprint, owner, dest_name,
                str(getattr(entry, "project_id", "") or ""))
            self._record("deleted", "ok", dest_name)
        return bool(ok)

    def edit_learned(self, entry_id, new_text):
        store, entry = self._owner_learned_entry(entry_id)
        owner = str(self._owner_getter() or "local")
        dest_name = getattr(entry.scope, "value", str(entry.scope)) if entry else ""
        fail = {"ok": False, "destination": dest_name, "entry_id": entry_id}
        if store is None or entry is None:
            return {**fail, "reason": "not_found"}
        if not isinstance(new_text, str) or not new_text.strip():
            return {**fail, "reason": "empty_text"}
        clean = redact(new_text.strip())
        if not clean or len(clean) > MAX_ENTRY_CHARS:
            return {**fail, "reason": "item_too_long"}
        if _credential_like(clean):
            return {**fail, "reason": "credential_like"}
        kwargs = {"source": entry.source, "now": float(self._clock())}
        if dest_name == "project":
            kwargs["project_id"] = entry.project_id
            kwargs["participants"] = list(entry.participants)
        elif dest_name == "shared":
            kwargs["shared_with"] = list(entry.shared_with)
        elif dest_name == "temporary":
            if entry.expires_at is None:
                return {**fail, "reason": "missing_ttl"}
            remaining = int(float(entry.expires_at) - float(self._clock()))
            if remaining <= 0:
                return {**fail, "reason": "expired"}
            kwargs["ttl_seconds"] = remaining
        if not store.forget(owner, entry.id, now=float(self._clock()), confirmed=True):
            return {**fail, "reason": "store_refused"}
        new_id = store.remember(owner, clean, dest_name, **kwargs)
        if not isinstance(new_id, int) or new_id < 0:
            # Best-effort restore of the original item in its scope.
            restore_kwargs = dict(kwargs)
            store.remember(owner, entry.text, dest_name, **restore_kwargs)
            return {**fail, "reason": "store_refused"}
        key = self._key_by_entry.pop(entry.id, None)
        if key is not None:
            self._key_by_entry[new_id] = key
        # Slice 91: custody follows the edit to the new row id, so
        # re-running the original record after a restart is still
        # a duplicate, never a resurrection of the pre-edit text.
        self._custody_call(store, "learning_custody_retarget", entry.id, new_id)
        # Slice 93: tombstone the pre-edit fingerprint too, which
        # is the only linkage a custody-less pre-91 row has.
        self._tombstone_record(
            store, self._entry_fingerprint(owner, entry), owner,
            dest_name, str(getattr(entry, "project_id", "") or ""))
        self._record("edited", "ok", dest_name)
        return {"ok": True, "reason": "ok", "destination": dest_name,
                "entry_id": new_id, "previous_entry_id": entry.id}

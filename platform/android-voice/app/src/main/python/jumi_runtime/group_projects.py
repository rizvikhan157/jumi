"""Slice 139: multi-member group projects over pairwise primitives.

Additive layer only. The shipped pairwise world stays untouched:
PeerE2EBook pins, NetworkPermissionLedger grants, SharedProject
(owner + one peer) and encrypt_text/decrypt_packet keep their exact
semantics. A group here is owner-managed membership over the SAME
project resource id:

  * only PINNED peers can join (the caller supplies the pinned set
    from PeerE2EBook.status_dict; this module never pins by itself);
  * membership alone grants nothing - joining records two explicit
    ledger grants per member: owner -> member ("read") and
    member -> owner ("write", "read"), both on resource
    ("project", project_id);
  * remove marks the member removed and revokes the owner-made
    grant. The member-made grant to the owner is NOT revoked here:
    the shipped ledger rule is grantor-only revoke, so only the
    member (grantor) may revoke it. Group publish excludes removed
    members immediately regardless, and nothing in this module
    claims the member-made grant is gone;
  * publish fan-out encrypts SEPARATELY per active member through
    the caller's encrypt function (the shipped
    PeerE2EBook.encrypt_text). There is no group key and no shared
    plaintext packet. Results are metadata-only (peer id, ok,
    reason, msg id) - never the entry text.

Real-ledger completion: create/add also register the pinned members
as participants of an active group project in the ledger when the
ledger supports it (register_group_participants), and remove
unregisters them. can_collaborate still requires BOTH registration
and an explicit active grant, so mere grant possession without
registration (or registration without a grant) still fails closed.

Membership records live in this book (RAM). Grants persist through
the ledger's own snapshot path; membership itself does not survive a
restart unless a host replays it. Callers must not claim otherwise.
"""

from typing import Any, Callable

from .network import ResourceKind

_MAX_ID_LEN = 128
_MAX_MEMBERS = 64


def _clean_id(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    cleaned = value.strip()
    if not cleaned or len(cleaned) > _MAX_ID_LEN:
        return ""
    for ch in cleaned:
        if ch.isspace() or ord(ch) < 32 or ord(ch) == 127:
            return ""
    return cleaned


def _clean_members(values: Any) -> list[str] | None:
    if not isinstance(values, (list, tuple)):
        return None
    out: list[str] = []
    for value in values:
        member = _clean_id(value)
        if not member:
            return None
        if member not in out:
            out.append(member)
    return out


class GroupBook:
    """Owner-managed multi-member groups on one project resource."""

    def __init__(self, ledger: Any) -> None:
        self._ledger = ledger
        self._groups: dict[str, dict[str, Any]] = {}

    # -- internal ---------------------------------------------------------

    def _grant_pair(self, pid: str, owner: str, member: str) -> tuple[str, str]:
        out_id = self._ledger.grant(
            owner, member, ResourceKind.PROJECT, pid, ("read",)
        )
        if not out_id:
            return "", ""
        in_id = self._ledger.grant(
            member, owner, ResourceKind.PROJECT, pid, ("write", "read")
        )
        if not in_id:
            # Roll back the owner-made grant; never leave half a pair.
            self._ledger.revoke(out_id, owner)
            return "", ""
        return out_id, in_id

    def _revoke_out(self, pid: str, owner: str, entry: dict[str, Any]) -> None:
        gid = entry.get("grant_out") or ""
        if gid:
            self._ledger.revoke(gid, owner)
            entry["grant_out"] = ""
            entry["revoked_out"] = True

    def _register(self, pid: str, owner: str, members: Any) -> bool:
        fn = getattr(self._ledger, "register_group_participants", None)
        if not callable(fn):
            return True  # test doubles without registration support
        try:
            return bool(fn(pid, owner, list(members)))
        except Exception:  # noqa: BLE001 - faulty ledger fails closed
            return False

    def _unregister(self, pid: str, owner: str, member: str) -> None:
        fn = getattr(self._ledger, "unregister_group_participant", None)
        if callable(fn):
            try:
                fn(pid, owner, member)
            except Exception:  # noqa: BLE001 - revoke already applied
                pass

    # -- create / add / remove ---------------------------------------------

    def create(self, project_id: Any, owner: Any, members: Any,
               pinned: Any) -> tuple[bool, str]:
        pid = _clean_id(project_id)
        own = _clean_id(owner)
        cleaned = _clean_members(members)
        if not pid or not own or cleaned is None or not cleaned:
            return False, "bad_group_context"
        if len(cleaned) > _MAX_MEMBERS:
            return False, "too_many_members"
        if own in cleaned:
            return False, "bad_member"
        if pid in self._groups:
            return False, "group_exists"
        pinned_set = set(pinned or ())  # caller-supplied pinned peers
        for member in cleaned:
            if member not in pinned_set:
                return False, "peer_not_pinned"
        entries: dict[str, dict[str, Any]] = {}
        for member in cleaned:
            out_id, in_id = self._grant_pair(pid, own, member)
            if not out_id:
                for prev in entries.values():
                    self._revoke_out(pid, own, prev)
                return False, "grant_failed"
            entries[member] = {
                "status": "active",
                "grant_out": out_id,
                "grant_in": in_id,
                "revoked_out": False,
            }
        if not self._register(pid, own, cleaned):
            for prev in entries.values():
                self._revoke_out(pid, own, prev)
            return False, "grant_failed"
        self._groups[pid] = {"owner": own, "members": entries}
        return True, "ok"

    def add_member(self, project_id: Any, actor: Any, member: Any,
                   pinned: Any) -> tuple[bool, str]:
        pid = _clean_id(project_id)
        own = _clean_id(actor)
        who = _clean_id(member)
        group = self._groups.get(pid)
        if group is None:
            return False, "group_not_found"
        if not own or own != group["owner"]:
            return False, "not_owner"
        if not who or who == own:
            return False, "bad_member"
        if who not in set(pinned or ()):
            return False, "peer_not_pinned"
        existing = group["members"].get(who)
        if existing is not None and existing.get("status") == "active":
            return False, "member_exists"
        if len([m for m in group["members"].values()
                if m.get("status") == "active"]) >= _MAX_MEMBERS:
            return False, "too_many_members"
        out_id, in_id = self._grant_pair(pid, own, who)
        if not out_id:
            return False, "grant_failed"
        if not self._register(pid, own, [who]):
            self._ledger.revoke(out_id, own)
            return False, "grant_failed"
        group["members"][who] = {
            "status": "active",
            "grant_out": out_id,
            "grant_in": in_id,
            "revoked_out": False,
        }
        return True, "ok"

    def remove_member(self, project_id: Any, actor: Any,
                      member: Any) -> tuple[bool, str]:
        pid = _clean_id(project_id)
        own = _clean_id(actor)
        who = _clean_id(member)
        group = self._groups.get(pid)
        if group is None:
            return False, "group_not_found"
        if not own or own != group["owner"]:
            return False, "not_owner"
        entry = group["members"].get(who)
        if entry is None or entry.get("status") != "active":
            return False, "member_not_found"
        self._revoke_out(pid, own, entry)
        self._unregister(pid, own, who)
        entry["status"] = "removed"
        return True, "ok"

    # -- reads --------------------------------------------------------------

    def list_groups(self, owner: Any) -> list[dict[str, Any]]:
        own = _clean_id(owner)
        out: list[dict[str, Any]] = []
        for pid in sorted(self._groups):
            group = self._groups[pid]
            if group["owner"] != own:
                continue
            active = sum(
                1 for m in group["members"].values()
                if m.get("status") == "active"
            )
            out.append({
                "project_id": pid,
                "owner_jumi": own,
                "member_count": active,
            })
        return out

    def members_status(self, project_id: Any, actor: Any) -> list[dict[str, Any]]:
        pid = _clean_id(project_id)
        own = _clean_id(actor)
        group = self._groups.get(pid)
        if group is None or own != group["owner"]:
            return []
        out: list[dict[str, Any]] = []
        for member in sorted(group["members"]):
            entry = group["members"][member]
            out.append({
                "peer_jumi": member,
                "status": entry.get("status", ""),
                "granted": bool(entry.get("grant_out"))
                and not entry.get("revoked_out"),
            })
        return out

    def active_members(self, project_id: Any) -> list[str]:
        group = self._groups.get(_clean_id(project_id))
        if group is None:
            return []
        return sorted(
            member for member, entry in group["members"].items()
            if entry.get("status") == "active"
        )

    # -- publish fan-out ------------------------------------------------------

    def publish(self, project_id: Any, actor: Any, text: Any,
                encrypt_fn: Callable[..., Any], *, flow_id: Any,
                pairing_id: Any, msg_prefix: Any) -> dict[str, Any]:
        """Encrypt separately per active member. Metadata-only results.

        encrypt_fn is called as encrypt_fn(text, recipient_jumi=...,
        flow_id=..., pairing_id=..., msg_id=..., project_id=...) and
        must return (packet_or_none, reason) like encrypt_text.
        Packets are returned for the host to send through the
        existing relay/LAN paths; this module sends nothing itself.
        """
        pid = _clean_id(project_id)
        own = _clean_id(actor)
        flow = _clean_id(flow_id)
        pairing = _clean_id(pairing_id)
        prefix = _clean_id(msg_prefix)
        group = self._groups.get(pid)
        if group is None:
            return {"ok": False, "reason": "group_not_found",
                    "sent": 0, "failed": 0, "results": [], "packets": []}
        if not own or own != group["owner"]:
            return {"ok": False, "reason": "not_owner",
                    "sent": 0, "failed": 0, "results": [], "packets": []}
        if not flow or not pairing or not prefix or not isinstance(text, str):
            return {"ok": False, "reason": "bad_publish_context",
                    "sent": 0, "failed": 0, "results": [], "packets": []}
        results: list[dict[str, Any]] = []
        packets: list[dict[str, Any]] = []
        sent = 0
        failed = 0
        for member in self.active_members(pid):
            msg_id = "%s-%s" % (prefix, member)
            try:
                packet, reason = encrypt_fn(
                    text,
                    recipient_jumi=member,
                    flow_id=flow,
                    pairing_id=pairing,
                    msg_id=msg_id,
                    project_id=pid,
                )
            except Exception:  # noqa: BLE001 - one bad member never stops fan-out
                packet, reason = None, "e2e_unavailable"
            ok = packet is not None and reason == "ok"
            if ok:
                sent += 1
                packets.append({
                    "peer_jumi": member,
                    "msg_id": msg_id,
                    "packet": packet,
                })
            else:
                failed += 1
            results.append({
                "peer_jumi": member,
                "ok": bool(ok),
                "reason": str(reason or "failed"),
                "msg_id": msg_id,
            })
        return {
            "ok": failed == 0 and sent > 0,
            "reason": "ok" if failed == 0 else "partial_failed",
            "sent": sent,
            "failed": failed,
            "results": results,
            "packets": packets,
        }

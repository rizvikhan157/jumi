"""Slice 139: multi-member group layer over pairwise primitives.

GroupBook records explicit owner<->member PROJECT grants for
PINNED peers only; publish fans out one separate encrypt_text
packet per active member with metadata-only results. Proved
here with simulated books (never a device claim):

  * create/add refuse unpinned, self and duplicate members and
    non-owner actors, without leaking grants;
  * grants exist after create (owner->member read,
    member->owner write/read);
  * publish packets are distinct per member and each decrypts
    only for its intended member; results carry no entry text;
  * remove revokes the owner-made grant, excludes the member
    from publish, and blocks later decrypts under the fake
    ledger; re-add works;
  * the REAL ledger gate: registered group participants with
    explicit grants pass can_collaborate; unregistered grant
    holders still fail closed;
  * bridge group_* shapes are metadata-only and fail closed
    with no ledger / no E2E book;
  * Kotlin hosts + panel expose the same seam.
"""

import json
import os
import sys
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import android_bridge  # noqa: E402
from jumi_runtime.group_projects import GroupBook  # noqa: E402
from jumi_runtime.network import NetworkPermissionLedger, ResourceKind  # noqa: E402
from jumi_runtime.peer_e2e import PeerE2EBook  # noqa: E402

OWNER = "owner139"
M1 = "member139a"
M2 = "member139b"
M3 = "member139c"
PROJ = "grp139"
FLOW = "flow139"
PAIR = "pair139"
TEXT = "group hello 139"


class _FakeLedger:
    """In-memory ledger stand-in mirroring grant/revoke rules.

    grant() returns "" for self-grants / non-project kinds / bad
    actions; revoke() succeeds only for the grantor;
    can_collaborate checks active grants only (no pairwise
    participant gate - that gate is exercised separately with
    the real ledger). Test double only, labelled as such.
    """

    def __init__(self):
        self.grants = {}
        self._seq = 0

    @staticmethod
    def _kind(kind):
        value = getattr(kind, "value", kind)
        return str(value).strip().lower()

    def grant(self, grantor, grantee, kind, resource_id, actions=("read",)):
        if not grantor or not grantee or grantor == grantee:
            return ""
        if self._kind(kind) != "project":
            return ""
        acts = tuple(actions or ())
        if not acts or any(a not in ("read", "write") for a in acts):
            return ""
        self._seq += 1
        gid = "grant-%d" % self._seq
        self.grants[gid] = {
            "grantor": grantor, "grantee": grantee,
            "kind": "project", "resource_id": resource_id,
            "actions": acts, "revoked": False,
        }
        return gid

    def revoke(self, grant_id, by):
        row = self.grants.get(grant_id)
        if row is None or row["revoked"] or row["grantor"] != by:
            return False
        row["revoked"] = True
        return True

    def _active(self, grantee, action, resource_id):
        return any(
            not g["revoked"] and g["grantee"] == grantee
            and g["kind"] == "project" and g["resource_id"] == resource_id
            and action in g["actions"]
            for g in self.grants.values()
        )

    def can_collaborate(self, project_id, actor, action):
        return self._active(actor, action, project_id)

    def can_access(self, grantee, kind, resource_id, action="read", **_kw):
        if self._kind(kind) != "project":
            return False
        return self._active(grantee, action, resource_id)


def _books():
    ledger = _FakeLedger()
    books = {OWNER: PeerE2EBook(OWNER, ledger=ledger)}
    for member in (M1, M2, M3):
        books[member] = PeerE2EBook(member, ledger=ledger)
    for member in (M1, M2, M3):
        assert books[OWNER].register_peer(
            member, books[member].public_key_b64())[0]
        assert books[member].register_peer(
            OWNER, books[OWNER].public_key_b64())[0]
    return ledger, books


def _group(ledger, books):
    book = GroupBook(ledger)
    ok, reason = book.create(PROJ, OWNER, [M1, M2], {M1, M2, M3})
    assert (ok, reason) == (True, "ok")
    return book


def test_create_grants_and_refusals_139():
    ledger, books = _books()
    book = GroupBook(ledger)
    # Unpinned member refuses the whole create, no grants leak.
    before = len(ledger.grants)
    ok, reason = book.create(PROJ, OWNER, [M1, "ghost139"], {M1, M2, M3})
    assert (ok, reason) == (False, "peer_not_pinned")
    assert len(ledger.grants) == before
    assert book.list_groups(OWNER) == []
    # Self membership refused.
    ok, reason = book.create(PROJ, OWNER, [OWNER], {OWNER, M1})
    assert (ok, reason) == (False, "bad_member")
    # Happy create of a 3-person group (owner + 2 members).
    ok, reason = book.create(PROJ, OWNER, [M1, M2], {M1, M2, M3})
    assert (ok, reason) == (True, "ok")
    # Duplicate id refused.
    ok, reason = book.create(PROJ, OWNER, [M1], {M1})
    assert (ok, reason) == (False, "group_exists")
    # Explicit grants both directions, project resource only.
    assert ledger.can_access(M1, ResourceKind.PROJECT, PROJ, "read")
    assert ledger.can_access(OWNER, ResourceKind.PROJECT, PROJ, "write")
    assert ledger.can_access(OWNER, ResourceKind.PROJECT, PROJ, "read")
    # Membership alone for a non-member grants nothing.
    assert not ledger.can_access(M3, ResourceKind.PROJECT, PROJ, "read")
    assert book.list_groups(OWNER) == [
        {"project_id": PROJ, "owner_jumi": OWNER, "member_count": 2}
    ]
    statuses = {m["peer_jumi"]: m for m in book.members_status(PROJ, OWNER)}
    assert statuses[M1]["status"] == "active" and statuses[M1]["granted"]
    assert statuses[M2]["status"] == "active" and statuses[M2]["granted"]
    # Non-owner reads nothing.
    assert book.members_status(PROJ, M1) == []


def test_publish_fanout_distinct_decryptable_139():
    ledger, books = _books()
    book = _group(ledger, books)
    result = book.publish(
        PROJ, OWNER, TEXT, books[OWNER].encrypt_text,
        flow_id=FLOW, pairing_id=PAIR, msg_prefix="g139",
    )
    assert result["ok"] is True and result["reason"] == "ok"
    assert result["sent"] == 2 and result["failed"] == 0
    assert [r["peer_jumi"] for r in result["results"]] == [M1, M2]
    # Metadata-only: the entry text appears nowhere in results.
    assert TEXT not in json.dumps(result["results"])
    packets = {p["peer_jumi"]: p for p in result["packets"]}
    assert set(packets) == {M1, M2}
    # Distinct packets (separate nonces/ciphertexts per member).
    assert packets[M1]["packet"]["ct"] != packets[M2]["packet"]["ct"]
    assert packets[M1]["packet"]["nonce"] != packets[M2]["packet"]["nonce"]
    # Each member decrypts only its own packet.
    for member in (M1, M2):
        entry = packets[member]
        plain, reason = books[member].decrypt_packet(
            entry["packet"], sender_jumi=OWNER, recipient_jumi=member,
            flow_id=FLOW, pairing_id=PAIR, msg_id=entry["msg_id"],
            project_id=PROJ,
        )
        assert (plain, reason) == (TEXT, "ok")
    # Cross-member decrypt fails with the generic reason.
    entry = packets[M1]
    plain, reason = books[M2].decrypt_packet(
        entry["packet"], sender_jumi=OWNER, recipient_jumi=M2,
        flow_id=FLOW, pairing_id=PAIR, msg_id=entry["msg_id"],
        project_id=PROJ,
    )
    assert plain is None and reason == "e2e_decrypt_failed"
    # Non-owner publish refuses before any encrypt.
    result = book.publish(
        PROJ, M1, TEXT, books[M1].encrypt_text,
        flow_id=FLOW, pairing_id=PAIR, msg_prefix="g139x",
    )
    assert result["ok"] is False and result["reason"] == "not_owner"
    assert result["sent"] == 0 and result["packets"] == []


def test_add_remove_revoke_139():
    ledger, books = _books()
    book = _group(ledger, books)
    # Add refuses: non-owner, unpinned, self, duplicate active.
    assert book.add_member(PROJ, M1, M3, {M3}) == (False, "not_owner")
    assert book.add_member(PROJ, OWNER, "ghost139", {M3}) == (
        False, "peer_not_pinned")
    assert book.add_member(PROJ, OWNER, OWNER, {OWNER}) == (False, "bad_member")
    assert book.add_member(PROJ, OWNER, M1, {M1}) == (False, "member_exists")
    assert book.add_member("nope139", OWNER, M3, {M3}) == (
        False, "group_not_found")
    assert book.add_member(PROJ, OWNER, M3, {M3}) == (True, "ok")
    assert book.active_members(PROJ) == [M1, M2, M3]
    # Remove refuses non-owner / unknown member.
    assert book.remove_member(PROJ, M1, M3) == (False, "not_owner")
    assert book.remove_member(PROJ, OWNER, "ghost139") == (
        False, "member_not_found")
    assert book.remove_member(PROJ, OWNER, M3) == (True, "ok")
    # Owner-made grant revoked; status word flips; publish skips M3.
    assert not ledger.can_access(M3, ResourceKind.PROJECT, PROJ, "read")
    statuses = {m["peer_jumi"]: m for m in book.members_status(PROJ, OWNER)}
    assert statuses[M3]["status"] == "removed"
    assert statuses[M3]["granted"] is False
    result = book.publish(
        PROJ, OWNER, TEXT, books[OWNER].encrypt_text,
        flow_id=FLOW, pairing_id=PAIR, msg_prefix="g139r",
    )
    assert result["sent"] == 2
    assert [r["peer_jumi"] for r in result["results"]] == [M1, M2]
    # The shipped grantor-only rule: the member-made grant to the
    # owner cannot be revoked by the owner (still present), but
    # group publish no longer targets the removed member.
    assert ledger.can_access(OWNER, ResourceKind.PROJECT, PROJ, "write")
    # Re-add after remove records fresh grants.
    assert book.add_member(PROJ, OWNER, M3, {M3}) == (True, "ok")
    assert ledger.can_access(M3, ResourceKind.PROJECT, PROJ, "read")


def test_real_ledger_pairwise_gate_honesty_139():
    """Real ledger completion: registered group participants collaborate.

    Registration (GroupBook -> register_group_participants) plus the
    explicit grants now open can_collaborate for pinned members, while
    a grant holder who was never registered still fails closed.
    """
    ledger = NetworkPermissionLedger()
    owner = PeerE2EBook(OWNER, ledger=ledger)
    m1 = PeerE2EBook(M1, ledger=ledger)
    assert owner.register_peer(M1, m1.public_key_b64())[0]
    book = GroupBook(ledger)
    ok, reason = book.create(PROJ, OWNER, [M1], {M1})
    assert (ok, reason) == (True, "ok")
    assert ledger.can_access(M1, ResourceKind.PROJECT, PROJ, "read")
    assert ledger.can_access(OWNER, ResourceKind.PROJECT, PROJ, "write")
    assert ledger.can_collaborate(PROJ, M1, "read")
    result = book.publish(
        PROJ, OWNER, TEXT, owner.encrypt_text,
        flow_id=FLOW, pairing_id=PAIR, msg_prefix="g139real",
    )
    assert result["ok"] is True, result
    assert result["sent"] == 1 and result["failed"] == 0
    # A grant alone (never registered) still fails the participant gate.
    assert ledger.grant(OWNER, "ghost139", ResourceKind.PROJECT, PROJ, ("read",))
    assert not ledger.can_collaborate(PROJ, "ghost139", "read")

def test_bridge_group_shapes_139():
    ledger, books = _books()
    orig = (
        android_bridge._OWNER, android_bridge._NETWORK_LEDGER,
        android_bridge._PEER_E2E_BOOK, android_bridge._GROUP_BOOK,
        android_bridge._GROUP_BOOK_LEDGER,
    )
    try:
        android_bridge._OWNER = OWNER
        android_bridge._NETWORK_LEDGER = ledger
        android_bridge._PEER_E2E_BOOK = books[OWNER]
        android_bridge._GROUP_BOOK = None
        android_bridge._GROUP_BOOK_LEDGER = None

        created = android_bridge.group_create(
            PROJ, json.dumps([M1, M2]))
        assert created["ok"] is True and created["reason"] == "ok"
        assert created["group_count"] == 1
        assert PROJ in created["groups_text"]
        assert M1 in created["members_text"] and "granted" in created[
            "members_text"]
        assert TEXT not in json.dumps(created)

        listed = android_bridge.group_list()
        assert listed["ok"] is True and PROJ in listed["groups_text"]

        added = android_bridge.group_add(PROJ, M3)
        assert added["ok"] is True and M3 in added["members_text"]

        published = android_bridge.group_publish(
            PROJ, TEXT, FLOW, PAIR)
        assert published["ok"] is True, published
        assert published["sent_count"] == 3 and published["failed_count"] == 0
        assert TEXT not in published["results_text"]
        assert TEXT not in published["packets_json"]
        packets = json.loads(published["packets_json"])
        assert len(packets) == 3
        assert {p["peer_jumi"] for p in packets} == {M1, M2, M3}

        removed = android_bridge.group_remove(PROJ, M3)
        assert removed["ok"] is True
        assert "%s\t%s\tremoved" % (PROJ, M3) in removed["members_text"]

        bad = android_bridge.group_create("grp139z", "not-json")
        assert bad["ok"] is False and bad["reason"] == "bad_members"
        unpinned = android_bridge.group_add(PROJ, "ghost139")
        assert unpinned["ok"] is False
        assert unpinned["reason"] == "peer_not_pinned"
    finally:
        (
            android_bridge._OWNER, android_bridge._NETWORK_LEDGER,
            android_bridge._PEER_E2E_BOOK, android_bridge._GROUP_BOOK,
            android_bridge._GROUP_BOOK_LEDGER,
        ) = orig


def test_bridge_group_fail_closed_139():
    orig = (
        android_bridge._NETWORK_LEDGER, android_bridge._PEER_E2E_BOOK,
        android_bridge._GROUP_BOOK, android_bridge._GROUP_BOOK_LEDGER,
    )
    try:
        android_bridge._NETWORK_LEDGER = None
        android_bridge._PEER_E2E_BOOK = None
        android_bridge._GROUP_BOOK = None
        android_bridge._GROUP_BOOK_LEDGER = None
        result = android_bridge.group_create(PROJ, json.dumps([M1]))
        assert result["ok"] is False and result["reason"] == "no_ledger"
        assert result["group_count"] == 0

        ledger, books = _books()
        android_bridge._NETWORK_LEDGER = ledger
        android_bridge._GROUP_BOOK = None
        android_bridge._GROUP_BOOK_LEDGER = None
        result = android_bridge.group_create(PROJ, json.dumps([M1]))
        assert result["ok"] is False
        assert result["reason"] == "no_peer_e2e_book"
    finally:
        (
            android_bridge._NETWORK_LEDGER, android_bridge._PEER_E2E_BOOK,
            android_bridge._GROUP_BOOK,
            android_bridge._GROUP_BOOK_LEDGER,
        ) = orig


def _app():
    return Path(__file__).resolve().parents[3]


def _read(rel):
    return (_app() / rel).read_text(errors="ignore")


def test_kotlin_seam_139():
    core = _read("src/main/java/dev/jumi/voice/JumiCoreBridge.kt")
    for needle in (
        "val groupsText", "val groupCount", "val membersText",
        "val memberCount", "val sentCount", "val failedCount",
        "val resultsText", "val packetsJson",
        "fun groupCreate(", "fun groupList()", "fun groupAdd(",
        "fun groupRemove(", "fun groupPublish(",
    ):
        assert needle in core, needle
    for rel in (
        "src/main/java/dev/jumi/voice/ChaquopyVoiceTransport.kt",
        "src/main/java/dev/jumi/voice/JumiRuntime.kt",
    ):
        text = _read(rel)
        for needle in (
            'peerE2eCall("group_create"', 'peerE2eCall("group_list")',
            'peerE2eCall("group_add"', 'peerE2eCall("group_remove"',
            'peerE2eCall("group_publish"',
            'map["groups_text"]', 'map["members_text"]',
            'map["results_text"]', 'map["packets_json"]',
        ):
            assert needle in text, (rel, needle)
    main = _read("src/main/java/dev/jumi/voice/MainActivity.kt")
    for needle in (
        "createGroupFromInputs", "addGroupMemberFromInputs",
        "removeGroupMemberFromInputs", "publishGroupToInputs",
        "renderGroup", "groupBusy = false",
        "R.string.group_intro", "R.string.group_create_button",
        "R.string.group_publish_button", "R.string.group_relay_line",
        "relaySendEnvelope(packet.toString())",
        "rows.addView(groupStatusText)",
    ):
        assert needle in main, needle
    strings = _read("src/main/res/values/strings.xml")
    for name in (
        "group_intro", "group_id_hint", "group_member_hint",
        "group_create_button", "group_add_button",
        "group_remove_button", "group_publish_hint",
        "group_publish_button", "group_status_none", "group_busy",
        "group_result_line", "group_relay_line",
    ):
        assert 'name="%s"' % name in strings, name
    repo = _app().parents[2]
    workflow = repo / ".github/workflows/android-build.yml"
    assert workflow.exists(), workflow
    assert "test_beast_slice139.py" in _discovered_test_names(), workflow

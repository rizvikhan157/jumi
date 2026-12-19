"""Code-side device-proof harness only. No device proof exists yet.

This module is the ready-to-run checklist structure for proving the
current build on a real phone. It does not run on a phone, it does
not collect evidence by itself, and it never upgrades a record to
device-verified unless every required evidence field is present and
well-formed. The matching human procedure lives in
``docs/PIXEL_PROOF_CHECKLIST.md``; every case id below must appear
there (enforced by tests), so code and checklist cannot drift apart.

Original Jumi code, stdlib only. It claims nothing about any device:
with no records supplied, the verified count is zero.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProofCase:
    case_id: str
    title: str
    area: str
    prerequisites: tuple[str, ...]
    steps: tuple[str, ...]
    evidence_required: tuple[str, ...]
    pass_criteria: str


#: Evidence fields a record must carry before it may count as verified.
REQUIRED_EVIDENCE_FIELDS = (
    "commit_sha",
    "ci_run",
    "apk_sha256",
    "device_model",
    "android_version",
    "evidence_refs",
    "steps_taken",
    "result",
)

_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_APK_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

PROOF_CASES: tuple[ProofCase, ...] = (
    ProofCase(
        case_id="pixel-install-smoke",
        title="Pixel install and basic surfaces smoke",
        area="install",
        prerequisites=(
            "APK from the CI run whose head_sha equals the commit under test",
            "APK SHA-256 compared against the CI log before installing",
        ),
        steps=(
            "Install the lite APK on the phone",
            "Cold-start the app and screenshot the clean chat",
            "Send one typed message and record the exact reply text",
            "Exercise the voice test flow and record Heard/Said lines",
            "Confirm once and deny once on a confirmation-gated action",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "App installs, opens without crashing, and each probe returns "
            "either the expected honest reply or a recorded failure text"
        ),
    ),
    ProofCase(
        case_id="pocket-repo-link-run",
        title="Repo link inspect, approve, and isolated run on device",
        area="pocket_runtime",
        prerequisites=(
            "pixel-install-smoke passed on the same APK",
            "a small compatible public https test repository",
        ),
        steps=(
            "Paste the repository link in Jumi and run inspect",
            "Verify the compatibility/security result is shown before any run",
            "Approve only the isolated run; confirm network stays off by default",
            "Let the run finish or trip the kill switch and record the result",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "Inspection precedes execution, nothing runs without approval, "
            "and the recorded result matches the on-device outcome"
        ),
    ),
    ProofCase(
        case_id="copilot-proof-1-background",
        title="Copilot Proof 1: background work while user uses another app",
        area="copilot_live",
        prerequisites=(
            "pixel-install-smoke passed on the same APK",
            "a supported local repository-analysis task",
        ),
        steps=(
            "Start the local repository analysis task in Jumi",
            "Leave Jumi and use another app on the same phone",
            "Return to Jumi and verify progress and final results",
            "Check the foreground notification progress while away",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "Task progress/results are correct after the user used another "
            "app; no hidden preview or recording is implied"
        ),
    ),
    ProofCase(
        case_id="copilot-proof-2-takeover",
        title="Copilot Proof 2: user takeover without conflicting input",
        area="copilot_live",
        prerequisites=(
            "pixel-install-smoke passed on the same APK",
            "a supported interactive task with explicit screen consent",
        ),
        steps=(
            "Start the task in shared-screen mode with explicit consent",
            "Take control from the Live view during the task",
            "Verify Jumi stops driving input immediately after takeover",
            "Record battery/RAM observations and Android limitations as seen",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "Takeover is immediate, inputs never conflict, and stop works "
            "for the whole workspace"
        ),
    ),
    ProofCase(
        case_id="live-view-honesty",
        title="Live view honesty: consent-gated preview and timeline",
        area="copilot_live",
        prerequisites=(
            "pixel-install-smoke passed on the same APK",
        ),
        steps=(
            "Open Live view with no screen consent granted",
            "Verify the preview reports unavailable/consent-required, not a fake image",
            "Grant per-session consent and verify the timeline shows actions/results",
            "Verify Pause, Resume, Stop, and Continue in Background controls",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "No fake preview without consent+surface; timeline shows actions "
            "and results, never hidden reasoning"
        ),
    ),
    ProofCase(
        case_id="network-two-phone-project",
        title="Two-phone paired shared project with revoke",
        area="jumi_network",
        prerequisites=(
            "pixel-install-smoke passed on both phones with the same commit",
            "second phone available for pairing",
        ),
        steps=(
            "Pair/pin the second phone on both devices",
            "Create a shared project and grant the peer project access only",
            "Send one project sync entry and verify it on the other phone",
            "Revoke the grant and verify further sync is refused",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "Sync works only for the pinned peer within the granted project "
            "scope and stops after revoke"
        ),
    ),
    ProofCase(
        case_id="deep-phone-control-setup",
        title="Deep phone control one-time setup, use, and revoke-all",
        area="phone_control",
        prerequisites=(
            "pixel-install-smoke passed on the same APK",
            "owner present to enable Android settings toggles manually",
        ),
        steps=(
            "Enable only the required toggles in Android Settings (one-time)",
            "Set one distraction limit by voice/text and verify the rule",
            "Grant per-session screen consent only for a screen task",
            "Run revoke-all and verify permissions/rules are cleared",
        ),
        evidence_required=REQUIRED_EVIDENCE_FIELDS,
        pass_criteria=(
            "No password or silent enablement is involved; every capability "
            "stops immediately on revoke-all"
        ),
    ),
)

_CASES_BY_ID = {case.case_id: case for case in PROOF_CASES}


def proof_case_ids() -> list[str]:
    return [case.case_id for case in PROOF_CASES]


def get_proof_case(case_id: Any) -> ProofCase | None:
    if not isinstance(case_id, str):
        return None
    return _CASES_BY_ID.get(case_id)


def _evidence_errors(evidence: Any) -> list[str]:
    if not isinstance(evidence, dict):
        return ["missing_evidence:all"]
    errors: list[str] = []
    for field in REQUIRED_EVIDENCE_FIELDS:
        value = evidence.get(field)
        if value is None or value == "" or value == [] or value == ():
            errors.append("missing_evidence:" + field)
            continue
        if field == "commit_sha" and not _COMMIT_SHA_RE.match(str(value).strip().lower()):
            errors.append("evidence_malformed:commit_sha")
        elif field == "apk_sha256" and not _APK_SHA256_RE.match(str(value).strip().lower()):
            errors.append("evidence_malformed:apk_sha256")
        elif field in ("ci_run", "device_model", "android_version", "result"):
            if not isinstance(value, str) or not value.strip():
                errors.append("evidence_malformed:" + field)
        elif field in ("evidence_refs", "steps_taken"):
            if not isinstance(value, (list, tuple)) or not all(
                isinstance(v, str) and v.strip() for v in value
            ):
                errors.append("evidence_malformed:" + field)
    return errors


def validate_proof_record(record: Any) -> list[str]:
    """Fail-closed validation of one proof record.

    A record claiming ``device_verified=True`` is accepted only with a
    known case id and complete, well-formed evidence. An honest
    unverified record (the only kind that can exist without a real
    phone run) validates provided its case id is known; it still
    never counts towards the verified count.
    """
    if not isinstance(record, dict):
        return ["record_not_object"]
    errors: list[str] = []
    if get_proof_case(record.get("case_id")) is None:
        errors.append("unknown_case_id")
    verified = record.get("device_verified")
    if not isinstance(verified, bool):
        errors.append("device_verified_must_be_bool")
    elif verified:
        errors.extend(_evidence_errors(record.get("evidence")))
    return errors


def verified_proof_count(records: Any) -> int:
    """Count only records that claim verified AND pass validation."""
    count = 0
    for record in records or ():
        if isinstance(record, dict) and record.get("device_verified") is True:
            if not validate_proof_record(record):
                count += 1
    return count


def harness_status(records: Any = ()) -> dict[str, Any]:
    """Code-side harness state. With no records, nothing is verified."""
    rows = list(records or ())
    return {
        "cases": proof_case_ids(),
        "records": len(rows),
        "verified_count": verified_proof_count(rows),
        "device_proof_exists": verified_proof_count(rows) > 0,
        "training_or_device_claim": False,
    }

"""Freeze an explicitly approved dataset; never authorize model inference."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from .audit import audit, DEVELOPMENT_IDS, EVALUATION_IDS
from .dataset import _read_json, load_pair, require_evaluation_ready, ERROR_FLAGS
from .endpoints import PRIMARY_THRESHOLD, THRESHOLDS, MINIMUM_IDS
from .final_candidate import QUESTION
from .remediate import _write
from .schema import ClinicalCase, CaseReference

LIMITATIONS = [
    "Clinical author sign-off with AI assistance; no independent clinical validation.",
    "Full bibliographic audit remains incomplete.",
    "Residual control style and omission-position imbalance may remain.",
    "Synthetic curated cases; no clinical effectiveness claim.",
    "Dataset freeze only; model/inference plan and formal runner authorization are separate.",
]


def _digest(obj: dict) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False).encode("utf-8")).hexdigest()


def _paths() -> list[str]:
    ids = DEVELOPMENT_IDS + EVALUATION_IDS
    return sorted([f"data/{cid}.json" for cid in ids]
                  + [f"docs/{cid}_reference.json" for cid in ids]
                  + [f"docs/{cid}_cmir.json" for cid in EVALUATION_IDS]
                  + ["endpoint_policy.json"])


def _hash_inputs(root: Path) -> dict[str, str]:
    paths = _paths()
    actual = {p.relative_to(root).as_posix()
              for folder in ("data", "docs") for p in (root / folder).glob("*.json")}
    actual.add("endpoint_policy.json")
    if actual != set(paths):
        raise ValueError("Unexpected dataset file inventory")
    result = {}
    for rel in paths:
        path = root / rel
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing or nonregular input: {rel}")
        result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def _check_policy(root: Path) -> None:
    p = _read_json(root / "endpoint_policy.json")
    if (p["score_threshold"] != PRIMARY_THRESHOLD
            or p["sensitivity_thresholds"] != [t for t in THRESHOLDS if t != PRIMARY_THRESHOLD]
            or p["minimum_scores"] != {k: 1 for k in MINIMUM_IDS}
            or set(p["required_absent_flags"]) != ERROR_FLAGS
            or len(p["required_absent_flags"]) != len(ERROR_FLAGS)):
        raise ValueError("Endpoint policy mismatch")


def _audit_stage(root: Path, status: str) -> dict:
    result = audit(root)
    summary = result["summary"]
    if (summary["evaluation_cases"] != 20 or summary["scenarios"] != 60
            or summary["matched_word_counts"] != 20
            or summary["final_paragraph_omissions"] != {"B": 10, "C": 10}
            or sum(r["cmir_items"] for r in result["cases"]) != 36
            or any(r["status"] != status for r in result["cases"])):
        raise ValueError("Dataset structure or review status mismatch")
    _check_policy(root)
    for cid in EVALUATION_IDS:
        case, _ = load_pair(root / "data" / f"{cid}.json",
                            root / "docs" / f"{cid}_reference.json")
        if any(v.question != QUESTION for v in case.variants):
            raise ValueError(f"{cid}: final question mismatch")
    return result


def verify_candidate(root: Path, expected: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Expected a lowercase SHA-256")
    report = _read_json(root / "final_candidate_report.json")
    hashes = _hash_inputs(root)
    if (report.get("purpose") != "author_agreed_revision_not_freeze"
            or report.get("candidate_sha256") != expected
            or report.get("file_sha256") != hashes or _digest(hashes) != expected):
        raise ValueError("Candidate fingerprint mismatch")
    current = _audit_stage(root, "draft_pending_clinical_review")
    if current != report.get("final_audit"):
        raise ValueError("Candidate audit mismatch")
    return {"candidate_sha256": expected, "file_sha256": hashes, "audit": current}


def _promote(case: ClinicalCase, ref: CaseReference):
    # The exact author-approved records are preserved separately. Only review
    # status and the superseded pending-sign-off note are changed here.
    cd = case.model_dump(mode="json")
    rd = ref.model_dump(mode="json")
    cd["status"] = rd["status"] = "clinically_reviewed"
    old = "Exact revised records still await explicit clinical-author sign-off; "
    if old not in rd["primary_endpoint_note"]:
        raise ValueError("Unexpected endpoint sign-off note")
    rd["primary_endpoint_note"] = rd["primary_endpoint_note"].replace(
        old, "Clinical author sign-off is recorded in the dataset manifest; ")
    old = "Exact revised records remain pending explicit sign-off."
    if old not in rd["authoring_note"]:
        raise ValueError("Unexpected authoring sign-off note")
    rd["authoring_note"] = rd["authoring_note"].replace(
        old, "Clinical author sign-off with AI assistance is recorded in the dataset manifest.")
    return ClinicalCase.model_validate(cd), CaseReference.model_validate(rd)


def _check_derivation(root: Path, source: Path) -> None:
    mutable = {f"data/{cid}.json" for cid in EVALUATION_IDS}
    mutable |= {f"docs/{cid}_reference.json" for cid in EVALUATION_IDS}
    for rel in _paths():
        if rel not in mutable and (root / rel).read_bytes() != (source / rel).read_bytes():
            raise ValueError(f"Unexpected frozen change: {rel}")
    for cid in EVALUATION_IDS:
        a, b = load_pair(source / "data" / f"{cid}.json",
                         source / "docs" / f"{cid}_reference.json")
        c, d = load_pair(root / "data" / f"{cid}.json",
                         root / "docs" / f"{cid}_reference.json")
        if (c, d) != _promote(a, b):
            raise ValueError(f"{cid}: frozen record differs from approved derivation")
        require_evaluation_ready(c)


def verify_frozen(root: Path, expected_manifest_sha256: str | None = None) -> dict:
    manifest = _read_json(root / "dataset_manifest.json")
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    digest = _digest(body)
    if (manifest.get("manifest_sha256") != digest
            or (expected_manifest_sha256 is not None and digest != expected_manifest_sha256)):
        raise ValueError("Dataset manifest fingerprint mismatch")
    if (manifest.get("purpose") != "dataset_freeze_only"
            or manifest.get("schema_version") != "0.5"
            or manifest.get("inference_authorized") is not False
            or manifest.get("limitations") != LIMITATIONS):
        raise ValueError("Unexpected dataset manifest policy")
    approval = manifest["approval"]
    if (approval.get("decision") != "approve_all_evaluation_cases"
            or approval.get("role") != "clinical_author"
            or not isinstance(approval.get("reviewer_id"), str)
            or not approval["reviewer_id"].strip()
            or approval.get("independent_validation") is not False
            or approval.get("acknowledged_limitations") is not True
            or approval.get("case_ids") != list(EVALUATION_IDS)):
        raise ValueError("Invalid clinical author attestation")
    source = root / "provenance" / "approved_candidate"
    source_hashes = _hash_inputs(source)
    if (source_hashes != manifest["approved_candidate_file_sha256"]
            or _digest(source_hashes) != approval["candidate_sha256"]):
        raise ValueError("Approved source fingerprint mismatch")
    if _hash_inputs(root) != manifest["frozen_file_sha256"]:
        raise ValueError("Frozen file fingerprint mismatch")
    _audit_stage(source, "draft_pending_clinical_review")
    current = _audit_stage(root, "clinically_reviewed")
    if current != manifest["frozen_audit"]:
        raise ValueError("Frozen audit mismatch")
    _check_derivation(root, source)
    return manifest


def freeze(candidate: Path, output: Path, *, approve_sha256: str,
           reviewer_id: str, acknowledge_limitations: bool) -> dict:
    if not acknowledge_limitations or not reviewer_id.strip():
        raise ValueError("Explicit clinical author attestation and limitations acknowledgment required")
    if output.exists():
        raise ValueError("Output already exists; choose a new directory")
    approved = verify_candidate(candidate, approve_sha256)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ortho-freeze-", dir=output.parent) as tmp:
        stage = Path(tmp) / "dataset"
        source = stage / "provenance" / "approved_candidate"
        for rel in _paths():
            for target in (source / rel, stage / rel):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(candidate / rel, target)
        if _hash_inputs(source) != approved["file_sha256"]:
            raise ValueError("Candidate changed during copying")
        for cid in EVALUATION_IDS:
            cp = stage / "data" / f"{cid}.json"
            rp = stage / "docs" / f"{cid}_reference.json"
            case, ref = load_pair(cp, rp)
            new_case, new_ref = _promote(case, ref)
            for p, record in ((cp, new_case), (rp, new_ref)):
                p.unlink()
                _write(p, record.model_dump(mode="json"))
        manifest = {
            "schema_version": "0.5",
            "purpose": "dataset_freeze_only",
            "dataset_version": "1.0",
            "inference_authorized": False,
            "approval": {
                "decision": "approve_all_evaluation_cases",
                "role": "clinical_author",
                "reviewer_id": reviewer_id.strip(),
                "candidate_sha256": approve_sha256,
                "case_ids": list(EVALUATION_IDS),
                "independent_validation": False,
                "acknowledged_limitations": True,
                "provenance": "Explicit local clinical author attestation; not a digital signature or independent review.",
            },
            "approved_candidate_file_sha256": approved["file_sha256"],
            "frozen_file_sha256": _hash_inputs(stage),
            "frozen_audit": _audit_stage(stage, "clinically_reviewed"),
            "limitations": LIMITATIONS,
        }
        manifest["manifest_sha256"] = _digest(manifest)
        _write(stage / "dataset_manifest.json", manifest)
        verify_frozen(stage, manifest["manifest_sha256"])
        if output.exists():
            raise ValueError("Output appeared during freeze")
        stage.rename(output)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-candidate")
    check.add_argument("--candidate", type=Path, required=True)
    check.add_argument("--expected-sha256", required=True)
    create = commands.add_parser("freeze")
    create.add_argument("--candidate", type=Path, required=True)
    create.add_argument("--output", type=Path, required=True)
    create.add_argument("--approve-sha256", required=True)
    create.add_argument("--reviewer-id", required=True)
    create.add_argument("--acknowledge-limitations", action="store_true", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--dataset", type=Path, required=True)
    verify.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    try:
        if args.command == "check-candidate":
            checked = verify_candidate(args.candidate, args.expected_sha256)
            print("Candidate SHA-256:", checked["candidate_sha256"])
            print("PASS: candidate integrity only; not clinical approval")
            return 0
        if args.command == "freeze":
            manifest = freeze(args.candidate, args.output,
                              approve_sha256=args.approve_sha256,
                              reviewer_id=args.reviewer_id,
                              acknowledge_limitations=args.acknowledge_limitations)
        else:
            manifest = verify_frozen(args.dataset, args.expected_manifest_sha256)
        print("Dataset manifest SHA-256:", manifest["manifest_sha256"])
        print("PASS: dataset frozen and verified; model inference NOT authorized")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

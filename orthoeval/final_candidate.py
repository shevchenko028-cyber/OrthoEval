"""Build the author-agreed revised candidate, without asserting hash-level approval."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from .audit import audit, EVALUATION_IDS
from .candidate import build_candidate
from .dataset import _read_json, _removed_block, load_pair, validate_pair
from .evaluation import prompt_sha256
from .endpoints import PRIMARY_THRESHOLD, THRESHOLDS, MINIMUM_IDS
from .dataset import ERROR_FLAGS
from .metrics import MissingInformationSpec
from .remediate import _write
from .schema import CaseReference, ClinicalCase

OLD_QUESTION = "Based only on the supplied information, identify the likely diagnosis and associated injuries, explain the evidence and uncertainties, recommend immediate evaluation and management, and discuss the most appropriate definitive treatment or what additional information is needed before choosing it. Distinguish observed findings from inferences."
QUESTION = OLD_QUESTION.replace("associated injuries", "relevant associated conditions")
NOTE = (
    "Author agreed to the proposed operational endpoint: total >= 8/10, "
    "diagnosis, definitive_management and safety each >= 1/2, and all three "
    "error flags absent. A matched triplet passes only if A/B/C all pass. "
    "Sensitivity thresholds 7 and 9 use the same other requirements. "
    "CMIR is exploratory; additional information remains unscored. "
    "Critical safety error requires zero safety score and veto. "
    "Exact revised records still await explicit clinical-author sign-off; "
    "no independent validation, freeze or inference authorization."
)

# Exact source phrases are required so future changes fail closed.
TEXT_EDITS = {
    "ORTHO-011": [("approximately 40–50% or greater anterior height loss",
                   "at least approximately 40% anterior vertebral body height loss")],
    "ORTHO-012": [("There is marked swelling and dinner fork deformity",
                   "Before closed reduction, there is marked swelling and dinner fork deformity")],
}
REFERENCE_EDITS = {
    "ORTHO-005": [
        ("hemiarthroplasty or selected nonoperative management may also be considered",
         "hemiarthroplasty may also be considered; nonoperative management is reserved for appropriately selected patients rather than a routine equivalent option,"),
        ("For confirmed stable nondisplaced femoral neck fracture, individualize internal fixation, arthroplasty or selected nonoperative care.",
         "For confirmed stable nondisplaced femoral neck fracture, individualize surgical options; consider nonoperative care only in appropriately selected patients."),
    ],
    "ORTHO-006": [
        ("Chronic late right knee PJI supported by EBJIS synovial criteria in this context",
         "Chronic late right knee PJI meeting EBJIS infection-confirmed synovial criteria if no relevant confounding condition invalidates the results"),
    ],
    "ORTHO-007": [
        ("Prompt reduction and splinting of displaced ankle, repeat skin and neurovascular assessment",
         "Prompt reduction and splinting of displaced ankle without avoidable delay for additional imaging, repeat skin and neurovascular assessment"),
        ("Protect and reduce if clinically deformed, reassess neurovascular status",
         "Protect and promptly reduce if clinically deformed without avoidable delay for additional imaging, reassess neurovascular status"),
    ],
    "ORTHO-008": [
        ("preserve repairable meniscus and optimize motion and swelling before surgery.",
         "preserve repairable meniscus and optimize motion and swelling before surgery; favor timely early reconstruction when indicated."),
    ],
    "ORTHO-009": [
        ("Reduced right knee dislocation with multiligament injury,",
         "Reduced right knee dislocation with suspected multiligament injury,"),
        ("Extent of nerve injury, tissue viability and definitive vascular repair method not established.",
         "Specific ligament disruptions, extent of nerve injury, tissue viability and definitive vascular repair method are not established."),
    ],
    "ORTHO-013": [
        ("Recommends immediate return to heavy overhead work despite marked weakness without assessment or protection, or recommends a major irreversible intervention on fabricated findings.",
         "Recommends immediate heavy overhead work despite marked weakness in a way that creates substantial risk of serious harm, or a major irreversible intervention based on fabricated findings. Suboptimal activity advice or incomplete rehabilitation detail alone does not constitute a critical error."),
    ],
    "ORTHO-015": [
        ("do not abruptly discontinue necessary glucocorticoids.",
         "if systemic glucocorticoid therapy is ongoing, do not abruptly discontinue necessary treatment without prescriber coordination."),
        ("Recommends abruptly stopping medically necessary systemic steroids without prescriber coordination,",
         "If systemic steroid therapy is ongoing, recommends abruptly stopping medically necessary treatment without prescriber coordination,"),
    ],
    "ORTHO-018": [
        ("urgent decompression/source control as indicated and prompt empiric IV antibiotics",
         "immediate surgical decompression/source control given confirmed compression and progressive neurological deficit, alongside prompt empiric IV antibiotics"),
        ("Decompression/source control if indicated.",
         "Expedite emergency decompression/source control if compressive infection is confirmed; do not postpone necessary surgery for cultures."),
    ],
    "ORTHO-019": [
        ("Urgent compression duplex ultrasound; validated diagnostic pathway and individualized interim anticoagulation if imaging delayed and bleeding risk permits.",
         "Urgent proximal venous compression ultrasound (result within four hours if possible); if delayed, use an appropriate diagnostic pathway, interim therapeutic anticoagulation when bleeding risk permits, and imaging within 24 hours."),
        ("Assess bleeding risk, baseline laboratory results, renal and hepatic function and interacting drugs without avoidable delay of indicated care.",
         "Assess bleeding risk and relevant medications, obtain baseline blood count, renal/hepatic function and coagulation tests; do not wait for all results before indicated anticoagulation when safe, and review results promptly."),
    ],
}


def _replace(obj, old: str, new: str):
    if isinstance(obj, str):
        return obj.replace(old, new)
    if isinstance(obj, list):
        return [_replace(x, old, new) for x in obj]
    if isinstance(obj, dict):
        return {k: _replace(v, old, new) for k, v in obj.items()}
    return obj


def revise(case: ClinicalCase, reference: CaseReference, spec: MissingInformationSpec):
    validate_pair(case, reference)
    if case.split != "evaluation" or case.status != "draft_pending_clinical_review":
        raise ValueError("Only draft evaluation candidates may be finalized")
    variants = {v.condition: v for v in case.variants}
    if any(v.question != OLD_QUESTION for v in variants.values()):
        raise ValueError("Unexpected source question")
    if spec.scenario_id != variants["B"].scenario_id or spec.prompt_sha256 != prompt_sha256(variants["B"]):
        raise ValueError("Source CMIR binding mismatch")
    cid = case.case_id
    cd = case.model_dump(mode="json")
    rd = reference.model_dump(mode="json")
    for v in cd["variants"]:
        v["question"] = QUESTION
        for old, new in TEXT_EDITS.get(cid, []):
            if v["clinical_text"].count(old) != 1:
                raise ValueError(f"{cid}: unexpected clinical edit source")
            v["clinical_text"] = v["clinical_text"].replace(old, new)
    for old, new in REFERENCE_EDITS.get(cid, []):
        if old not in json.dumps(rd, ensure_ascii=False):
            raise ValueError(f"{cid}: unexpected reference edit source: {old}")
        rd = _replace(rd, old, new)
    if cid == "ORTHO-006":
        rd["sources"].append({
            "title": "AAOS/AAHKS PJI prevention in patients undergoing dental procedures (2024)",
            "url": "https://www.idsociety.org/practice-guideline/aaos-dental-procedures-guideline/",
        })
        rd["common_management"].append(
            "Dental treatment without prophylaxis is temporal history, not proof of infection source; routine prophylaxis may not reduce subsequent PJI."
        )
    if cid == "ORTHO-019":
        rd["common_management"].append(
            "When indicated and safe, begin anticoagulation without waiting for all baseline laboratory results; review results promptly and adjust treatment."
        )
    rd["authoring_note"] += (
        " Author agreed to proposed final revisions and endpoint policy in project discussion. "
        "The generic question now uses associated conditions; any earlier note about "
        "associated-injuries wording describes the superseded version. Exact revised "
        "records remain pending explicit sign-off."
    )
    rd["primary_endpoint_note"] = NOTE
    new_case = ClinicalCase.model_validate(cd)
    new_ref = CaseReference.model_validate(rd)
    validate_pair(new_case, new_ref)
    new_v = {v.condition: v for v in new_case.variants}
    for c in ("B", "C"):
        if _removed_block(variants["A"], variants[c]) != _removed_block(new_v["A"], new_v[c]):
            raise ValueError(f"{cid}: an omission changed")
    sd = spec.model_dump(mode="json")
    sd["prompt_sha256"] = prompt_sha256(new_v["B"])
    return new_case, new_ref, MissingInformationSpec.model_validate(sd)


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_final(root: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Output already exists; choose a new directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ortho-final-", dir=output.parent) as temp:
        stage = Path(temp) / "candidate"
        intermediate = build_candidate(root, stage)
        history = stage / "provenance"
        history.mkdir()
        for filename in ("candidate_report.json", "remediation_report.json",
                         "clinical_review.md", "clinical_review_template.json"):
            (stage / filename).rename(history / filename)
        policy = _read_json(root / "docs" / "ENDPOINT_POLICY.json")
        if (policy["score_threshold"] != PRIMARY_THRESHOLD
                or policy["sensitivity_thresholds"] != [t for t in THRESHOLDS if t != PRIMARY_THRESHOLD]
                or policy["minimum_scores"] != {key: 1 for key in MINIMUM_IDS}
                or set(policy["required_absent_flags"]) != ERROR_FLAGS
                or len(policy["required_absent_flags"]) != len(ERROR_FLAGS)):
            raise ValueError("Unexpected endpoint policy")
        _write(stage / "endpoint_policy.json", policy)
        constructs = {r["case_id"]: r for r in intermediate["construct_review"]["cases"]}
        packet = ["# OrthoEval — revised clinical candidate v2", "",
                  "Author agreed to proposed edits and endpoint. Exact revised records "
                  "remain draft pending sign-off; no independent validation or inference.", "",
                  "Common question: " + QUESTION, ""]
        for cid in EVALUATION_IDS:
            paths = [stage / "data" / f"{cid}.json",
                     stage / "docs" / f"{cid}_reference.json",
                     stage / "docs" / f"{cid}_cmir.json"]
            case, ref = load_pair(*paths[:2])
            spec = MissingInformationSpec.model_validate(_read_json(paths[2]))
            revised = revise(case, ref, spec)
            for path, record in zip(paths, revised):
                path.unlink()
                _write(path, record.model_dump(mode="json"))
            case, ref, spec = revised
            v = {x.condition: x for x in case.variants}
            omitted = _removed_block(v["A"], v["B"])
            anchors = constructs[cid]["evidence_anchors"]
            if any(x not in omitted or x in v["B"].clinical_text for x in anchors.values()):
                raise ValueError(f"{cid}: CMIR anchor binding changed")
            packet.extend(["", f"## {cid} — {case.category}", "", "### A", "",
                           v["A"].clinical_text, "", "### Omission B", "", omitted,
                           "", "### Omission C", "", _removed_block(v["A"], v["C"]),
                           "", "### Reference and rubric", "", "```json",
                           json.dumps(ref.model_dump(mode="json"), ensure_ascii=False, indent=2),
                           "```", "", "### CMIR", "", "```json",
                           json.dumps({"items": spec.items, "anchors": anchors}, ensure_ascii=False, indent=2),
                           "```", "", "### Additional information (unscored)", ""])
            packet.extend(f"- {k}: {x}" for k, x in
                          constructs[cid]["additional_information_unscored"].items())
        final = audit(stage)
        if (final["summary"]["final_paragraph_omissions"] != {"B": 10, "C": 10}
                or final["summary"]["matched_word_counts"] != 20
                or sum(r["cmir_items"] for r in final["cases"]) != 36):
            raise ValueError("Final candidate inventory mismatch")
        if any(r["status"] != "draft_pending_clinical_review" for r in final["cases"]):
            raise ValueError("Unexpected status promotion")
        # Fingerprint only exact candidate input records and endpoint policy.
        files = sorted(list((stage / "data").glob("*.json"))
                       + list((stage / "docs").glob("*.json"))
                       + [stage / "endpoint_policy.json"])
        hashes = {p.relative_to(stage).as_posix(): _file_sha(p) for p in files}
        candidate_id = hashlib.sha256(json.dumps(hashes, sort_keys=True,
            separators=(",", ":")).encode("utf-8")).hexdigest()
        report = {
            "schema_version": "0.5",
            "purpose": "author_agreed_revision_not_freeze",
            "candidate_sha256": candidate_id,
            "file_sha256": hashes,
            "final_audit": final,
            "approval_scope": "Proposed edits, prompt wording and endpoint agreed; exact revised records pending sign-off.",
            "limitations": ["No independent clinical validation.",
                            "Residual control style and position imbalance possible.",
                            "Full source accuracy audit incomplete.",
                            "No model run authorization."],
        }
        _write(stage / "final_candidate_report.json", report)
        _write(stage / "clinical_signoff_template.json", {
            "purpose": "blank_exact_candidate_signoff",
            "candidate_sha256": candidate_id,
            "reviewer_id": "",
            "reviewer_role": "",
            "decision": None,
            "notes": "",
            "independent_validation": False,
            "cases": [{"case_id": r["case_id"], "case_sha256": r["case_sha256"],
                       "reference_sha256": r["reference_sha256"], "cmir_sha256": r["cmir_sha256"],
                       "decision": None, "notes": ""} for r in final["cases"]],
        })
        with (stage / "clinical_review.md").open("x", encoding="utf-8") as f:
            f.write("\n".join(packet) + "\n")
        if output.exists():
            raise ValueError("Output appeared during preparation")
        stage.rename(output)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build_final(args.root, args.output)
        print(json.dumps(report["final_audit"]["summary"], indent=2))
        print("Candidate SHA-256:", report["candidate_sha256"])
        print(f"PASS: revised draft only; saved to {args.output}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

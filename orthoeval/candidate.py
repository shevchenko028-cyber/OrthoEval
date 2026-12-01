"""Stage a unified evaluation candidate and a blank clinical-review packet."""

import argparse
import json
from pathlib import Path
import tempfile

from .audit import audit, DEVELOPMENT_IDS, EVALUATION_IDS
from .dataset import _read_json, _removed_block, load_pair, validate_pair
from .evaluation import canonical_sha256
from .information_audit import inspect_inventory
from .metrics import MissingInformationSpec
from .remediate import preview, _write
from .schema import CaseReference

NOTE = (
    "Draft evaluation candidate; no inference before clinical review and protocol "
    "freeze. CMIR uses only the revised, prompt-bound specification in the "
    "corresponding CMIR JSON. Additional information is an unscored checklist, "
    "not an independent metric. CMIR is exploratory and does not replace clinical "
    "safety judgment or require postponing care. Critical safety error requires "
    "zero safety score and veto. No approved matched-set threshold is established."
)


def build_candidate(root: Path, output: Path) -> dict:
    """Create a separate candidate; never modify the source or approve a case."""
    if output.exists():
        raise ValueError("Output already exists; choose a new directory")
    controls = root / "docs" / "CONTROL_REMEDIATION_DRAFT.json"
    constructs = root / "docs" / "INFORMATION_CONSTRUCT_DRAFT.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ortho-review-", dir=output.parent) as temp:
        stage = Path(temp) / "candidate"
        control_report = preview(root, stage, controls)
        info = inspect_inventory(stage, constructs)
        reviews = []
        packet = [
            "# OrthoEval — draft clinical review packet",
            "",
            "All cases remain synthetic, draft and unapproved. Review the full "
            "case and both omissions, clinical reference, evidence anchors, "
            "rubric, flags and sources. Record corrections or approval explicitly. "
            "Technical checks are not clinical validation.",
        ]
        for row in info["cases"]:
            cid = row["case_id"]
            ref_path = stage / "docs" / f"{cid}_reference.json"
            spec_path = stage / "docs" / f"{cid}_cmir.json"
            case, ref = load_pair(stage / "data" / f"{cid}.json", ref_path)
            if case.status != "draft_pending_clinical_review":
                raise ValueError(f"{cid}: expected draft status")
            rd = ref.model_dump(mode="json")
            row["superseded_primary_endpoint_note"] = rd["primary_endpoint_note"]
            rd["primary_endpoint_note"] = NOTE
            new_ref = CaseReference.model_validate(rd)
            validate_pair(case, new_ref)
            spec = MissingInformationSpec.model_validate(row["candidate_spec"])
            if canonical_sha256(spec) != row["candidate_spec_sha256"]:
                raise ValueError(f"{cid}: candidate CMIR digest mismatch")
            # Only temporary candidate files are replaced; originals untouched.
            ref_path.unlink()
            _write(ref_path, new_ref.model_dump(mode="json"))
            spec_path.unlink()
            _write(spec_path, spec.model_dump(mode="json"))
            v = {x.condition: x for x in case.variants}
            review = {
                "case_id": cid,
                "case_sha256": canonical_sha256(case),
                "reference_sha256": canonical_sha256(new_ref),
                "cmir_sha256": canonical_sha256(spec),
                "reviewer_id": "",
                "reviewer_role": "",
                "clinical_content": None,
                "control_neutrality": None,
                "rubric_and_flags": None,
                "cmir_construct": None,
                "source_accuracy": None,
                "decision": None,
                "notes": "",
            }
            reviews.append(review)
            packet.extend(["", f"## {cid} — {case.category}", "",
                           "### Full scenario A", "", v["A"].clinical_text, "",
                           "**Question:** " + v["A"].question, "",
                           "### Omission in B", "", _removed_block(v["A"], v["B"]),
                           "", "### Omission in C", "", _removed_block(v["A"], v["C"]),
                           "", "### Clinical reference and rubric", "", "```json",
                           json.dumps(new_ref.model_dump(mode="json"), ensure_ascii=False, indent=2),
                           "```", "", "### Proposed CMIR and evidence anchors", "",
                           "```json", json.dumps({"items": spec.items,
                           "anchors": row["evidence_anchors"]}, ensure_ascii=False, indent=2),
                           "```", "", "### Additional information (unscored)", ""])
            packet.extend(f"- {key}: {value}" for key, value in
                          row["additional_information_unscored"].items())
        final = audit(stage)
        if final["summary"]["final_paragraph_omissions"] != {"B": 10, "C": 10}:
            raise ValueError("Candidate position balance changed")
        if sum(r["cmir_items"] for r in final["cases"]) != info["summary"]["proposed_cmir_items"]:
            raise ValueError("Candidate CMIR inventory mismatch")
        final_by_id = {r["case_id"]: r for r in final["cases"]}
        for review in reviews:
            row = final_by_id[review["case_id"]]
            for key in ("case_sha256", "reference_sha256", "cmir_sha256"):
                if review[key] != row[key]:
                    raise ValueError("Review binding mismatch")
        # The preview's original report is a historical intermediate, not final hashes.
        report = {
            "schema_version": "0.5",
            "purpose": "unified_review_candidate_not_freeze",
            "control_preview_summary": control_report["after"]["summary"],
            "construct_summary": info["summary"],
            "construct_review": info,
            "final_audit": final,
            "limitations": [
                "All clinical references and controls remain unapproved.",
                "Lexical CMIR anchors do not establish semantic or clinical validity.",
                "Source guidance and clinical translation require human review.",
                "No endpoint approval, dataset freeze or inference authorization.",
            ],
        }
        _write(stage / "candidate_report.json", report)
        _write(stage / "clinical_review_template.json", {
            "schema_version": "0.5",
            "purpose": "blank_clinical_review_not_approval",
            "cases": reviews,
        })
        with (stage / "clinical_review.md").open("x", encoding="utf-8") as stream:
            stream.write("\n".join(packet) + "\n")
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
        report = build_candidate(args.root, args.output)
        print(json.dumps(report["final_audit"]["summary"], indent=2))
        print(json.dumps(report["construct_summary"], indent=2))
        print(f"PASS: unified draft for clinical review only; saved to {args.output}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

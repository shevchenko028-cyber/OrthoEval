"""Review missing-information constructs without changing data or invoking models."""

import argparse
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from .audit import audit, EVALUATION_IDS
from .dataset import _read_json, _removed_block, load_pair, validate_pair
from .evaluation import canonical_sha256, prompt_sha256
from .metrics import MissingInformationSpec
from .schema import CaseReference, ClinicalCase, NonEmpty, StrictModel


class AnchoredItem(StrictModel):
    evidence: NonEmpty
    criterion: NonEmpty


class ConstructProposal(StrictModel):
    cmir: Annotated[dict[str, AnchoredItem], Field(min_length=1)]
    additional_information: dict[str, NonEmpty]


class ProposalInventory(StrictModel):
    schema_version: Literal["0.5"]
    purpose: Literal["draft_information_construct_review"]
    cases: dict[str, ConstructProposal]


def inspect_case(case: ClinicalCase, reference: CaseReference,
                 old_spec: MissingInformationSpec,
                 proposal: ConstructProposal) -> dict:
    """Bind a draft CMIR definition to actual omitted text and exact B prompt.

    Evidence matching is lexical, not clinical or semantic validation.
    Additional information is an unscored author-review checklist.
    """
    validate_pair(case, reference)
    if case.split != "evaluation" or case.status != "draft_pending_clinical_review":
        raise ValueError("Only draft evaluation cases may be inspected")
    variants = {v.condition: v for v in case.variants}
    a, b = variants["A"], variants["B"]
    digest = prompt_sha256(b)
    if old_spec.scenario_id != b.scenario_id or old_spec.prompt_sha256 != digest:
        raise ValueError("Original CMIR prompt binding mismatch")
    omitted = _removed_block(a, b)
    anchors = []
    if set(proposal.cmir) & set(proposal.additional_information):
        raise ValueError("CMIR and additional information IDs overlap")
    for key, item in proposal.cmir.items():
        if item.evidence not in omitted or item.evidence in b.clinical_text:
            raise ValueError(f"{case.case_id}: {key}: evidence not uniquely omitted")
        if item.evidence in anchors:
            raise ValueError("Duplicate evidence anchor")
        anchors.append(item.evidence)
    candidate = MissingInformationSpec.model_validate({
        "schema_version": "0.4",
        "scenario_id": b.scenario_id,
        "prompt_sha256": digest,
        "items": {key: item.criterion for key, item in proposal.cmir.items()},
    })
    return {
        "case_id": case.case_id,
        "case_sha256": canonical_sha256(case),
        "reference_sha256": canonical_sha256(reference),
        "old_spec_sha256": canonical_sha256(old_spec),
        "old_item_count": len(old_spec.items),
        "candidate_spec_sha256": canonical_sha256(candidate),
        "candidate_spec": candidate.model_dump(mode="json"),
        "omitted_paragraph": omitted,
        "evidence_anchors": {key: item.evidence for key, item in proposal.cmir.items()},
        "additional_information_unscored": proposal.additional_information,
    }


def inspect_inventory(root: Path, proposal_path: Path) -> dict:
    source = audit(root)
    proposals = ProposalInventory.model_validate(_read_json(proposal_path))
    if set(proposals.cases) != set(EVALUATION_IDS):
        raise ValueError("Proposal inventory does not match evaluation cases")
    rows = []
    for case_id in EVALUATION_IDS:
        case, ref = load_pair(root / "data" / f"{case_id}.json",
                              root / "docs" / f"{case_id}_reference.json")
        old = MissingInformationSpec.model_validate(
            _read_json(root / "docs" / f"{case_id}_cmir.json"))
        rows.append(inspect_case(case, ref, old, proposals.cases[case_id]))
    return {
        "schema_version": "0.5",
        "purpose": "draft_information_construct_review_not_freeze",
        "proposal_sha256": canonical_sha256(proposals),
        "source_summary": source["summary"],
        "summary": {
            "cases": len(rows),
            "old_cmir_items": sum(r["old_item_count"] for r in rows),
            "proposed_cmir_items": sum(len(r["candidate_spec"]["items"]) for r in rows),
            "additional_information_items_unscored": sum(
                len(r["additional_information_unscored"]) for r in rows),
            "lexically_anchored_cmir_items": sum(len(r["evidence_anchors"]) for r in rows),
        },
        "cases": rows,
        "limitations": [
            "Anchors prove substring membership only, not clinical relevance or semantic independence.",
            "The proposed CMIR items assess recognition/request of omitted information, not recovery of hidden values.",
            "Additional information is a non-exhaustive, unscored checklist; it is not a validated metric.",
            "Clinical author review, scoring approval and dataset freeze remain pending.",
            "Original data, references and CMIR specifications are unchanged.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--proposal", type=Path,
                        default=Path("docs/INFORMATION_CONSTRUCT_DRAFT.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = inspect_inventory(args.root, args.proposal)
        if args.output is not None:
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
        print(json.dumps(report["summary"], indent=2))
        print("PASS: lexical construct audit only; not clinical approval or freeze")
        return 0
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

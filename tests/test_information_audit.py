"""Tests for proposed missing-information construct separation."""

from pathlib import Path

import pytest

from orthoeval.dataset import _read_json, load_pair
from orthoeval.evaluation import prompt_sha256
from orthoeval.information_audit import (
    ConstructProposal, ProposalInventory, inspect_case, inspect_inventory,
)
from orthoeval.metrics import MissingInformationSpec
from orthoeval.remediate import preview

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = ROOT / "docs" / "INFORMATION_CONSTRUCT_DRAFT.json"


def test_complete_inventory():
    report = inspect_inventory(ROOT, PROPOSAL)
    assert report["summary"]["cases"] == 20
    assert report["summary"]["proposed_cmir_items"] == 36
    assert report["summary"]["lexically_anchored_cmir_items"] == 36
    assert report["summary"]["additional_information_items_unscored"] == 28
    assert report["purpose"] == "draft_information_construct_review_not_freeze"


def test_counterbalanced_preview_binding(tmp_path):
    output = tmp_path / "preview"
    preview(ROOT, output, ROOT / "docs" / "CONTROL_REMEDIATION_DRAFT.json")
    before = inspect_inventory(ROOT, PROPOSAL)
    after = inspect_inventory(output, PROPOSAL)
    assert before["summary"] == after["summary"]
    for a, b in zip(before["cases"], after["cases"]):
        assert a["omitted_paragraph"] == b["omitted_paragraph"]
        assert a["candidate_spec"]["items"] == b["candidate_spec"]["items"]
        assert a["candidate_spec"]["prompt_sha256"] != b["candidate_spec"]["prompt_sha256"]
        assert a["candidate_spec_sha256"] != b["candidate_spec_sha256"]
    assert inspect_inventory(ROOT, PROPOSAL) == before


def load_example():
    case_id = "ORTHO-020"
    case, ref = load_pair(ROOT / "data" / f"{case_id}.json",
                          ROOT / "docs" / f"{case_id}_reference.json")
    spec = MissingInformationSpec.model_validate(
        _read_json(ROOT / "docs" / f"{case_id}_cmir.json"))
    proposal = ProposalInventory.model_validate(_read_json(PROPOSAL)).cases[case_id]
    return case, ref, spec, proposal


def test_unanchored_item_rejected():
    case, ref, spec, proposal = load_example()
    raw = proposal.model_dump(mode="json")
    raw["cmir"]["serial_healing"]["evidence"] = "A nonexistent observation"
    with pytest.raises(ValueError, match="evidence not uniquely omitted"):
        inspect_case(case, ref, spec, ConstructProposal.model_validate(raw))


def test_construct_overlap_rejected():
    case, ref, spec, proposal = load_example()
    raw = proposal.model_dump(mode="json")
    raw["additional_information"]["serial_healing"] = "Duplicate construct ID."
    with pytest.raises(ValueError, match="IDs overlap"):
        inspect_case(case, ref, spec, ConstructProposal.model_validate(raw))


def test_unknown_implant_details_are_not_cmir():
    case, ref, spec, proposal = load_example()
    result = inspect_case(case, ref, spec, proposal)
    assert "implant_stability" not in result["candidate_spec"]["items"]
    assert "implant_stability" in result["additional_information_unscored"]
    assert result["candidate_spec"]["prompt_sha256"] == prompt_sha256(
        next(v for v in case.variants if v.condition == "B"))

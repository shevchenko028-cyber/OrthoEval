"""No-inference tests for the draft control remediation preview."""

from pathlib import Path

import pytest

from orthoeval.audit import audit, EVALUATION_IDS
from orthoeval.dataset import _read_json, _removed_block, load_pair
from orthoeval.evaluation import prompt_sha256
from orthoeval.metrics import MissingInformationSpec
from orthoeval.remediate import preview, revise

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = ROOT / "docs" / "CONTROL_REMEDIATION_DRAFT.json"


def load(case_id):
    case, reference = load_pair(ROOT / "data" / f"{case_id}.json",
                                ROOT / "docs" / f"{case_id}_reference.json")
    spec = MissingInformationSpec.model_validate(
        _read_json(ROOT / "docs" / f"{case_id}_cmir.json"))
    return case, reference, spec


def test_preview_balances_positions_and_preserves_source(tmp_path):
    original = audit(ROOT)
    out = tmp_path / "candidate"
    report = preview(ROOT, out, PROPOSAL)
    assert report["purpose"] == "draft_remediation_preview_not_freeze"
    assert report["relative_order"] == {"B_before_C": 10, "C_before_B": 10}
    assert report["after"]["summary"]["final_paragraph_omissions"] == {"B": 10, "C": 10}
    assert report["after"]["summary"]["matched_word_counts"] == 20
    assert report["after"]["summary"]["controls_matching_any_screened_theme"] == 0
    assert report["after"]["summary"]["warnings"] == []
    assert audit(ROOT) == original
    assert audit(out) == report["after"]


def test_revise_preserves_clinical_content_and_scoring():
    proposals = _read_json(PROPOSAL)["cases"]
    for case_id in EVALUATION_IDS:
        old, ref, spec = load(case_id)
        new, new_ref, new_spec = revise(old, ref, spec, proposals[case_id])
        a = {v.condition: v for v in old.variants}
        b = {v.condition: v for v in new.variants}
        assert a["C"] == b["C"]
        assert _removed_block(a["A"], a["B"]) == _removed_block(b["A"], b["B"])
        assert new.status == old.status == "draft_pending_clinical_review"
        assert all(a[c].question == b[c].question for c in a)
        assert new_ref.reference == ref.reference
        assert new_ref.rubric == ref.rubric
        assert new_ref.flags == ref.flags
        assert new_ref.common_management == ref.common_management
        assert new_ref.sources == ref.sources
        assert new_spec.items == spec.items
        assert new_spec.prompt_sha256 == prompt_sha256(b["B"])


def test_existing_output_rejected(tmp_path):
    with pytest.raises(ValueError, match="Output already exists"):
        preview(ROOT, tmp_path, PROPOSAL)


def test_unmatched_control_rejected():
    with pytest.raises(ValueError, match="word count"):
        revise(*load("ORTHO-003"),
               {"control_text": "Too short.", "control_position": "before_critical"})


def test_invalid_position_rejected():
    proposal = dict(_read_json(PROPOSAL)["cases"]["ORTHO-003"])
    proposal["control_position"] = "random"
    with pytest.raises(ValueError, match="Invalid control position"):
        revise(*load("ORTHO-003"), proposal)

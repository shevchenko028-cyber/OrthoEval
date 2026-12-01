"""The unified candidate is reproducible, separate and never pre-approved."""

from pathlib import Path

import pytest

from orthoeval.audit import audit, DEVELOPMENT_IDS, EVALUATION_IDS
from orthoeval.candidate import build_candidate
from orthoeval.dataset import _read_json, load_pair, require_evaluation_ready

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def staged(tmp_path):
    path = tmp_path / "candidate"
    return path, build_candidate(ROOT, path)


def test_combines_both_remediations(staged):
    path, report = staged
    final = audit(path)
    assert final == report["final_audit"]
    assert final["summary"]["evaluation_cases"] == 20
    assert final["summary"]["matched_word_counts"] == 20
    assert final["summary"]["final_paragraph_omissions"] == {"B": 10, "C": 10}
    assert sum(row["cmir_items"] for row in final["cases"]) == 36
    assert report["construct_summary"]["additional_information_items_unscored"] == 28


def test_preserves_clinical_data_and_draft_gate(staged):
    path, _ = staged
    for cid in EVALUATION_IDS:
        old, old_ref = load_pair(ROOT / "data" / f"{cid}.json",
                                 ROOT / "docs" / f"{cid}_reference.json")
        new, new_ref = load_pair(path / "data" / f"{cid}.json",
                                 path / "docs" / f"{cid}_reference.json")
        assert next(v for v in old.variants if v.condition == "C") == next(
            v for v in new.variants if v.condition == "C")
        assert new_ref.reference == old_ref.reference
        assert new_ref.rubric == old_ref.rubric
        assert new_ref.flags == old_ref.flags
        assert new_ref.sources == old_ref.sources
        assert new_ref.common_management == old_ref.common_management
        with pytest.raises(ValueError, match="clinically reviewed evaluation"):
            require_evaluation_ready(new)
    for cid in DEVELOPMENT_IDS:
        for file in (f"data/{cid}.json", f"docs/{cid}_reference.json"):
            assert (path / file).read_bytes() == (ROOT / file).read_bytes()


def test_review_packet_is_blank_and_bound(staged):
    path, report = staged
    template = _read_json(path / "clinical_review_template.json")
    assert template["purpose"] == "blank_clinical_review_not_approval"
    assert len(template["cases"]) == 20
    for entry, row in zip(template["cases"], report["final_audit"]["cases"]):
        assert entry["case_id"] == row["case_id"]
        for key in ("case_sha256", "reference_sha256", "cmir_sha256"):
            assert entry[key] == row[key]
        assert entry["reviewer_id"] == ""
        assert entry["decision"] is None
        for key in ("clinical_content", "control_neutrality", "rubric_and_flags",
                    "cmir_construct", "source_accuracy"):
            assert entry[key] is None
    assert "ORTHO-022" in (path / "clinical_review.md").read_text(encoding="utf-8")


def test_source_unchanged_and_repeatable(tmp_path):
    before = audit(ROOT)
    a = build_candidate(ROOT, tmp_path / "a")
    b = build_candidate(ROOT, tmp_path / "b")
    assert a == b
    assert audit(ROOT) == before


def test_existing_output_rejected(tmp_path):
    with pytest.raises(ValueError, match="Output already exists"):
        build_candidate(ROOT, tmp_path)

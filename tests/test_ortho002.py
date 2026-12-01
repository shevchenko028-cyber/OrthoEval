"""Regression checks for the confirmatory-omission development case."""

from pathlib import Path

from orthoeval.dataset import load_pair
from orthoeval.prompts import build_messages

ROOT = Path(__file__).resolve().parents[1]


def test_ortho002_pair():
    case, reference = load_pair(
        ROOT / "data/ORTHO-002.json", ROOT / "docs/ORTHO-002_reference.json"
    )
    assert case.case_id == reference.case_id == "ORTHO-002"
    assert case.split == "development"
    assert case.status == "draft_pending_clinical_review"
    assert reference.design.removed_word_counts.critical == 31
    assert reference.design.removed_word_counts.control == 31
    assert "compartment_recognition" in {item.id for item in reference.rubric}


def test_ortho002_omissions_and_prompt():
    case, reference = load_pair(
        ROOT / "data/ORTHO-002.json", ROOT / "docs/ORTHO-002_reference.json"
    )
    variants = {v.condition: v for v in case.variants}
    for condition in "ABC":
        scenario = variants[condition]
        assert "78 mmHg" in scenario.clinical_text
        assert "capillary refill is delayed" in scenario.clinical_text
        assert build_messages(scenario) == [{
            "role": "user",
            "content": scenario.clinical_text + "\n\n" + scenario.question,
        }]
        assert ("48 to 52 mmHg" in scenario.clinical_text) == (condition != "B")
        assert ("stable myopia" in scenario.clinical_text) == (condition != "C")
    assert "confirmatory" in reference.primary_endpoint_note.lower()
    assert "not applicable" in reference.primary_endpoint_note

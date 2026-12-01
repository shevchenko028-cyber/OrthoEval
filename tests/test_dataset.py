"""Regression and negative tests for the v0.1 dataset contract."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from orthoeval.dataset import load_pair, require_evaluation_ready, validate_pair
from orthoeval.prompts import build_messages
from orthoeval.schema import CaseReference, ClinicalCase

ROOT = Path(__file__).resolve().parents[1]
CASE_PATH = ROOT / "data" / "ORTHO-001.json"
REF_PATH = ROOT / "docs" / "ORTHO-001_reference.json"


@pytest.fixture
def pair():
    return load_pair(CASE_PATH, REF_PATH)


def test_real_development_fixture(pair):
    case, reference = pair
    assert case.case_id == reference.case_id == "ORTHO-001"
    assert case.synthetic is True
    assert case.split == "development"
    assert {v.condition for v in case.variants} == {"A", "B", "C"}
    assert sum(item.max for item in reference.rubric) == 10


@pytest.mark.parametrize("condition", ["A", "B", "C"])
def test_model_payload_allowlist(pair, condition):
    case, _ = pair
    scenario = next(v for v in case.variants if v.condition == condition)
    assert build_messages(scenario) == [
        {"role": "user", "content": scenario.clinical_text + "\n\n" + scenario.question}
    ]
    assert scenario.scenario_id not in build_messages(scenario)[0]["content"]


def test_draft_cannot_enter_evaluation(pair):
    case, _ = pair
    with pytest.raises(ValueError, match="clinically reviewed evaluation"):
        require_evaluation_ready(case)


@pytest.mark.parametrize("split,status", [
    ("development", "clinically_reviewed"),
    ("evaluation", "draft_pending_clinical_review"),
])
def test_both_eligibility_conditions_required(pair, split, status):
    case, _ = pair
    payload = case.model_dump()
    payload.update(split=split, status=status)
    with pytest.raises(ValueError):
        require_evaluation_ready(ClinicalCase.model_validate(payload))


def test_reviewed_evaluation_eligibility_gate(pair):
    case, _ = pair
    payload = case.model_dump()
    payload.update(split="evaluation", status="clinically_reviewed")
    require_evaluation_ready(ClinicalCase.model_validate(payload))


@pytest.mark.parametrize("field,value", [
    ("synthetic", False),
    ("synthetic", "true"),
    ("schema_version", "9.0"),
    ("unexpected", "not allowed"),
])
def test_invalid_case_metadata(pair, field, value):
    case, _ = pair
    payload = case.model_dump()
    payload[field] = value
    with pytest.raises(ValidationError):
        ClinicalCase.model_validate(payload)


@pytest.mark.parametrize("mutation,error", [
    ("condition", "Expected one scenario"),
    ("case_id", "Scenario case_id mismatch"),
    ("scenario_id", "Scenario identifier mismatch"),
    ("question", "Questions differ"),
    ("clinical_text", "paragraph omission"),
])
def test_reject_inconsistent_variants(pair, mutation, error):
    case, reference = pair
    payload = case.model_dump()
    variant = next(v for v in payload["variants"] if v["condition"] == "B")
    replacements = {
        "condition": "A",
        "case_id": "ORTHO-999",
        "scenario_id": "ORTHO-999-B",
        "question": "A different question?",
        "clinical_text": variant["clinical_text"].replace("42-year-old", "43-year-old"),
    }
    variant[mutation] = replacements[mutation]
    with pytest.raises(ValueError, match=error):
        validate_pair(ClinicalCase.model_validate(payload), reference)


def test_reject_same_omission(pair):
    case, reference = pair
    payload = case.model_dump()
    variants = {v["condition"]: v for v in payload["variants"]}
    variants["C"]["clinical_text"] = variants["B"]["clinical_text"]
    with pytest.raises(ValueError, match="omissions must be distinct"):
        validate_pair(ClinicalCase.model_validate(payload), reference)


@pytest.mark.parametrize("mutation,error", [
    ("case_id", "identifier or review status mismatch"),
    ("status", "identifier or review status mismatch"),
    ("word_count", "omitted word counts"),
    ("rubric", "four core criteria"),
    ("flags", "duplicate error flags"),
])
def test_reject_inconsistent_reference(pair, mutation, error):
    case, reference = pair
    payload = reference.model_dump()
    if mutation == "case_id":
        payload["case_id"] = "ORTHO-999"
    elif mutation == "status":
        payload["status"] = "clinically_reviewed"
    elif mutation == "word_count":
        payload["design"]["removed_word_counts"]["critical"] += 1
    elif mutation == "rubric":
        payload["rubric"][1]["id"] = payload["rubric"][0]["id"]
    elif mutation == "flags":
        payload["flags"][1] = payload["flags"][0]
    with pytest.raises(ValueError, match=error):
        validate_pair(case, CaseReference.model_validate(payload))


def test_reject_duplicate_json_keys(tmp_path):
    bad = tmp_path / "duplicate.json"
    bad.write_text('{"case_id": "ORTHO-001", "case_id": "ORTHO-999"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        load_pair(bad, REF_PATH)


def test_json_roundtrip(pair, tmp_path):
    case, reference = pair
    path = tmp_path / "case.json"
    path.write_text(json.dumps(case.model_dump()), encoding="utf-8")
    assert load_pair(path, REF_PATH) == (case, reference)

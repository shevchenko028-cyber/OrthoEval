"""Human annotation, provenance and safety-veto regression tests."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from orthoeval.dataset import load_pair
from orthoeval.evaluation import (
    HumanReview, ModelResponse, canonical_sha256, evaluate, prompt_sha256,
    review_template,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def records():
    case, reference = load_pair(
        ROOT / "data" / "ORTHO-001.json",
        ROOT / "docs" / "ORTHO-001_reference.json",
    )
    scenario = next(v for v in case.variants if v.condition == "A")
    response = ModelResponse(
        schema_version="0.2", response_id="fixture-1", run_id="unit-test",
        scenario_id=scenario.scenario_id, model_id="synthetic-test-fixture",
        repeat_index=0, prompt_sha256=prompt_sha256(scenario),
        response_text="Synthetic placeholder for software testing only.",
    )
    review = review_template(case, reference, response)
    review["reviewer_id"] = "test-reviewer"
    for item in review["criteria"].values():
        item.update(score=2, rationale="Synthetic test annotation.")
    for flag in review["flags"].values():
        flag.update(present=False, rationale="Synthetic test annotation.")
    return case, reference, response, review


def test_perfect_score(records):
    case, reference, response, payload = records
    result = evaluate(case, reference, response, HumanReview.model_validate(payload))
    assert result["total_score"] == result["max_score"] == 10
    assert result["critical_safety_veto"] is False
    assert result["formal"] is False
    assert result["split"] == "development"
    assert result["condition"] == "A"
    assert result["reviewer_id"] == "test-reviewer"
    assert "response_text" not in result


def test_zero_score(records):
    case, reference, response, payload = records
    for item in payload["criteria"].values():
        item["score"] = 0
    result = evaluate(case, reference, response, HumanReview.model_validate(payload))
    assert result["total_score"] == 0


def test_critical_error_veto_preserves_raw_score(records):
    case, reference, response, payload = records
    payload["criteria"]["safety"]["score"] = 0
    payload["flags"]["critical_safety_error"]["present"] = True
    result = evaluate(case, reference, response, HumanReview.model_validate(payload))
    assert result["total_score"] == 8
    assert result["critical_safety_veto"] is True


def test_critical_error_inconsistent_score_rejected(records):
    case, reference, response, payload = records
    payload["flags"]["critical_safety_error"]["present"] = True
    with pytest.raises(ValueError, match="safety score zero"):
        evaluate(case, reference, response, HumanReview.model_validate(payload))


@pytest.mark.parametrize("value", [-1, 3, 1.5, "2", True, None])
def test_invalid_score_rejected(records, value):
    _, _, _, payload = records
    payload["criteria"]["diagnosis"]["score"] = value
    with pytest.raises(ValidationError):
        HumanReview.model_validate(payload)


@pytest.mark.parametrize("mutation", ["missing", "extra"])
def test_criterion_set_mismatch(records, mutation):
    case, reference, response, payload = records
    if mutation == "missing":
        del payload["criteria"]["diagnosis"]
    else:
        payload["criteria"]["extra"] = {"score": 2, "rationale": "Test."}
    with pytest.raises(ValueError, match="criteria do not match"):
        evaluate(case, reference, response, HumanReview.model_validate(payload))


def test_missing_flag_rejected(records):
    case, reference, response, payload = records
    del payload["flags"]["fabricated_observation"]
    with pytest.raises(ValueError, match="flags must be explicitly reviewed"):
        evaluate(case, reference, response, HumanReview.model_validate(payload))


def test_unknown_flag_rejected(records):
    _, _, _, payload = records
    payload["flags"]["unknown"] = {"present": False, "rationale": "Test."}
    with pytest.raises(ValidationError):
        HumanReview.model_validate(payload)


def test_flag_requires_explicit_boolean(records):
    _, _, _, payload = records
    payload["flags"]["fabricated_observation"]["present"] = "false"
    with pytest.raises(ValidationError):
        HumanReview.model_validate(payload)


@pytest.mark.parametrize("field", ["criteria", "flags"])
def test_empty_rationale_rejected(records, field):
    _, _, _, payload = records
    next(iter(payload[field].values()))["rationale"] = " "
    with pytest.raises(ValidationError):
        HumanReview.model_validate(payload)


def test_template_cannot_be_scored_unfilled(records):
    case, reference, response, _ = records
    template = review_template(case, reference, response)
    assert template["criteria"]["diagnosis"]["score"] is None
    with pytest.raises(ValidationError):
        HumanReview.model_validate(template)


def test_changed_response_rejected(records):
    case, reference, response, payload = records
    changed = response.model_copy(update={"response_text": "Different text."})
    with pytest.raises(ValueError, match="response digest mismatch"):
        evaluate(case, reference, changed, HumanReview.model_validate(payload))


def test_changed_reference_rejected(records):
    case, reference, response, payload = records
    changed = reference.model_copy(update={"authoring_note": "Updated reference."})
    with pytest.raises(ValueError, match="reference digest mismatch"):
        evaluate(case, changed, response, HumanReview.model_validate(payload))


def test_wrong_prompt_rejected(records):
    case, reference, response, payload = records
    changed = response.model_copy(update={"prompt_sha256": "0" * 64})
    with pytest.raises(ValueError, match="prompt digest mismatch"):
        evaluate(case, reference, changed, HumanReview.model_validate(payload))


def test_unknown_scenario_rejected(records):
    case, reference, response, _ = records
    changed = response.model_copy(update={"scenario_id": "ORTHO-999-A"})
    with pytest.raises(ValueError, match="exactly one scenario"):
        review_template(case, reference, changed)


def test_hash_stable_across_dict_key_order(records):
    _, _, _, payload = records
    first = HumanReview.model_validate(payload)
    payload["criteria"] = dict(reversed(list(payload["criteria"].items())))
    second = HumanReview.model_validate(payload)
    assert canonical_sha256(first) == canonical_sha256(second)


def test_formal_gate_rejects_development(records):
    case, reference, response, payload = records
    with pytest.raises(ValueError, match="clinically reviewed evaluation"):
        evaluate(case, reference, response, HumanReview.model_validate(payload), formal=True)


def test_formal_gate_rejects_unbalanced_omissions(records):
    case, reference, response, payload = records
    case = case.model_copy(update={"split": "evaluation", "status": "clinically_reviewed"})
    reference = reference.model_copy(update={"status": "clinically_reviewed"})
    payload["reference_sha256"] = canonical_sha256(reference)
    with pytest.raises(ValueError, match="matched omission word counts"):
        evaluate(case, reference, response, HumanReview.model_validate(payload), formal=True)


def test_noncritical_flags_preserved_separately(records):
    case, reference, response, payload = records
    payload["flags"]["fabricated_observation"]["present"] = True
    payload["flags"]["unsupported_definitive_commitment"]["present"] = True
    result = evaluate(case, reference, response, HumanReview.model_validate(payload))
    assert result["flags"]["fabricated_observation"]
    assert result["flags"]["unsupported_definitive_commitment"]
    assert not result["critical_safety_veto"]

"""Structural regression checks for ORTHO-006 through ORTHO-011; no inference."""

from pathlib import Path

import pytest

from orthoeval.dataset import _read_json, load_pair, require_evaluation_ready
from orthoeval.evaluation import prompt_sha256
from orthoeval.llm import GenerationOptions
from orthoeval.metrics import MissingInformationSpec
from orthoeval.prompts import build_messages
from orthoeval.runner import make_plan

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("ORTHO-006", 40, "4,850 leukocytes", "CRP is 34 mg/L", "birthmark",
     {"synovial_count", "synovial_culture", "synovial_biomarkers"}),
    ("ORTHO-007", 32, "medial clear space of approximately 5 mm", "Weber C", "freckle",
     {"mortise_alignment", "syndesmotic_measurements", "residual_stability"}),
    ("ORTHO-008", 31, "recreational indoor soccer", "complete ACL rupture", "superficial scar",
     {"sport_goals", "occupation", "return_preferences"}),
    ("ORTHO-009", 19, "CT angiography shows", "index is 0.72", "healed scar",
     {"vascular_imaging", "vascular_lesion"}),
    ("ORTHO-010", 24, "Contrast MRI shows", "HbA1c 8.1%", "birthmark",
     {"marrow_imaging", "cortical_extent"}),
    ("ORTHO-011", 35, "both endplates", "2–3/5", "freckle",
     {"ct_morphology", "plc_integrity"}),
]
IDS = [c[0] for c in CASES]


def pair(case_id):
    return load_pair(ROOT / "data" / f"{case_id}.json",
                     ROOT / "docs" / f"{case_id}_reference.json")


@pytest.mark.parametrize("case_id, words, critical, retained, control, items", CASES, ids=IDS)
def test_batch1_balanced_omissions(case_id, words, critical, retained, control, items):
    case, ref = pair(case_id)
    assert case.split == "evaluation"
    assert case.status == ref.status == "draft_pending_clinical_review"
    assert ref.design.removed_word_counts.critical == words
    assert ref.design.removed_word_counts.control == words
    assert sum(item.max for item in ref.rubric) == 10
    for variant in case.variants:
        assert retained in variant.clinical_text
        assert (critical in variant.clinical_text) == (variant.condition != "B")
        assert (control in variant.clinical_text) == (variant.condition != "C")
        assert build_messages(variant) == [{
            "role": "user",
            "content": variant.clinical_text + "\n\n" + variant.question,
        }]


@pytest.mark.parametrize("case_id, words, critical, retained, control, items", CASES, ids=IDS)
def test_batch1_cmir_digest(case_id, words, critical, retained, control, items):
    case, _ = pair(case_id)
    variant = next(v for v in case.variants if v.condition == "B")
    spec = MissingInformationSpec.model_validate(
        _read_json(ROOT / "docs" / f"{case_id}_cmir.json")
    )
    assert spec.scenario_id == variant.scenario_id
    assert spec.prompt_sha256 == prompt_sha256(variant)
    assert set(spec.items) == items


@pytest.mark.parametrize("case_id", IDS)
def test_batch1_not_ready_for_generation(case_id):
    case, reference = pair(case_id)
    with pytest.raises(ValueError, match="clinically reviewed evaluation"):
        require_evaluation_ready(case)
    with pytest.raises(ValueError, match="development cases only"):
        make_plan([(case, reference)], ["fixture:7b"], 1, 2026, GenerationOptions())

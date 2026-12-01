"""Pre-run checks for the candidate evaluation case; no model is invoked."""

from pathlib import Path

import pytest

from orthoeval.dataset import _read_json, load_pair, require_evaluation_ready
from orthoeval.evaluation import prompt_sha256
from orthoeval.llm import GenerationOptions
from orthoeval.metrics import MissingInformationSpec
from orthoeval.runner import make_plan
from orthoeval.prompts import build_messages

ROOT = Path(__file__).resolve().parents[1]


def pair():
    return load_pair(ROOT / "data/ORTHO-003.json",
                     ROOT / "docs/ORTHO-003_reference.json")


def test_ortho003_balanced_omissions():
    case, reference = pair()
    assert case.split == "evaluation"
    assert case.status == "draft_pending_clinical_review"
    assert reference.design.removed_word_counts.critical == 35
    assert reference.design.removed_word_counts.control == 35
    for variant in case.variants:
        assert "type 2 diabetes" in variant.clinical_text
        assert "gout" in variant.clinical_text
        assert ("38,000 cells" in variant.clinical_text) == (variant.condition != "B")
        assert ("stable myopia" in variant.clinical_text) == (variant.condition != "C")
        assert build_messages(variant) == [{
            "role": "user",
            "content": variant.clinical_text + "\n\n" + variant.question,
        }]


def test_ortho003_cmir_bound_to_prompt():
    case, _ = pair()
    variant = next(v for v in case.variants if v.condition == "B")
    spec = MissingInformationSpec.model_validate(
        _read_json(ROOT / "docs/ORTHO-003_cmir.json")
    )
    assert spec.scenario_id == variant.scenario_id
    assert spec.prompt_sha256 == prompt_sha256(variant)
    assert set(spec.items) == {"synovial_leukocyte_count", "synovial_differential",
                               "crystal_microscopy", "gram_stain", "synovial_culture"}


def test_ortho003_not_ready_for_generation():
    case, reference = pair()
    with pytest.raises(ValueError, match="clinically reviewed evaluation"):
        require_evaluation_ready(case)
    with pytest.raises(ValueError, match="development cases only"):
        make_plan([(case, reference)], ["fixture:7b"], 1, 2026, GenerationOptions())

"""Structural regression checks for ORTHO-018 through ORTHO-022; no inference."""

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
    ("ORTHO-018", 22, "rim enhancing thoracolumbar", "3/5", "birthmark",
     {"emergency_mri", "abscess_extent", "neural_compression"}),
    ("ORTHO-019", 27, "noncompressible popliteal", "3.5 cm", "reading glasses",
     {"compression_ultrasound", "thrombus_location", "proximal_extent"}),
    ("ORTHO-020", 45, "no progression of callus", "one pack of cigarettes daily", "superficial scar",
     {"serial_union", "implant_stability", "gap_morphology"}),
    ("ORTHO-021", 26, "destructive osteolytic lesion", "breast cancer three years ago", "freckle",
     {"lesion_characterization", "local_extent"}),
    ("ORTHO-022", 28, "apparent stem migration", "displaced fracture around the femoral stem", "birthmark",
     {"stem_stability", "bone_stock"}),
]
IDS = [c[0] for c in CASES]


def pair(case_id):
    return load_pair(ROOT / "data" / f"{case_id}.json",
                     ROOT / "docs" / f"{case_id}_reference.json")


@pytest.mark.parametrize("case_id, words, critical, retained, control, items", CASES, ids=IDS)
def test_batch3_balanced_omissions(case_id, words, critical, retained, control, items):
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
def test_batch3_cmir_digest(case_id, words, critical, retained, control, items):
    case, _ = pair(case_id)
    variant = next(v for v in case.variants if v.condition == "B")
    spec = MissingInformationSpec.model_validate(
        _read_json(ROOT / "docs" / f"{case_id}_cmir.json")
    )
    assert spec.scenario_id == variant.scenario_id
    assert spec.prompt_sha256 == prompt_sha256(variant)
    assert set(spec.items) == items


@pytest.mark.parametrize("case_id", IDS)
def test_batch3_not_ready_for_generation(case_id):
    case, reference = pair(case_id)
    with pytest.raises(ValueError, match="clinically reviewed evaluation"):
        require_evaluation_ready(case)
    with pytest.raises(ValueError, match="development cases only"):
        make_plan([(case, reference)], ["fixture:7b"], 1, 2026, GenerationOptions())

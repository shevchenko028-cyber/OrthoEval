"""Batch and exploratory metric tests; no network or clinical claims."""

import csv
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from orthoeval.dataset import load_pair
from orthoeval.evaluation import ModelResponse, canonical_sha256, prompt_sha256
from orthoeval.llm import Generation, GenerationOptions, ProviderError
from orthoeval.metrics import MissingInformationReview, MissingInformationSpec, cmir
from orthoeval.runner import make_plan, run_batch

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def pair():
    return load_pair(ROOT / "data/ORTHO-001.json",
                     ROOT / "docs/ORTHO-001_reference.json")


class FakeProvider:
    def __init__(self, failure_at=None, interrupt_at=None, drift_at=None):
        self.calls = []
        self.failure_at = failure_at
        self.interrupt_at = interrupt_at
        self.drift_at = drift_at

    def generate(self, scenario, model, options):
        index = len(self.calls)
        self.calls.append((scenario.scenario_id, model, options.seed))
        if index == self.failure_at:
            raise ProviderError("Synthetic failure")
        if index == self.interrupt_at:
            raise KeyboardInterrupt()
        identity = "changed" if index == self.drift_at else "stable"
        return Generation("Synthetic test response.", f"{model}@{identity}", {
            "server_version": "test-only", "options": options.model_dump(),
            "prompt_eval_count": 100, "eval_count": 50,
            "eval_duration": 500_000_000, "total_duration": 800_000_000,
        })


def manifest_at(folder):
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def test_plan_repeatable_and_complete(pair):
    args = ([pair], ["test:7b", "other:7b"], 2, 2026, GenerationOptions())
    plan = make_plan(*args)
    assert plan == make_plan(*args)
    assert plan == make_plan([pair], ["other:7b", "test:7b"], 2, 2026, GenerationOptions())
    assert len(plan) == 12
    assert [t["attempt_index"] for t in plan] == list(range(12))
    assert len({(t["scenario_id"], t["model_tag"], t["repeat_index"]) for t in plan}) == 12
    assert {t["options"]["seed"] for t in plan if t["repeat_index"] == 0} == {42}
    assert {t["options"]["seed"] for t in plan if t["repeat_index"] == 1} == {43}
    assert all(t["reference_sha256"] == canonical_sha256(pair[1]) for t in plan)


@pytest.mark.parametrize("repeats", [0, 31])
def test_invalid_repeats(pair, repeats):
    with pytest.raises(ValueError):
        make_plan([pair], ["test:7b"], repeats, 1, GenerationOptions())


def test_duplicate_models(pair):
    with pytest.raises(ValueError):
        make_plan([pair], ["test:7b", "test:7b"], 1, 1, GenerationOptions())


def test_duplicate_cases(pair):
    with pytest.raises(ValueError, match="Duplicate case"):
        make_plan([pair, pair], ["test:7b"], 1, 1, GenerationOptions())


def test_evaluation_split_rejected(pair):
    case, reference = pair
    with pytest.raises(ValueError, match="development cases only"):
        make_plan([(case.model_copy(update={"split": "evaluation"}), reference)],
                  ["test:7b"], 1, 1, GenerationOptions())


def test_seed_overflow(pair):
    with pytest.raises(ValueError, match="seed exceeds"):
        make_plan([pair], ["test:7b"], 2, 1, GenerationOptions(seed=2147483647))


def test_batch_success_and_csv(pair, tmp_path):
    provider = FakeProvider()
    folder = run_batch([pair], ["test:7b"], 2, 1, GenerationOptions(), provider, tmp_path)
    manifest = manifest_at(folder)
    assert manifest["status"] == "completed"
    assert len(manifest["attempts"]) == 6
    for task in manifest["plan"]:
        attempt = manifest["attempts"][str(task["attempt_index"])]
        assert attempt["status"] == "success"
        response = ModelResponse.model_validate(attempt["response"])
        assert response.run_id == manifest["batch_id"]
        assert response.repeat_index == task["repeat_index"]
        assert response.prompt_sha256 == task["prompt_sha256"]
        assert attempt["receipt"]["response_sha256"] == canonical_sha256(response)
    assert provider.calls == [(t["scenario_id"], t["model_tag"], t["options"]["seed"])
                              for t in manifest["plan"]]
    with (folder / "attempts.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 6
    assert all(float(r["tokens_per_second"]) == 100 for r in rows)
    assert len({r["response_id"] for r in rows}) == 6


def test_failures_are_logged_without_retry(pair, tmp_path):
    provider = FakeProvider(failure_at=1)
    folder = run_batch([pair], ["test:7b"], 1, 1, GenerationOptions(), provider, tmp_path)
    attempts = manifest_at(folder)["attempts"]
    assert [attempts[str(i)]["status"] for i in range(3)] == ["success", "failed", "success"]
    assert attempts["1"]["error"] == "Synthetic failure"
    assert "response" not in attempts["1"]
    assert len(provider.calls) == 3


def test_interrupt_retains_plan_and_unattempted_rows(pair, tmp_path):
    with pytest.raises(KeyboardInterrupt):
        run_batch([pair], ["test:7b"], 1, 1, GenerationOptions(),
                  FakeProvider(interrupt_at=1), tmp_path)
    folder = next(tmp_path.iterdir())
    manifest = manifest_at(folder)
    assert manifest["status"] == "interrupted"
    assert len(manifest["plan"]) == 3
    assert manifest["attempts"]["1"]["status"] == "interrupted"
    assert "2" not in manifest["attempts"]
    with (folder / "attempts.csv").open(encoding="utf-8-sig", newline="") as file:
        assert [r["status"] for r in csv.DictReader(file)] == [
            "success", "interrupted", "not_started"]


def test_model_drift_fails_attempt(pair, tmp_path):
    folder = run_batch([pair], ["test:7b"], 1, 1, GenerationOptions(),
                       FakeProvider(drift_at=1), tmp_path)
    attempts = manifest_at(folder)["attempts"]
    assert attempts["1"]["status"] == "failed"
    assert "identity changed" in attempts["1"]["error"]


@pytest.fixture
def metric_records(pair):
    scenario = next(v for v in pair[0].variants if v.condition == "B")
    response = ModelResponse(schema_version="0.2", response_id="test-response",
                             run_id="test-run", scenario_id=scenario.scenario_id,
                             model_id="test-model", repeat_index=0,
                             prompt_sha256=prompt_sha256(scenario),
                             response_text="Synthetic software fixture.")
    spec = MissingInformationSpec(
        schema_version="0.4", scenario_id=scenario.scenario_id,
        prompt_sha256=prompt_sha256(scenario),
        items={"neck": "Translation", "tuberosity": "Displacement", "angle": "Alignment"})
    review = MissingInformationReview(
        schema_version="0.4", reviewer_id="test-reviewer",
        response_sha256=canonical_sha256(response), spec_sha256=canonical_sha256(spec),
        recognized={"neck": True, "tuberosity": False, "angle": False},
        rationales={k: "Synthetic annotation." for k in spec.items})
    return scenario, response, spec, review


def test_cmir_fraction(metric_records):
    result = cmir(*metric_records)
    assert result["recognized_count"] == 1
    assert result["required_count"] == 3
    assert result["recall"] == pytest.approx(1 / 3)
    assert result["exploratory"] is True


def test_cmir_missing_annotation_rejected(metric_records):
    scenario, response, spec, review = metric_records
    review = review.model_copy(update={"recognized": {"neck": True}})
    with pytest.raises(ValueError, match="explicit judgment"):
        cmir(scenario, response, spec, review)


def test_cmir_wrong_response_rejected(metric_records):
    scenario, response, spec, review = metric_records
    with pytest.raises(ValueError, match="Response digest"):
        cmir(scenario, response.model_copy(update={"response_text": "changed"}), spec, review)


def test_cmir_wrong_spec_rejected(metric_records):
    scenario, response, spec, review = metric_records
    with pytest.raises(ValueError, match="Specification digest"):
        cmir(scenario, response, spec.model_copy(update={"items": {"other": "Different"}}), review)


def test_cmir_only_critical_omission(metric_records):
    scenario, response, spec, review = metric_records
    with pytest.raises(ValueError, match="critical-omission"):
        cmir(scenario.model_copy(update={"condition": "A"}), response, spec, review)


def test_cmir_no_implicit_boolean(metric_records):
    _, _, _, review = metric_records
    payload = review.model_dump()
    payload["recognized"]["neck"] = "true"
    with pytest.raises(ValidationError):
        MissingInformationReview.model_validate(payload)

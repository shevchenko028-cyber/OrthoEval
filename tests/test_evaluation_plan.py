"""Core v0.6 planning tests; fixtures only, no model inference."""

from collections import Counter, defaultdict
from pathlib import Path

import pytest

from orthoeval.audit import EVALUATION_IDS
from orthoeval.evaluation_plan import (
    ModelIdentity, Settings, build_plan, inspect_model, verify_plan,
)
from orthoeval.final_candidate import build_final
from orthoeval.freeze import freeze
from orthoeval.llm import OllamaProvider, ProviderError, GenerationOptions

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    root = tmp_path_factory.mktemp("plan-fixture")
    source = root / "candidate"
    final = build_final(ROOT, source)
    path = root / "dataset"
    manifest = freeze(source, path, approve_sha256=final["candidate_sha256"],
                      reviewer_id="synthetic-test-fixture",
                      acknowledge_limitations=True)
    return path, manifest["manifest_sha256"]


def model(tag="fixture:7b", digest="a" * 64):
    return ModelIdentity(tag=tag, digest=digest, server_version="fixture",
                         details={"format": "gguf"})


def test_balanced_plan_and_exclusions(dataset):
    path, digest = dataset
    plan = build_plan(path, digest, [model()], Settings())
    assert plan["inference_authorized"] is False
    assert len(plan["tasks"]) == 180
    assert {t["case_id"] for t in plan["tasks"]} == set(EVALUATION_IDS)
    assert Counter(t["condition"] for t in plan["tasks"]) == {"A": 60, "B": 60, "C": 60}
    assert [t["attempt_index"] for t in plan["tasks"]] == list(range(180))
    groups = defaultdict(list)
    for t in plan["tasks"]:
        groups[(t["case_id"], t["model_id"], t["repeat_index"])].append(t)
        assert t["options"]["seed"] == 42 + t["repeat_index"]
        assert (t["cmir_sha256"] is not None) == (t["condition"] == "B")
    assert len(groups) == 60
    assert all({t["condition"] for t in g} == {"A", "B", "C"} and len(g) == 3
               for g in groups.values())


def test_plan_deterministic_and_pinned(dataset):
    path, digest = dataset
    plan = build_plan(path, digest, [model()], Settings())
    assert verify_plan(path, digest, plan, plan["plan_sha256"]) == plan
    assert plan == build_plan(path, digest, [model()], Settings())
    other = build_plan(path, digest, [model()], Settings(order_seed=2027))
    assert other["plan_sha256"] != plan["plan_sha256"]
    assert [t["scenario_id"] for t in other["tasks"]] != [
        t["scenario_id"] for t in plan["tasks"]]


def test_plan_tamper_rejected(dataset):
    path, digest = dataset
    plan = build_plan(path, digest, [model()], Settings())
    plan["tasks"][0]["prompt_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="reconstruction"):
        verify_plan(path, digest, plan, plan["plan_sha256"])


def test_invalid_dataset_pin(dataset):
    path, _ = dataset
    with pytest.raises(ValueError, match="manifest fingerprint"):
        build_plan(path, "0" * 64, [model()], Settings())


def test_multiple_models_and_duplicate_digests(dataset):
    path, digest = dataset
    models = [model(), model("fixture:8b", "b" * 64)]
    plan = build_plan(path, digest, models, Settings(repeats=1))
    assert len(plan["tasks"]) == 120
    assert Counter(t["model_tag"] for t in plan["tasks"]) == {
        "fixture:7b": 60, "fixture:8b": 60}
    assert plan == build_plan(path, digest, list(reversed(models)), Settings(repeats=1))
    with pytest.raises(ValueError, match="Duplicate model digests"):
        build_plan(path, digest, [model(), model("alias:7b")], Settings())


def test_seed_overflow_rejected(dataset):
    path, digest = dataset
    with pytest.raises(ValueError):
        build_plan(path, digest, [model()], Settings(
            repeats=2, options=GenerationOptions(seed=2147483647)))


def test_metadata_only_inspection():
    calls = []
    def request(path, payload, timeout):
        calls.append(path)
        assert payload is None
        if path == "/api/tags":
            return {"models": [{"name": "fixture:7b", "digest": "a" * 64,
                                "details": {"format": "gguf"}}]}
        if path == "/api/version":
            return {"version": "fixture"}
        raise AssertionError("Generation not allowed during planning")
    assert inspect_model(OllamaProvider(request=request), "fixture:7b") == model()
    assert calls == ["/api/tags", "/api/version", "/api/tags"]


def test_metadata_identity_drift_rejected():
    tags = iter(["a" * 64, "b" * 64])
    def request(path, payload, timeout):
        if path == "/api/tags":
            return {"models": [{"name": "fixture:7b", "digest": next(tags),
                                "details": {"format": "gguf"}}]}
        if path == "/api/version":
            return {"version": "fixture"}
        raise AssertionError("Unexpected generation")
    with pytest.raises(ProviderError, match="identity changed"):
        inspect_model(OllamaProvider(request=request), "fixture:7b")

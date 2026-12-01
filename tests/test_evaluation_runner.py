"""Evaluation execution tests use a fake local provider, never a real model."""

import csv
from pathlib import Path

import pytest

from orthoeval.dataset import _read_json
from orthoeval.evaluation import ModelResponse, canonical_sha256, prompt_sha256
from orthoeval.evaluation_plan import ModelIdentity, Settings, build_plan
from orthoeval.evaluation_runner import RunAuthorization, execute_plan, preflight
from orthoeval.final_candidate import build_final
from orthoeval.freeze import freeze
from orthoeval.llm import Generation, OllamaProvider, ProviderError

ROOT = Path(__file__).resolve().parents[1]
TAG = "fixture:7b"
DIGEST = "a" * 64
VERSION = "fixture"
DETAILS = {"format": "gguf"}


class FixtureProvider(OllamaProvider):
    def __init__(self, *, fail_at=None, drift_at=None, interrupt_at=None,
                 bad_receipt_at=None):
        super().__init__(request=self.request)
        self.calls = []
        self.generated = []
        self.digest = DIGEST
        self.fail_at = fail_at
        self.drift_at = drift_at
        self.interrupt_at = interrupt_at
        self.bad_receipt_at = bad_receipt_at

    def request(self, path, payload, timeout):
        self.calls.append(path)
        assert payload is None
        if path == "/api/tags":
            return {"models": [{"name": TAG, "digest": self.digest,
                                "details": DETAILS}]}
        if path == "/api/version":
            return {"version": VERSION}
        raise AssertionError("Real chat endpoint forbidden in fixture")

    def generate(self, scenario, model, options):
        i = len(self.generated)
        self.generated.append((scenario.scenario_id, prompt_sha256(scenario),
                               options.model_dump(mode="json")))
        if i == self.fail_at:
            raise ProviderError("fixture incomplete generation")
        if i == self.interrupt_at:
            raise KeyboardInterrupt()
        metadata = {"provider": "ollama", "model_tag": model,
                    "model_digest": self.digest, "server_version": VERSION,
                    "model_details": DETAILS, "options": options.model_dump(),
                    "done_reason": "stop"}
        result = Generation("Synthetic test response.", f"ollama:{model}@{self.digest}",
                            metadata)
        if i == self.drift_at:
            self.digest = "b" * 64
        if i == self.bad_receipt_at:
            metadata["options"] = dict(metadata["options"], seed=999)
        return result


@pytest.fixture(scope="module")
def setup_plan(tmp_path_factory):
    root = tmp_path_factory.mktemp("execution-fixture")
    candidate = root / "candidate"
    final = build_final(ROOT, candidate)
    dataset = root / "dataset"
    manifest = freeze(candidate, dataset, approve_sha256=final["candidate_sha256"],
                      reviewer_id="synthetic-test-fixture", acknowledge_limitations=True)
    digest = manifest["manifest_sha256"]
    identity = ModelIdentity(tag=TAG, digest=DIGEST, server_version=VERSION,
                             details=DETAILS)
    plan = build_plan(dataset, digest, [identity], Settings(repeats=1))
    return dataset, digest, plan, plan["plan_sha256"]


def auth(args):
    return RunAuthorization(schema_version="0.6",
                            purpose="formal_evaluation_authorization",
                            decision="authorize", dataset_manifest_sha256=args[1],
                            plan_sha256=args[3], authorized_by="synthetic-test-fixture",
                            acknowledged_policy=True)


def test_metadata_preflight(setup_plan):
    provider = FixtureProvider()
    result = preflight(*setup_plan, provider)
    assert result["planned_attempts"] == 60
    assert result["inference_performed"] is False
    assert provider.generated == []
    assert provider.calls == ["/api/tags", "/api/version", "/api/tags"]


def test_preflight_rejects_changed_identity(setup_plan):
    provider = FixtureProvider()
    provider.digest = "b" * 64
    with pytest.raises(ProviderError, match="identity differs"):
        preflight(*setup_plan, provider)
    assert provider.generated == []


def test_wrong_authorization_rejected_before_provider_calls(setup_plan, tmp_path):
    provider = FixtureProvider()
    approval = auth(setup_plan).model_copy(update={"plan_sha256": "0" * 64})
    with pytest.raises(ValueError, match="Authorization fingerprint"):
        execute_plan(*setup_plan, approval, provider, tmp_path)
    assert not provider.calls and not provider.generated
    assert not list(tmp_path.iterdir())


def test_completed_run_receipts_and_no_retry(setup_plan, tmp_path):
    provider = FixtureProvider(fail_at=1)
    path = execute_plan(*setup_plan, auth(setup_plan), provider, tmp_path)
    m = _read_json(path / "manifest.json")
    assert m["status"] == "completed"
    assert len(m["attempts"]) == 60
    assert len(provider.generated) == 60
    assert m["attempts"]["1"]["status"] == "failed"
    assert "response" not in m["attempts"]["1"]
    assert [t[0] for t in provider.generated] == [t["scenario_id"] for t in m["plan"]]
    for t in m["plan"]:
        attempt = m["attempts"][str(t["attempt_index"])]
        if attempt["status"] != "success":
            continue
        response = ModelResponse.model_validate(attempt["response"])
        receipt = attempt["receipt"]
        assert receipt["response_sha256"] == canonical_sha256(response)
        assert receipt["plan_sha256"] == setup_plan[3]
        assert receipt["dataset_manifest_sha256"] == setup_plan[1]
        assert receipt["reference_sha256"] == t["reference_sha256"]
        assert receipt["cmir_sha256"] == t["cmir_sha256"]
        assert response.prompt_sha256 == t["prompt_sha256"]
        assert response.repeat_index == t["repeat_index"]
    with (path / "attempts.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 60
    assert sum(r["status"] == "success" for r in rows) == 59
    other = FixtureProvider()
    with pytest.raises(FileExistsError):
        execute_plan(*setup_plan, auth(setup_plan), other, tmp_path)
    assert not other.generated


@pytest.mark.parametrize("kwargs,error", [
    ({"drift_at": 0}, "identity differs"),
    ({"bad_receipt_at": 0}, "receipt identity/options"),
])
def test_fatal_integrity_error_stops_run(setup_plan, tmp_path, kwargs, error):
    provider = FixtureProvider(**kwargs)
    with pytest.raises(ProviderError, match=error):
        execute_plan(*setup_plan, auth(setup_plan), provider, tmp_path)
    m = _read_json(tmp_path / setup_plan[3] / "manifest.json")
    assert m["status"] == "interrupted"
    assert m["attempts"]["0"]["status"] == "error"
    assert "response" not in m["attempts"]["0"]
    assert len(m["attempts"]) == len(provider.generated) == 1
    assert not m["attempts"].get("1")


def test_interruption_journal_preserved(setup_plan, tmp_path):
    provider = FixtureProvider(interrupt_at=1)
    with pytest.raises(KeyboardInterrupt):
        execute_plan(*setup_plan, auth(setup_plan), provider, tmp_path)
    path = tmp_path / setup_plan[3]
    m = _read_json(path / "manifest.json")
    assert m["status"] == "interrupted"
    assert m["attempts"]["0"]["status"] == "success"
    assert m["attempts"]["1"]["status"] == "interrupted"
    with (path / "attempts.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows[2]["status"] == "not_started"
    assert len(rows) == 60


def test_plan_change_rejected_before_inference(setup_plan, tmp_path):
    dataset, digest, plan, plan_sha = setup_plan
    tampered = dict(plan, tasks=plan["tasks"][:-1])
    provider = FixtureProvider()
    with pytest.raises(ValueError, match="reconstruction"):
        execute_plan(dataset, digest, tampered, plan_sha, auth(setup_plan),
                     provider, tmp_path)
    assert not provider.calls and not provider.generated

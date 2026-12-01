"""Network-free adapter and collector tests using an injected HTTP transport."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from orthoeval.collect import collect, save_run
from orthoeval.dataset import load_pair
from orthoeval.evaluation import ModelResponse, canonical_sha256, prompt_sha256
from orthoeval.llm import GenerationOptions, OllamaProvider, ProviderError
from orthoeval.prompts import build_messages

ROOT = Path(__file__).resolve().parents[1]
MODEL = "qwen2.5:7b"
DIGEST = "a" * 64


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.tag_calls = 0
        self.models = [{
            "name": MODEL, "digest": DIGEST,
            "details": {"format": "gguf", "quantization_level": "Q4_K_M"},
        }]
        self.chat = {
            "model": MODEL, "done": True, "done_reason": "stop",
            "message": {"role": "assistant", "content": "Synthetic fixture answer."},
            "eval_count": 10,
        }
        self.version = {"version": "test-only"}
        self.change_digest = False

    def __call__(self, path, payload, timeout):
        self.calls.append((path, payload, timeout))
        if path == "/api/tags":
            self.tag_calls += 1
            if self.change_digest and self.tag_calls > 1:
                return {"models": [dict(self.models[0], digest="b" * 64)]}
            return {"models": self.models}
        if path == "/api/version":
            return self.version
        if path == "/api/chat":
            return self.chat
        raise AssertionError(path)


@pytest.fixture
def case():
    return load_pair(ROOT / "data/ORTHO-001.json",
                     ROOT / "docs/ORTHO-001_reference.json")[0]


def test_adapter_payload_and_metadata(case):
    api = FakeAPI()
    scenario = case.variants[0]
    options = GenerationOptions()
    generation = OllamaProvider(api).generate(scenario, MODEL, options)
    assert generation.text == "Synthetic fixture answer."
    assert generation.model_id == f"ollama:{MODEL}@{DIGEST}"
    assert generation.metadata["server_version"] == "test-only"
    assert generation.metadata["eval_count"] == 10
    assert [call[0] for call in api.calls] == [
        "/api/tags", "/api/version", "/api/chat", "/api/tags"
    ]
    assert api.calls[2][1] == {
        "model": MODEL, "messages": build_messages(scenario),
        "stream": False, "options": options.model_dump(),
    }


@pytest.mark.parametrize("name", ["qwen2.5", "qwen2.5:cloud", "other:7b", "https://test:7b"])
def test_reject_nonlocal_or_missing_tag(case, name):
    api = FakeAPI()
    with pytest.raises(ProviderError):
        OllamaProvider(api).generate(case.variants[0], name, GenerationOptions())
    assert not any(c[0] == "/api/chat" for c in api.calls)


@pytest.mark.parametrize("mutation", ["digest", "format", "remote"])
def test_reject_invalid_local_metadata(case, mutation):
    api = FakeAPI()
    if mutation == "digest":
        api.models[0]["digest"] = "bad"
    elif mutation == "format":
        api.models[0]["details"]["format"] = "unknown"
    else:
        api.models[0]["remote_host"] = "https://example.invalid"
    with pytest.raises(ProviderError):
        OllamaProvider(api).generate(case.variants[0], MODEL, GenerationOptions())


@pytest.mark.parametrize("mutation", ["not_done", "length", "wrong_model", "empty", "role", "tools"])
def test_reject_incomplete_or_unexpected_reply(case, mutation):
    api = FakeAPI()
    if mutation == "not_done":
        api.chat["done"] = False
    elif mutation == "length":
        api.chat["done_reason"] = "length"
    elif mutation == "wrong_model":
        api.chat["model"] = "other:7b"
    elif mutation == "empty":
        api.chat["message"]["content"] = " "
    elif mutation == "role":
        api.chat["message"]["role"] = "user"
    else:
        api.chat["message"]["tool_calls"] = [{"name": "test"}]
    with pytest.raises(ProviderError):
        OllamaProvider(api).generate(case.variants[0], MODEL, GenerationOptions())


def test_reject_digest_change(case):
    api = FakeAPI()
    api.change_digest = True
    with pytest.raises(ProviderError, match="digest changed"):
        OllamaProvider(api).generate(case.variants[0], MODEL, GenerationOptions())


def test_missing_server_version(case):
    api = FakeAPI()
    api.version = {}
    with pytest.raises(ProviderError, match="server version"):
        OllamaProvider(api).generate(case.variants[0], MODEL, GenerationOptions())


@pytest.mark.parametrize("options", [{"temperature": -1.0}, {"num_ctx": 1},
                                     {"num_predict": 0}, {"seed": -1}])
def test_option_bounds(options):
    with pytest.raises(ValidationError):
        GenerationOptions(**options)


@pytest.mark.parametrize("condition", ["A", "B", "C"])
def test_collect_and_save(case, tmp_path, condition):
    response, receipt = collect(case, condition, MODEL, GenerationOptions(),
                                OllamaProvider(FakeAPI()))
    scenario = next(v for v in case.variants if v.condition == condition)
    assert response.scenario_id == scenario.scenario_id
    assert response.prompt_sha256 == prompt_sha256(scenario)
    assert receipt["response_sha256"] == canonical_sha256(response)
    assert receipt["mode"] == "development"
    path = save_run(tmp_path, response, receipt)
    bundle = json.loads(path.read_text(encoding="utf-8"))
    assert ModelResponse.model_validate(bundle["response"]) == response
    assert bundle["receipt"] == receipt
    with pytest.raises(FileExistsError):
        save_run(tmp_path, response, receipt)


def test_collector_rejects_evaluation_split(case):
    evaluation_case = case.model_copy(update={"split": "evaluation"})
    api = FakeAPI()
    with pytest.raises(ValueError, match="development cases only"):
        collect(evaluation_case, "A", MODEL, GenerationOptions(), OllamaProvider(api))
    assert api.calls == []


def test_collector_rejects_unknown_condition(case):
    with pytest.raises(ValueError, match="matching condition"):
        collect(case, "D", MODEL, GenerationOptions(), OllamaProvider(FakeAPI()))

"""Local Ollama adapter for development-only experiments."""

import json
import re
from dataclasses import dataclass
from typing import Annotated, Protocol
from urllib.error import URLError
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)

from pydantic import Field

from .prompts import build_messages
from .schema import Scenario, StrictModel

BASE_URL = "http://127.0.0.1:11434"
MAX_BYTES = 8 * 1024 * 1024


class ProviderError(RuntimeError):
    """Transport, provider, identity or incomplete-response failure."""


class GenerationOptions(StrictModel):
    temperature: Annotated[float, Field(ge=0, le=2)] = 0.0
    seed: Annotated[int, Field(ge=0, le=2147483647)] = 42
    num_ctx: Annotated[int, Field(ge=2048, le=32768)] = 4096
    num_predict: Annotated[int, Field(ge=1, le=8192)] = 1024


@dataclass(frozen=True)
class Generation:
    text: str
    model_id: str
    metadata: dict


class LLMProvider(Protocol):
    def generate(self, scenario: Scenario, model: str,
                 options: GenerationOptions) -> Generation: ...


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ProviderError("Redirects are not allowed for the local API")


def local_request(path: str, payload: dict | None, timeout: float) -> dict:
    if path not in {"/api/chat", "/api/tags", "/api/version"}:
        raise ProviderError("Unexpected API path")
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(BASE_URL + path, data=body,
                      headers={"Content-Type": "application/json"})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ProviderError("API response exceeds size limit")
        data = json.loads(raw)
    except (OSError, URLError, ValueError) as exc:
        raise ProviderError("Local Ollama request failed: " + str(exc)) from exc
    if not isinstance(data, dict) or "error" in data:
        raise ProviderError("Invalid or failed Ollama response")
    return data


class OllamaProvider:
    def __init__(self, request=local_request, timeout: float = 180.0):
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        self._request = request
        self.timeout = timeout

    def _local_model(self, name: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+", name):
            raise ProviderError("Use an explicit installed model tag")
        if "cloud" in name.lower():
            raise ProviderError("Cloud models are not allowed")
        models = self._request("/api/tags", None, self.timeout).get("models")
        if not isinstance(models, list):
            raise ProviderError("Invalid installed model list")
        matches = [m for m in models if isinstance(m, dict) and m.get("name") == name]
        if len(matches) != 1:
            raise ProviderError("Requested model is not uniquely installed")
        model = matches[0]
        details = model.get("details")
        if (not isinstance(details, dict) or details.get("format") != "gguf"
                or model.get("remote_host") or model.get("remote_model")):
            raise ProviderError("Expected a local GGUF model")
        digest = model.get("digest")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ProviderError("Missing or invalid model digest")
        return model

    def generate(self, scenario: Scenario, model: str,
                 options: GenerationOptions) -> Generation:
        before = self._local_model(model)
        version = self._request("/api/version", None, self.timeout).get("version")
        if not isinstance(version, str) or not version.strip():
            raise ProviderError("Missing Ollama server version")
        payload = {
            "model": model, "messages": build_messages(scenario),
            "stream": False, "options": options.model_dump(),
        }
        result = self._request("/api/chat", payload, self.timeout)
        if result.get("model") != model:
            raise ProviderError("Returned model does not match requested tag")
        if result.get("done") is not True or result.get("done_reason") != "stop":
            raise ProviderError("Incomplete generation; do not score as a full answer")
        message = result.get("message")
        if (not isinstance(message, dict) or message.get("role") != "assistant"
                or message.get("tool_calls") or message.get("images")):
            raise ProviderError("Unexpected assistant message")
        text = message.get("content")
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("Empty or invalid model response")
        after = self._local_model(model)
        if after["digest"] != before["digest"]:
            raise ProviderError("Model digest changed during generation")
        metadata = {
            "provider": "ollama", "server_version": version,
            "model_tag": model, "model_digest": before["digest"],
            "model_details": before["details"],
            "options": options.model_dump(), "done_reason": "stop",
        }
        for key in ("created_at", "total_duration", "load_duration",
                    "prompt_eval_count", "prompt_eval_duration",
                    "eval_count", "eval_duration"):
            if key in result:
                metadata[key] = result[key]
        return Generation(text.strip(), f"ollama:{model}@{before['digest']}", metadata)

"""Collect one development response; formal experiment orchestration is future work."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .dataset import load_pair
from .evaluation import ModelResponse, canonical_sha256, prompt_sha256
from .llm import GenerationOptions, LLMProvider, OllamaProvider, ProviderError
from .schema import ClinicalCase


def collect(case: ClinicalCase, condition: str, model: str,
            options: GenerationOptions, provider: LLMProvider) -> tuple[ModelResponse, dict]:
    if case.split != "development":
        raise ValueError("This collector accepts development cases only")
    matches = [v for v in case.variants if v.condition == condition]
    if len(matches) != 1:
        raise ValueError("Expected exactly one matching condition")
    scenario = matches[0]
    started = datetime.now(timezone.utc).isoformat()
    generation = provider.generate(scenario, model, options)
    response = ModelResponse(
        schema_version="0.2", response_id=str(uuid4()), run_id=str(uuid4()),
        scenario_id=scenario.scenario_id, model_id=generation.model_id,
        repeat_index=0, prompt_sha256=prompt_sha256(scenario),
        response_text=generation.text,
    )
    receipt = {
        "schema_version": "0.3", "mode": "development",
        "run_id": response.run_id, "response_id": response.response_id,
        "response_sha256": canonical_sha256(response),
        "prompt_sha256": response.prompt_sha256,
        "started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
        "generation": generation.metadata,
    }
    return response, receipt


def save_run(root: Path, response: ModelResponse, receipt: dict) -> Path:
    # An exclusive run directory prevents accidental overwrite. The single JSON
    # bundle keeps response and receipt together for inspection.
    root.mkdir(parents=True, exist_ok=True)
    folder = root / response.run_id
    folder.mkdir(exist_ok=False)
    target = folder / "run.json"
    temporary = folder / "run.tmp"
    temporary.write_text(json.dumps({
        "response": response.model_dump(mode="json"), "receipt": receipt,
    }, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(target)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect one local development answer")
    parser.add_argument("case", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--condition", choices=["A", "B", "C"], required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--num-ctx", type=int, default=4096)
    parser.add_argument("--num-predict", type=int, default=1024)
    args = parser.parse_args()
    try:
        case, _ = load_pair(args.case, args.reference)
        options = GenerationOptions(seed=args.seed, temperature=args.temperature,
                                    num_ctx=args.num_ctx, num_predict=args.num_predict)
        response, receipt = collect(case, args.condition, args.model, options, OllamaProvider())
        target = save_run(Path("results/raw"), response, receipt)
    except (OSError, ValueError, ProviderError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(f"PASS: {response.scenario_id} | {args.model}")
    print(f"Saved: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

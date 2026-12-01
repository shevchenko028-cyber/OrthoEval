"""Core v0.6 evaluation planning. Metadata only; never invokes generation."""

import argparse
import json
from pathlib import Path
import random
import re
import sys
from typing import Annotated, Literal

from pydantic import Field

from .audit import EVALUATION_IDS
from .dataset import _read_json, load_pair, require_evaluation_ready
from .evaluation import Digest, canonical_sha256, prompt_sha256
from .freeze import _digest, verify_frozen
from .llm import GenerationOptions, OllamaProvider, ProviderError
from .metrics import MissingInformationSpec
from .remediate import _write
from .schema import NonEmpty, StrictModel

ANNOTATION_POLICY = {
    "primary": "Clinical author review with AI assistance if used; disclose actual provenance.",
    "independent_review": "Not established; report any independent review separately.",
    "blinding": "Hide model identity and condition labels during initial response review where feasible; reference content may reveal condition.",
    "coverage": "Explicit rubric scores, rationales and flags for each scored response; missing reviews remain missing.",
    "cmir": "B-only exploratory review with exact response and specification hashes.",
    "analysis": "Use frozen endpoint policy; case-level repeat averaging and matched triplet coverage/bounds.",
    "retries": "One planned attempt per task; no selective regeneration or replacement of failed outputs.",
}


class ModelIdentity(StrictModel):
    tag: NonEmpty
    digest: Digest
    server_version: NonEmpty
    details: dict


class Settings(StrictModel):
    repeats: Annotated[int, Field(ge=1, le=30)] = 3
    order_seed: Annotated[int, Field(ge=0, le=2147483647)] = 2026
    options: GenerationOptions = Field(default_factory=lambda: GenerationOptions(num_predict=2048))


def inspect_model(provider: OllamaProvider, tag: str) -> ModelIdentity:
    """Query installed tags and server version only, not /api/chat."""
    before = provider._local_model(tag)
    version = provider._request("/api/version", None, provider.timeout).get("version")
    after = provider._local_model(tag)
    if before["digest"] != after["digest"] or before["details"] != after["details"]:
        raise ProviderError("Model identity changed during metadata inspection")
    if not isinstance(version, str) or not version.strip():
        raise ProviderError("Missing Ollama server version")
    return ModelIdentity(tag=tag, digest=before["digest"],
                         server_version=version, details=before["details"])


def build_plan(dataset: Path, expected_manifest_sha256: str,
               models: list[ModelIdentity], settings: Settings) -> dict:
    """Build a complete balanced plan from a pinned, verified frozen dataset."""
    if not re.fullmatch(r"[a-f0-9]{64}", expected_manifest_sha256):
        raise ValueError("Expected pinned dataset manifest SHA-256")
    manifest = verify_frozen(dataset, expected_manifest_sha256)
    if not models or len({m.tag for m in models}) != len(models):
        raise ValueError("Nonempty unique model tags required")
    if len({m.digest for m in models}) != len(models):
        raise ValueError("Duplicate model digests are not distinct models")
    if len({m.server_version for m in models}) != 1:
        raise ValueError("Expected a single Ollama server version")
    if any(not re.fullmatch(r"[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+", m.tag)
           or "cloud" in m.tag.lower() or m.details.get("format") != "gguf"
           for m in models):
        raise ValueError("Expected explicit local GGUF model identities")
    models = sorted(models, key=lambda m: m.tag)
    tasks = []
    rows = {r["case_id"]: r for r in manifest["frozen_audit"]["cases"]}
    for cid in EVALUATION_IDS:
        case, ref = load_pair(dataset / "data" / f"{cid}.json",
                              dataset / "docs" / f"{cid}_reference.json")
        require_evaluation_ready(case)
        spec = MissingInformationSpec.model_validate(
            _read_json(dataset / "docs" / f"{cid}_cmir.json"))
        row = rows[cid]
        if (canonical_sha256(case) != row["case_sha256"]
                or canonical_sha256(ref) != row["reference_sha256"]
                or canonical_sha256(spec) != row["cmir_sha256"]):
            raise ValueError("Dataset changed during planning")
        for model in models:
            for repeat in range(settings.repeats):
                options = GenerationOptions.model_validate(dict(
                    settings.options.model_dump(), seed=settings.options.seed + repeat))
                for scenario in sorted(case.variants, key=lambda s: s.condition):
                    prompt = prompt_sha256(scenario)
                    if prompt != row["prompt_sha256"][scenario.condition]:
                        raise ValueError("Prompt digest mismatch")
                    tasks.append({
                        "case_id": cid,
                        "scenario_id": scenario.scenario_id,
                        "condition": scenario.condition,
                        "model_tag": model.tag,
                        "model_id": f"ollama:{model.tag}@{model.digest}",
                        "repeat_index": repeat,
                        "options": options.model_dump(mode="json"),
                        "prompt_sha256": prompt,
                        "case_sha256": row["case_sha256"],
                        "reference_sha256": row["reference_sha256"],
                        "cmir_sha256": row["cmir_sha256"] if scenario.condition == "B" else None,
                    })
    random.Random(settings.order_seed).shuffle(tasks)
    body = {
        "schema_version": "0.6",
        "purpose": "evaluation_plan_proposal",
        "inference_authorized": False,
        "dataset_manifest_sha256": expected_manifest_sha256,
        "endpoint_policy_sha256": manifest["frozen_file_sha256"]["endpoint_policy.json"],
        "models": [m.model_dump(mode="json") for m in models],
        "settings": settings.model_dump(mode="json"),
        "python_version": sys.version.split()[0],
        "annotation_policy": ANNOTATION_POLICY,
        "tasks": [dict(t, attempt_index=i) for i, t in enumerate(tasks)],
    }
    return dict(body, plan_sha256=_digest(body))


def verify_plan(dataset: Path, expected_dataset: str, plan: dict,
                expected_plan: str) -> dict:
    if not re.fullmatch(r"[a-f0-9]{64}", expected_plan):
        raise ValueError("Expected pinned plan SHA-256")
    if plan.get("plan_sha256") != expected_plan:
        raise ValueError("Plan fingerprint mismatch")
    models = [ModelIdentity.model_validate(m) for m in plan["models"]]
    settings = Settings.model_validate(plan["settings"])
    rebuilt = build_plan(dataset, expected_dataset, models, settings)
    if rebuilt != plan or rebuilt["plan_sha256"] != expected_plan:
        raise ValueError("Plan differs from verified deterministic reconstruction")
    return rebuilt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-sha256", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    create.add_argument("--model", action="append", required=True)
    create.add_argument("--repeats", type=int, default=3)
    create.add_argument("--order-seed", type=int, default=2026)
    create.add_argument("--seed", type=int, default=42)
    create.add_argument("--temperature", type=float, default=0.0)
    create.add_argument("--num-ctx", type=int, default=4096)
    create.add_argument("--num-predict", type=int, default=2048)
    create.add_argument("--output", type=Path, required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--plan", type=Path, required=True)
    verify.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if args.output.exists():
                raise ValueError("Output already exists")
            verify_frozen(args.dataset, args.dataset_sha256)
            settings = Settings(repeats=args.repeats, order_seed=args.order_seed,
                                options=GenerationOptions(seed=args.seed,
                                temperature=args.temperature, num_ctx=args.num_ctx,
                                num_predict=args.num_predict))
            provider = OllamaProvider()
            models = [inspect_model(provider, tag) for tag in args.model]
            plan = build_plan(args.dataset, args.dataset_sha256, models, settings)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            _write(args.output, plan)
        else:
            plan = verify_plan(args.dataset, args.dataset_sha256,
                               _read_json(args.plan), args.plan_sha256)
        print(json.dumps({"models": plan["models"], "settings": plan["settings"],
                          "planned_attempts": len(plan["tasks"]),
                          "plan_sha256": plan["plan_sha256"]},
                         ensure_ascii=False, indent=2))
        print("PASS: evaluation plan only; no model inference authorized or performed")
        return 0
    except (OSError, ValueError, KeyError, TypeError, ProviderError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Formal evaluation execution core; public CLI currently preflight-only."""

import argparse
import json
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .audit import EVALUATION_IDS
from .dataset import _read_json, load_pair
from .evaluation import Digest, ModelResponse, canonical_sha256, prompt_sha256
from .evaluation_plan import ModelIdentity, inspect_model, verify_plan
from .llm import GenerationOptions, OllamaProvider, ProviderError
from .runner import export_attempts, now, write_json
from .schema import NonEmpty, StrictModel


class RunAuthorization(StrictModel):
    """Explicit attestation, not a digital signature or independent approval."""

    schema_version: Literal["0.6"]
    purpose: Literal["formal_evaluation_authorization"]
    decision: Literal["authorize"]
    dataset_manifest_sha256: Digest
    plan_sha256: Digest
    authorized_by: NonEmpty
    acknowledged_policy: Literal[True]


def _require_identity(provider: OllamaProvider, expected: ModelIdentity) -> None:
    actual = inspect_model(provider, expected.tag)
    if actual != expected:
        raise ProviderError(f"Installed model or server identity differs from plan: {expected.tag}")


def _prepare(dataset: Path, dataset_sha256: str, plan: dict, plan_sha256: str,
             provider: OllamaProvider):
    verified = verify_plan(dataset, dataset_sha256, plan, plan_sha256)
    models = {m.tag: m for m in
              (ModelIdentity.model_validate(row) for row in verified["models"])}
    for model in models.values():
        _require_identity(provider, model)
    scenarios = {}
    records = {}
    for cid in EVALUATION_IDS:
        case, ref = load_pair(dataset / "data" / f"{cid}.json",
                              dataset / "docs" / f"{cid}_reference.json")
        records[cid] = (canonical_sha256(case), canonical_sha256(ref))
        for scenario in case.variants:
            scenarios[scenario.scenario_id] = scenario
    for task in verified["tasks"]:
        scenario = scenarios[task["scenario_id"]]
        if (records[task["case_id"]] != (task["case_sha256"], task["reference_sha256"])
                or prompt_sha256(scenario) != task["prompt_sha256"]):
            raise ValueError("Dataset changed during execution preparation")
    return verified, models, scenarios


def preflight(dataset: Path, dataset_sha256: str, plan: dict, plan_sha256: str,
              provider: OllamaProvider) -> dict:
    """Verify plan and actual installed model identities without generation."""
    verified, models, _ = _prepare(dataset, dataset_sha256, plan, plan_sha256, provider)
    return {
        "dataset_manifest_sha256": dataset_sha256,
        "plan_sha256": plan_sha256,
        "planned_attempts": len(verified["tasks"]),
        "models": [m.model_dump(mode="json") for m in models.values()],
        "inference_performed": False,
    }


def _check_generation(generation, task: dict, model: ModelIdentity) -> None:
    expected = {
        "provider": "ollama",
        "model_tag": model.tag,
        "model_digest": model.digest,
        "server_version": model.server_version,
        "model_details": model.details,
        "options": task["options"],
        "done_reason": "stop",
    }
    if (generation.model_id != task["model_id"]
            or not isinstance(generation.metadata, dict)
            or any(generation.metadata.get(k) != v for k, v in expected.items())):
        raise ProviderError("Generation receipt identity/options mismatch")


def execute_plan(dataset: Path, dataset_sha256: str, plan: dict, plan_sha256: str,
                 authorization: RunAuthorization, provider: OllamaProvider,
                 output_root: Path) -> Path:
    """Execution API for later authorized orchestration; not exposed by CLI yet.

    One journal directory per plan within output_root. Never automatically retry,
    resume or overwrite a prior run, including an interrupted run.
    """
    if (authorization.dataset_manifest_sha256 != dataset_sha256
            or authorization.plan_sha256 != plan_sha256):
        raise ValueError("Authorization fingerprint mismatch")
    verified, models, scenarios = _prepare(
        dataset, dataset_sha256, plan, plan_sha256, provider)
    output_root.mkdir(parents=True, exist_ok=True)
    folder = output_root / plan_sha256
    folder.mkdir(exist_ok=False)
    path = folder / "manifest.json"
    batch_id = str(uuid4())
    manifest = {
        "schema_version": "0.6", "mode": "evaluation", "batch_id": batch_id,
        "dataset_manifest_sha256": dataset_sha256,
        "plan_sha256": plan_sha256,
        "authorization": authorization.model_dump(mode="json"),
        "settings": verified["settings"],
        "order_seed": verified["settings"]["order_seed"],
        "model_identities": verified["models"],
        "started_at": now(), "status": "running",
        "plan": verified["tasks"], "attempts": {},
    }
    write_json(path, manifest)
    try:
        for task in verified["tasks"]:
            index = task["attempt_index"]
            attempt = {"status": "running", "started_at": now()}
            manifest["attempts"][str(index)] = attempt
            write_json(path, manifest)
            model = models[task["model_tag"]]
            try:
                # Identity failures are fatal; do not proceed on uncertainty.
                _require_identity(provider, model)
                scenario = scenarios[task["scenario_id"]]
                options = GenerationOptions.model_validate(task["options"])
                try:
                    generation = provider.generate(scenario, model.tag, options)
                except ProviderError as exc:
                    attempt.update(status="failed", error_type=type(exc).__name__,
                                   error=str(exc))
                    # Continue after ordinary provider failure only if identity
                    # can still be verified. Do not regenerate this attempt.
                    _require_identity(provider, model)
                    continue
                _require_identity(provider, model)
                _check_generation(generation, task, model)
                response = ModelResponse(
                    schema_version="0.2", response_id=str(uuid4()),
                    run_id=batch_id, scenario_id=scenario.scenario_id,
                    model_id=generation.model_id, repeat_index=task["repeat_index"],
                    prompt_sha256=task["prompt_sha256"], response_text=generation.text,
                )
                receipt = {
                    "schema_version": "0.6", "mode": "evaluation",
                    "batch_id": batch_id, "attempt_index": index,
                    "dataset_manifest_sha256": dataset_sha256,
                    "plan_sha256": plan_sha256, "run_id": batch_id,
                    "response_id": response.response_id,
                    "response_sha256": canonical_sha256(response),
                    "prompt_sha256": response.prompt_sha256,
                    "reference_sha256": task["reference_sha256"],
                    "cmir_sha256": task["cmir_sha256"],
                    "started_at": attempt["started_at"], "finished_at": now(),
                    "generation": generation.metadata,
                }
                attempt.update(status="success", response=response.model_dump(mode="json"),
                               receipt=receipt)
            except BaseException as exc:
                attempt.update(status="interrupted" if isinstance(exc, KeyboardInterrupt)
                               else "error", error_type=type(exc).__name__, error=str(exc))
                raise
            finally:
                attempt["finished_at"] = now()
                write_json(path, manifest)
        manifest["status"] = "completed"
    except BaseException:
        manifest["status"] = "interrupted"
        raise
    finally:
        manifest["finished_at"] = now()
        write_json(path, manifest)
        export_attempts(folder, manifest)
    return folder


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("preflight")
    check.add_argument("--dataset", type=Path, required=True)
    check.add_argument("--dataset-sha256", required=True)
    check.add_argument("--plan", type=Path, required=True)
    check.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    try:
        result = preflight(args.dataset, args.dataset_sha256, _read_json(args.plan),
                           args.plan_sha256, OllamaProvider())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("PASS: preflight only; no model inference performed")
        return 0
    except (OSError, ValueError, KeyError, TypeError, ProviderError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

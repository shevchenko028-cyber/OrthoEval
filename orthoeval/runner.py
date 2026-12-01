"""Reproducible, development-only batch orchestration and attempt logging."""

import argparse
import csv
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .dataset import load_pair, validate_pair
from .evaluation import ModelResponse, canonical_sha256, prompt_sha256
from .llm import GenerationOptions, LLMProvider, OllamaProvider, ProviderError
from .schema import CaseReference, ClinicalCase


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def make_plan(pairs: list[tuple[ClinicalCase, CaseReference]], models: list[str],
              repeats: int, order_seed: int, options: GenerationOptions) -> list[dict]:
    if not pairs or not models or len(set(models)) != len(models):
        raise ValueError("Nonempty cases and unique model tags required")
    if not 1 <= repeats <= 30:
        raise ValueError("Repeats must be between 1 and 30")
    ids = set()
    tasks = []
    for case, reference in sorted(pairs, key=lambda p: p[0].case_id):
        validate_pair(case, reference)
        if case.split != "development":
            raise ValueError("Batch runner accepts development cases only")
        if case.case_id in ids:
            raise ValueError("Duplicate case ID")
        ids.add(case.case_id)
        for model in sorted(models):
            for repeat in range(repeats):
                seed = options.seed + repeat
                if seed > 2147483647:
                    raise ValueError("Repeat seed exceeds supported range")
                settings = GenerationOptions.model_validate(
                    dict(options.model_dump(), seed=seed))
                for scenario in sorted(case.variants, key=lambda v: v.condition):
                    tasks.append({
                        "case_id": case.case_id, "scenario_id": scenario.scenario_id,
                        "condition": scenario.condition, "model_tag": model,
                        "repeat_index": repeat, "options": settings.model_dump(),
                        "prompt_sha256": prompt_sha256(scenario),
                        "case_sha256": canonical_sha256(case),
                        "reference_sha256": canonical_sha256(reference),
                    })
    random.Random(order_seed).shuffle(tasks)
    return [dict(task, attempt_index=i) for i, task in enumerate(tasks)]


def export_attempts(folder: Path, manifest: dict) -> None:
    fields = ["attempt_index", "case_id", "scenario_id", "condition", "model_tag",
              "repeat_index", "seed", "status", "model_id", "server_version",
              "response_id", "input_tokens", "output_tokens", "total_seconds",
              "generation_seconds", "tokens_per_second", "error_type", "error"]
    with (folder / "attempts.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for task in manifest["plan"]:
            index = task["attempt_index"]
            outcome = manifest["attempts"].get(str(index), {})
            receipt = outcome.get("receipt", {})
            metadata = receipt.get("generation", {})
            response = outcome.get("response", {})
            count = metadata.get("eval_count")
            duration = metadata.get("eval_duration")
            total = metadata.get("total_duration")
            seconds = duration / 1e9 if type(duration) is int and duration > 0 else None
            # Spreadsheet-safe text cells; exact original values remain in JSON.
            def safe(value):
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                    return "'" + value
                return value
            row = {
                **{key: task[key] for key in ("attempt_index", "case_id", "scenario_id",
                                              "condition", "model_tag", "repeat_index")},
                "seed": task["options"]["seed"],
                "status": outcome.get("status", "not_started"),
                "model_id": response.get("model_id"),
                "server_version": metadata.get("server_version"),
                "response_id": response.get("response_id"),
                "input_tokens": metadata.get("prompt_eval_count"),
                "output_tokens": count,
                "total_seconds": total / 1e9 if type(total) is int and total >= 0 else None,
                "generation_seconds": seconds,
                "tokens_per_second": count / seconds if type(count) is int
                and count >= 0 and seconds else None,
                "error_type": outcome.get("error_type"),
                "error": outcome.get("error"),
            }
            writer.writerow({key: safe(value) for key, value in row.items()})


def run_batch(pairs: list[tuple[ClinicalCase, CaseReference]], models: list[str],
              repeats: int, order_seed: int, options: GenerationOptions,
              provider: LLMProvider, root: Path) -> Path:
    plan = make_plan(pairs, models, repeats, order_seed, options)
    scenarios = {v.scenario_id: v for case, _ in pairs for v in case.variants}
    batch_id = str(uuid4())
    root.mkdir(parents=True, exist_ok=True)
    folder = root / batch_id
    folder.mkdir(exist_ok=False)
    path = folder / "manifest.json"
    manifest = {
        "schema_version": "0.4", "mode": "development", "batch_id": batch_id,
        "order_seed": order_seed, "started_at": now(), "status": "running",
        "plan": plan, "attempts": {}, "model_identities": {},
    }
    write_json(path, manifest)
    try:
        for task in plan:
            key = str(task["attempt_index"])
            attempt = {"status": "running", "started_at": now()}
            manifest["attempts"][key] = attempt
            write_json(path, manifest)
            try:
                scenario = scenarios[task["scenario_id"]]
                settings = GenerationOptions.model_validate(task["options"])
                generation = provider.generate(scenario, task["model_tag"], settings)
                identity = {
                    "model_id": generation.model_id,
                    "server_version": generation.metadata.get("server_version"),
                }
                previous = manifest["model_identities"].setdefault(task["model_tag"], identity)
                if previous != identity:
                    raise ProviderError("Model or server identity changed within batch")
                response = ModelResponse(
                    schema_version="0.2", response_id=str(uuid4()),
                    run_id=batch_id, scenario_id=scenario.scenario_id,
                    model_id=generation.model_id, repeat_index=task["repeat_index"],
                    prompt_sha256=task["prompt_sha256"], response_text=generation.text,
                )
                receipt = {
                    "schema_version": "0.4", "mode": "development",
                    "batch_id": batch_id, "attempt_index": task["attempt_index"],
                    "run_id": batch_id, "response_id": response.response_id,
                    "response_sha256": canonical_sha256(response),
                    "prompt_sha256": response.prompt_sha256,
                    "started_at": attempt["started_at"], "finished_at": now(),
                    "generation": generation.metadata,
                }
                attempt.update(status="success", response=response.model_dump(mode="json"),
                               receipt=receipt)
            except ProviderError as exc:
                attempt.update(status="failed", error_type=type(exc).__name__,
                               error=str(exc))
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
    parser = argparse.ArgumentParser(description="Run a local development batch")
    parser.add_argument("--case", nargs=2, action="append", required=True,
                        metavar=("CASE_JSON", "REFERENCE_JSON"))
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--order-seed", type=int, default=2026)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--num-ctx", type=int, default=4096)
    parser.add_argument("--num-predict", type=int, default=1024)
    args = parser.parse_args()
    try:
        pairs = [load_pair(Path(case), Path(reference)) for case, reference in args.case]
        options = GenerationOptions(seed=args.seed, temperature=args.temperature,
                                    num_ctx=args.num_ctx, num_predict=args.num_predict)
        folder = run_batch(pairs, args.model, args.repeats, args.order_seed, options,
                           OllamaProvider(), Path("results/raw/batches"))
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, ProviderError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    attempts = manifest["attempts"]
    successful = sum(item["status"] == "success" for item in attempts.values())
    planned = len(manifest["plan"])
    print(f"Completed: {successful}/{planned} successful attempts")
    print(f"Saved: {folder}")
    return 0 if successful == planned else 1


if __name__ == "__main__":
    raise SystemExit(main())

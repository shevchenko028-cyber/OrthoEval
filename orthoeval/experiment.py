"""Explicit authorization and one-shot local evaluation entry point."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import re
import sys

import pydantic

from .annotation import verify_journal
from .dataset import _read_json
from .evaluation_runner import RunAuthorization, execute_plan, preflight
from .freeze import _digest
from .llm import OllamaProvider, ProviderError
from .remediate import _write

ROOT = Path(__file__).resolve().parents[1]
POLICY = (
    "Approve the exact pinned dataset and plan, the frozen endpoint and annotation "
    "policy, one invocation per planned task, no selective retries, and descriptive "
    "analysis with missingness retained. Independent clinical validation is not "
    "established. This is a synthetic-case research experiment, not clinical care."
)


def implementation_identity() -> dict:
    """Record local source and runtime versions, not a verified build signature."""
    package = Path(__file__).resolve().parent
    files = {p.relative_to(package).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(package.rglob("*.py"))}
    return {"source_sha256": files, "python_version": sys.version.split()[0],
            "pydantic_version": pydantic.__version__, "platform": platform.platform(),
            "machine": platform.machine()}


def _locations(root: Path, plan_sha: str):
    if not re.fullmatch(r"[a-f0-9]{64}", plan_sha):
        raise ValueError("Expected lowercase plan SHA-256")
    return (root / "evaluation_authorizations" / f"{plan_sha}.json",
            root / "evaluation_runs")


def authorize(dataset, dataset_sha, plan, plan_sha, provider, root,
              *, authorized_by, acknowledge_policy):
    """Explicit local attestation; metadata only, no chat request."""
    if acknowledge_policy is not True:
        raise ValueError("Explicit policy acknowledgment required")
    record = RunAuthorization(
        schema_version="0.6", purpose="formal_evaluation_authorization",
        decision="authorize", dataset_manifest_sha256=dataset_sha,
        plan_sha256=plan_sha, authorized_by=authorized_by, acknowledged_policy=True,
    )
    path, runs = _locations(root, plan_sha)
    if path.exists() or (runs / plan_sha).exists():
        raise FileExistsError("Authorization or run already exists for this plan")
    checked = preflight(dataset, dataset_sha, plan, plan_sha, provider)
    body = {
        "schema_version": "0.6",
        "purpose": "explicit_local_experiment_attestation",
        "authorization": record.model_dump(mode="json"),
        "policy": POLICY,
        "planned_attempts": checked["planned_attempts"],
        "implementation": implementation_identity(),
    }
    envelope = dict(body, authorization_sha256=_digest(body))
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, envelope)
    return path, envelope


def verify_authorization(envelope, dataset_sha, plan_sha, expected_sha):
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha):
        raise ValueError("Expected lowercase authorization SHA-256")
    body = {k: v for k, v in envelope.items() if k != "authorization_sha256"}
    if (envelope.get("authorization_sha256") != expected_sha
            or _digest(body) != expected_sha):
        raise ValueError("Authorization fingerprint mismatch")
    if (set(body) != {"schema_version", "purpose", "authorization",
                      "policy", "planned_attempts", "implementation"}
            or body["schema_version"] != "0.6"
            or body["purpose"] != "explicit_local_experiment_attestation"
            or body["policy"] != POLICY):
        raise ValueError("Unexpected authorization policy")
    if body["implementation"] != implementation_identity():
        raise ValueError("Implementation or runtime changed since authorization")
    record = RunAuthorization.model_validate(body["authorization"])
    if record.dataset_manifest_sha256 != dataset_sha or record.plan_sha256 != plan_sha:
        raise ValueError("Authorization dataset or plan binding mismatch")
    return record


def run_authorized(dataset, dataset_sha, plan, plan_sha, provider, root,
                   *, authorization_sha):
    path, runs = _locations(root, plan_sha)
    if (runs / plan_sha).exists():
        raise FileExistsError("Run already exists for this plan; no retry or resume")
    envelope = _read_json(path)
    record = verify_authorization(envelope, dataset_sha, plan_sha, authorization_sha)
    if envelope["planned_attempts"] != len(plan["tasks"]):
        raise ValueError("Authorization attempt count mismatch")
    folder = execute_plan(dataset, dataset_sha, plan, plan_sha, record, provider, runs)
    journal = _read_json(folder / "manifest.json")
    checked = verify_journal(dataset, dataset_sha, plan, plan_sha, journal)
    statuses = dict(sorted(Counter(r["status"] for r in checked["rows"]).items()))
    body = {"schema_version": "0.6", "purpose": "collection_summary_not_clinical_results",
            "dataset_manifest_sha256": dataset_sha, "plan_sha256": plan_sha,
            "authorization_sha256": authorization_sha,
            "journal_sha256": checked["journal_sha256"],
            "planned_attempts": len(checked["rows"]), "attempt_status_counts": statuses,
            "clinical_reviews": 0}
    summary = dict(body, collection_sha256=_digest(body))
    _write(folder / "collection_summary.json", summary)
    return folder, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-sha256", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    approval = sub.add_parser("authorize")
    approval.add_argument("--authorized-by", required=True)
    approval.add_argument("--acknowledge-policy", action="store_true", required=True)
    run = sub.add_parser("run")
    run.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        plan = _read_json(args.plan)
        provider = OllamaProvider()
        root = ROOT / "results" / "raw"
        inputs = (args.dataset, args.dataset_sha256, plan, args.plan_sha256, provider, root)
        if args.command == "authorize":
            path, record = authorize(*inputs, authorized_by=args.authorized_by,
                                     acknowledge_policy=args.acknowledge_policy)
            print("Authorization SHA-256:", record["authorization_sha256"])
            print("Planned attempts:", record["planned_attempts"])
            print("Saved:", path)
            print("PASS: explicit authorization recorded; no inference performed")
            return 0
        print("Starting authorized local evaluation. No automatic retries.", flush=True)
        folder, result = run_authorized(*inputs, authorization_sha=args.authorization_sha256)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("Saved:", folder)
        print("Collection closed; clinical evaluation still pending")
        return 0 if result["attempt_status_counts"].get("success", 0) == result["planned_attempts"] else 1
    except KeyboardInterrupt:
        print("INTERRUPTED: preserve the journal; do not rerun the plan")
        return 130
    except (OSError, ValueError, KeyError, TypeError, ProviderError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

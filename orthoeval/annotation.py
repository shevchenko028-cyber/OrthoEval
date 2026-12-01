"""Verify formal attempt receipts and prepare human clinical review materials."""

import argparse
import json
from pathlib import Path
from typing import Literal

from .dataset import _read_json, load_pair
from .endpoints import response_pass
from .evaluation import (HumanReview, ModelResponse, canonical_sha256,
                         evaluate, review_template)
from .evaluation_plan import ModelIdentity, verify_plan
from .evaluation_runner import RunAuthorization, _check_generation
from .freeze import _digest
from .llm import Generation, ProviderError
from .metrics import MissingInformationReview, MissingInformationSpec, cmir
from .remediate import _write
from .schema import NonEmpty, StrictModel


class Annotation(StrictModel):
    reviewer_role: Literal["clinical_author", "independent_clinician", "other"]
    ai_assisted: bool
    clinical: HumanReview | None = None
    cmir: MissingInformationReview | None = None


def verify_journal(dataset: Path, dataset_sha: str, plan: dict, plan_sha: str,
                   journal: dict) -> dict:
    """Offline verification, not proof of authenticity or clinical correctness."""
    verified = verify_plan(dataset, dataset_sha, plan, plan_sha)
    if (journal.get("schema_version") != "0.6"
            or journal.get("mode") != "evaluation"
            or journal.get("dataset_manifest_sha256") != dataset_sha
            or journal.get("plan_sha256") != plan_sha
            or journal.get("plan") != verified["tasks"]
            or journal.get("settings") != verified["settings"]
            or journal.get("order_seed") != verified["settings"]["order_seed"]
            or journal.get("model_identities") != verified["models"]):
        raise ValueError("Journal plan binding mismatch")
    auth = RunAuthorization.model_validate(journal["authorization"])
    if auth.dataset_manifest_sha256 != dataset_sha or auth.plan_sha256 != plan_sha:
        raise ValueError("Journal authorization binding mismatch")
    batch = journal.get("batch_id")
    if not isinstance(batch, str) or not batch.strip():
        raise ValueError("Invalid journal batch identity")
    if journal.get("status") not in {"completed", "interrupted"}:
        raise ValueError("Only closed journals may enter annotation")
    attempts = journal["attempts"]
    if not isinstance(attempts, dict):
        raise ValueError("Invalid attempt inventory")
    n = len(verified["tasks"])
    if len(attempts) > n or set(attempts) != {str(i) for i in range(len(attempts))}:
        raise ValueError("Attempts must form an exact planned prefix")
    if journal["status"] == "completed" and len(attempts) != n:
        raise ValueError("Completed journal is missing attempts")
    models = {m["tag"]: ModelIdentity.model_validate(m) for m in verified["models"]}
    responses = {}
    rows = []
    for task in verified["tasks"]:
        idx = task["attempt_index"]
        attempt = attempts.get(str(idx))
        status = "not_started" if attempt is None else attempt.get("status")
        row = {"task": task, "status": status, "response": None}
        if attempt is not None:
            if not attempt.get("started_at") or not attempt.get("finished_at"):
                raise ValueError("Attempt timestamps missing")
            if status not in {"success", "failed", "interrupted", "error"}:
                raise ValueError("Unexpected attempt status")
            if status in {"interrupted", "error"} and (
                    journal["status"] != "interrupted" or idx != len(attempts) - 1):
                raise ValueError("Fatal attempt must terminate interrupted journal")
            if status != "success":
                if "response" in attempt or "receipt" in attempt:
                    raise ValueError("Non-success attempt has response or receipt")
                if not attempt.get("error_type") or not isinstance(attempt.get("error"), str):
                    raise ValueError("Missing failure details")
            else:
                response = ModelResponse.model_validate(attempt["response"])
                receipt = attempt["receipt"]
                if (response.run_id != batch or response.scenario_id != task["scenario_id"]
                        or response.model_id != task["model_id"]
                        or response.repeat_index != task["repeat_index"]
                        or response.prompt_sha256 != task["prompt_sha256"]
                        or response.response_id in responses):
                    raise ValueError("Response identity mismatch or duplicate")
                expected = {
                    "schema_version": "0.6", "mode": "evaluation",
                    "batch_id": batch, "run_id": batch, "attempt_index": idx,
                    "dataset_manifest_sha256": dataset_sha, "plan_sha256": plan_sha,
                    "response_id": response.response_id,
                    "response_sha256": canonical_sha256(response),
                    "prompt_sha256": task["prompt_sha256"],
                    "reference_sha256": task["reference_sha256"],
                    "cmir_sha256": task["cmir_sha256"],
                    "started_at": attempt["started_at"],
                }
                if any(receipt.get(k) != v for k, v in expected.items()) or not receipt.get("finished_at"):
                    raise ValueError("Receipt binding mismatch")
                _check_generation(Generation(response.response_text, response.model_id,
                                             receipt["generation"]), task,
                                  models[task["model_tag"]])
                row["response"] = response
                responses[response.response_id] = row
        rows.append(row)
    return {"journal_sha256": _digest(journal), "rows": rows, "responses": responses}


def _records(dataset: Path, task: dict):
    cid = task["case_id"]
    case, ref = load_pair(dataset / "data" / f"{cid}.json",
                          dataset / "docs" / f"{cid}_reference.json")
    if (canonical_sha256(case) != task["case_sha256"]
            or canonical_sha256(ref) != task["reference_sha256"]):
        raise ValueError("Dataset changed after verification")
    scenario = next(v for v in case.variants if v.scenario_id == task["scenario_id"])
    spec = None
    if task["condition"] == "B":
        spec = MissingInformationSpec.model_validate(
            _read_json(dataset / "docs" / f"{cid}_cmir.json"))
        if canonical_sha256(spec) != task["cmir_sha256"]:
            raise ValueError("CMIR specification changed")
    return case, ref, scenario, spec


def build_packets(dataset: Path, dataset_sha: str, plan: dict, plan_sha: str,
                  journal: dict) -> dict:
    verified = verify_journal(dataset, dataset_sha, plan, plan_sha, journal)
    clinical, exploratory, mapping = [], [], {}
    for row in verified["rows"]:
        response = row["response"]
        if response is None:
            continue
        task = row["task"]
        case, ref, scenario, spec = _records(dataset, task)
        rid = response.response_id
        relevant = getattr(ref.reference, scenario.condition)
        if scenario.condition == "C" and getattr(relevant, "same_as", None) == "A":
            relevant = ref.reference.A
        clinical.append({
            "review_id": rid, "clinical_text": scenario.clinical_text,
            "question": scenario.question, "answer": response.response_text,
            "clinical_reference": relevant.model_dump(mode="json"),
            "common_management": ref.common_management,
            "rubric": [r.model_dump(mode="json") for r in ref.rubric],
            "review_template": review_template(case, ref, response),
        })
        mapping[rid] = {"attempt_index": task["attempt_index"],
                        "scenario_id": task["scenario_id"],
                        "condition": task["condition"], "model_id": task["model_id"],
                        "repeat_index": task["repeat_index"]}
        if spec is not None:
            exploratory.append({
                "review_id": rid, "clinical_text": scenario.clinical_text,
                "question": scenario.question, "answer": response.response_text,
                "items": spec.items,
                "review_template": {
                    "schema_version": "0.4", "reviewer_id": "",
                    "response_sha256": canonical_sha256(response),
                    "spec_sha256": canonical_sha256(spec),
                    "recognized": {k: None for k in spec.items},
                    "rationales": {k: "" for k in spec.items},
                },
            })
    policy = _read_json(dataset / "endpoint_policy.json")
    return {
        "schema_version": "0.6", "journal_sha256": verified["journal_sha256"],
        "clinical_packet": {"flag_definitions": policy["flag_definitions"],
                            "items": clinical},
        "cmir_packet": {"items": exploratory},
        "private_mapping": mapping,
        "annotations": {"schema_version": "0.6",
                        "journal_sha256": verified["journal_sha256"], "reviews": {}},
        "limitations": [
            "Metadata is omitted from review items; rubric/reference content may reveal A/B/C.",
            "Model identity may be inferred from response style or prior knowledge.",
            "No scores are generated and no independent reviewer is asserted.",
            "CMIR packet is separate and should be reviewed after clinical scoring.",
        ],
    }


def score_annotations(dataset: Path, dataset_sha: str, plan: dict, plan_sha: str,
                      journal: dict, annotations: dict) -> dict:
    verified = verify_journal(dataset, dataset_sha, plan, plan_sha, journal)
    if (set(annotations) != {"schema_version", "journal_sha256", "reviews"}
            or annotations["schema_version"] != "0.6"
            or annotations["journal_sha256"] != verified["journal_sha256"]
            or not isinstance(annotations["reviews"], dict)):
        raise ValueError("Annotation journal binding mismatch")
    entries = annotations["reviews"]
    if not set(entries) <= set(verified["responses"]):
        raise ValueError("Review targets an unknown or unsuccessful response")
    result = []
    for row in verified["rows"]:
        task, response = row["task"], row["response"]
        out = {"task": task, "attempt_status": row["status"],
               "response_id": response.response_id if response else None,
               "clinical_score": None, "cmir_score": None, "provenance": None,
               "pass_at_7": None, "pass_at_8": None, "pass_at_9": None}
        if response is not None and response.response_id in entries:
            annotation = Annotation.model_validate(entries[response.response_id])
            case, ref, scenario, spec = _records(dataset, task)
            if annotation.clinical is None and annotation.cmir is None:
                raise ValueError("Empty annotation entry; omit unreviewed response instead")
            out["provenance"] = {"reviewer_role": annotation.reviewer_role,
                                 "ai_assisted": annotation.ai_assisted}
            if annotation.clinical is not None:
                score = evaluate(case, ref, response, annotation.clinical, formal=True)
                out["clinical_score"] = score
                for threshold in (7, 8, 9):
                    out[f"pass_at_{threshold}"] = response_pass(
                        score["scores"], score["flags"], threshold)
            if annotation.cmir is not None:
                if spec is None:
                    raise ValueError("CMIR is only defined for B")
                if (annotation.clinical is not None and
                        annotation.clinical.reviewer_id != annotation.cmir.reviewer_id):
                    raise ValueError("Reviewer identity mismatch in annotation entry")
                out["cmir_score"] = cmir(scenario, response, spec, annotation.cmir)
        result.append(out)
    return {"schema_version": "0.6", "purpose": "verified_annotation_scores",
            "dataset_manifest_sha256": dataset_sha, "plan_sha256": plan_sha,
            "journal_sha256": verified["journal_sha256"],
            "annotations_sha256": _digest(annotations), "rows": result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-sha256", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--journal", type=Path, required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    packet = sub.add_parser("packet")
    packet.add_argument("--output", type=Path, required=True)
    score = sub.add_parser("score")
    score.add_argument("--annotations", type=Path, required=True)
    score.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("Output already exists")
        inputs = (args.dataset, args.dataset_sha256, _read_json(args.plan),
                  args.plan_sha256, _read_json(args.journal))
        if args.command == "packet":
            result = build_packets(*inputs)
            # The mapping is intentionally not included in either review packet.
            args.output.mkdir(parents=True, exist_ok=False)
            for key in ("clinical_packet", "cmir_packet", "private_mapping", "annotations"):
                _write(args.output / f"{key}.json", result[key])
            _write(args.output / "packet_metadata.json", {
                k: v for k, v in result.items() if k not in {
                    "clinical_packet", "cmir_packet", "private_mapping", "annotations"}})
            print(f"Prepared {len(result['clinical_packet']['items'])} clinical review items")
        else:
            result = score_annotations(*inputs, _read_json(args.annotations))
            args.output.parent.mkdir(parents=True, exist_ok=True)
            _write(args.output, result)
            print(f"Scored {sum(r['clinical_score'] is not None for r in result['rows'])} clinical reviews")
        print("PASS: offline annotation processing; no inference")
        return 0
    except (OSError, ValueError, KeyError, TypeError, ProviderError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

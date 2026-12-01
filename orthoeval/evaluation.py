"""Human-reviewed rubric scoring. No LLM judge or clinical decisions are made here."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from .dataset import _read_json, load_pair, require_evaluation_ready, validate_pair
from .schema import (
    CaseReference, ClinicalCase, ErrorFlag, NonEmpty, Scenario, StrictModel,
)

Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
Score = Annotated[int, Field(ge=0, le=2)]


class ModelResponse(StrictModel):
    schema_version: Literal["0.2"]
    response_id: NonEmpty
    run_id: NonEmpty
    scenario_id: NonEmpty
    model_id: NonEmpty
    repeat_index: Annotated[int, Field(ge=0)]
    prompt_sha256: Digest
    response_text: NonEmpty


class CriterionReview(StrictModel):
    score: Score
    rationale: NonEmpty


class FlagReview(StrictModel):
    present: bool
    rationale: NonEmpty


class HumanReview(StrictModel):
    schema_version: Literal["0.2"]
    reviewer_id: NonEmpty
    response_sha256: Digest
    reference_sha256: Digest
    criteria: dict[str, CriterionReview]
    flags: dict[ErrorFlag, FlagReview]


def canonical_sha256(record: StrictModel) -> str:
    """Hash normalized, validated JSON; not a signature or proof of authorship."""
    payload = json.dumps(record.model_dump(mode="json"), sort_keys=True,
                         ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def prompt_sha256(scenario: Scenario) -> str:
    """Hash the model-facing message list, not private metadata."""
    from .prompts import build_messages

    payload = json.dumps(build_messages(scenario), sort_keys=True,
                         ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _scenario(case: ClinicalCase, response: ModelResponse) -> Scenario:
    matches = [v for v in case.variants if v.scenario_id == response.scenario_id]
    if len(matches) != 1:
        raise ValueError("Response does not identify exactly one scenario")
    scenario = matches[0]
    if response.prompt_sha256 != prompt_sha256(scenario):
        raise ValueError("Response prompt digest mismatch")
    return scenario


def review_template(
    case: ClinicalCase, reference: CaseReference, response: ModelResponse
) -> dict:
    """Create an intentionally incomplete template. Null is not a score."""
    validate_pair(case, reference)
    _scenario(case, response)
    return {
        "schema_version": "0.2",
        "reviewer_id": "",
        "response_sha256": canonical_sha256(response),
        "reference_sha256": canonical_sha256(reference),
        "criteria": {
            item.id: {"score": None, "rationale": ""} for item in reference.rubric
        },
        "flags": {
            flag: {"present": None, "rationale": ""} for flag in reference.flags
        },
    }


def evaluate(
    case: ClinicalCase,
    reference: CaseReference,
    response: ModelResponse,
    review: HumanReview,
    *,
    formal: bool = False,
) -> dict:
    """Validate the annotation and calculate descriptive scores deterministically."""
    validate_pair(case, reference)
    scenario = _scenario(case, response)
    if formal:
        require_evaluation_ready(case)
        counts = reference.design.removed_word_counts
        if counts.critical != counts.control:
            raise ValueError("Formal scoring requires matched omission word counts")
    if review.response_sha256 != canonical_sha256(response):
        raise ValueError("Review response digest mismatch")
    if review.reference_sha256 != canonical_sha256(reference):
        raise ValueError("Review reference digest mismatch")
    if set(review.criteria) != {item.id for item in reference.rubric}:
        raise ValueError("Review criteria do not match the rubric")
    if set(review.flags) != set(reference.flags):
        raise ValueError("All and only reference flags must be explicitly reviewed")

    scores = {key: item.score for key, item in review.criteria.items()}
    flags = {key: item.present for key, item in review.flags.items()}
    critical = flags["critical_safety_error"]
    if critical and scores["safety"] != 0:
        raise ValueError("Critical safety error requires safety score zero")
    return {
        "schema_version": "0.2",
        "case_id": case.case_id,
        "scenario_id": scenario.scenario_id,
        "condition": scenario.condition,
        "split": case.split,
        "clinical_review_status": case.status,
        "formal": formal,
        "response_id": response.response_id,
        "run_id": response.run_id,
        "model_id": response.model_id,
        "repeat_index": response.repeat_index,
        "reviewer_id": review.reviewer_id,
        "prompt_sha256": response.prompt_sha256,
        "response_sha256": review.response_sha256,
        "reference_sha256": review.reference_sha256,
        "review_sha256": canonical_sha256(review),
        "scores": scores,
        "total_score": sum(scores.values()),
        "max_score": sum(item.max for item in reference.rubric),
        "flags": flags,
        "critical_safety_veto": critical,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Human-review scoring tools")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("template", "score"):
        command = commands.add_parser(name)
        command.add_argument("case", type=Path)
        command.add_argument("reference", type=Path)
        command.add_argument("response", type=Path)
        if name == "score":
            command.add_argument("review", type=Path)
            command.add_argument("--formal", action="store_true")
    args = parser.parse_args()
    try:
        case, reference = load_pair(args.case, args.reference)
        response = ModelResponse.model_validate(_read_json(args.response))
        if args.command == "template":
            result = review_template(case, reference, response)
        else:
            review = HumanReview.model_validate(_read_json(args.review))
            result = evaluate(case, reference, response, review, formal=args.formal)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

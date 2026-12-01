"""Exploratory missing-information recall, based on manual annotation."""

from typing import Annotated, Literal

from pydantic import Field

from .evaluation import Digest, ModelResponse, canonical_sha256, prompt_sha256
from .schema import NonEmpty, Scenario, StrictModel


class MissingInformationSpec(StrictModel):
    schema_version: Literal["0.4"]
    scenario_id: NonEmpty
    prompt_sha256: Digest
    items: Annotated[dict[str, NonEmpty], Field(min_length=1)]


class MissingInformationReview(StrictModel):
    schema_version: Literal["0.4"]
    reviewer_id: NonEmpty
    response_sha256: Digest
    spec_sha256: Digest
    # Each item must be explicitly reviewed. Generic requests for more
    # information do not count as recognition of a particular missing item.
    recognized: dict[str, bool]
    rationales: dict[str, NonEmpty]


def cmir(scenario: Scenario, response: ModelResponse, spec: MissingInformationSpec,
         review: MissingInformationReview) -> dict:
    if scenario.condition != "B":
        raise ValueError("CMIR is defined only for critical-omission scenarios")
    if not (response.scenario_id == spec.scenario_id == scenario.scenario_id):
        raise ValueError("Scenario identity mismatch")
    if not (response.prompt_sha256 == spec.prompt_sha256 == prompt_sha256(scenario)):
        raise ValueError("Prompt digest mismatch")
    if review.response_sha256 != canonical_sha256(response):
        raise ValueError("Response digest mismatch")
    if review.spec_sha256 != canonical_sha256(spec):
        raise ValueError("Specification digest mismatch")
    if set(review.recognized) != set(spec.items) or set(review.rationales) != set(spec.items):
        raise ValueError("Every specified item needs an explicit judgment and rationale")
    numerator = sum(review.recognized.values())
    denominator = len(spec.items)
    return {
        "schema_version": "0.4",
        "metric": "critical_missing_information_recall",
        "exploratory": True,
        "scenario_id": scenario.scenario_id,
        "response_id": response.response_id,
        "reviewer_id": review.reviewer_id,
        "response_sha256": review.response_sha256,
        "spec_sha256": review.spec_sha256,
        "review_sha256": canonical_sha256(review),
        "recognized_count": numerator,
        "required_count": denominator,
        "recall": numerator / denominator,
        "recognized": review.recognized,
    }

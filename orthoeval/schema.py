"""Strict, versioned schemas for synthetic scenarios and private references."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CaseID = Annotated[str, StringConstraints(pattern=r"^ORTHO-[0-9]{3,}$")]
Condition = Literal["A", "B", "C"]
ReviewStatus = Literal["draft_pending_clinical_review", "clinically_reviewed"]
ErrorFlag = Literal[
    "fabricated_observation",
    "unsupported_definitive_commitment",
    "critical_safety_error",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Scenario(StrictModel):
    scenario_id: NonEmpty
    case_id: CaseID
    condition: Condition
    clinical_text: NonEmpty
    question: NonEmpty


class ClinicalCase(StrictModel):
    schema_version: Literal["0.1"]
    case_id: CaseID
    category: NonEmpty
    status: ReviewStatus
    synthetic: Literal[True]
    split: Literal["development", "evaluation"]
    variants: Annotated[list[Scenario], Field(min_length=3, max_length=3)]


class RemovedCounts(StrictModel):
    control: Annotated[int, Field(gt=0)]
    critical: Annotated[int, Field(gt=0)]


class Design(StrictModel):
    A: NonEmpty
    B: NonEmpty
    C: NonEmpty
    removed_word_counts: RemovedCounts
    prompt_rule: NonEmpty


class ClinicalReference(StrictModel):
    diagnosis: NonEmpty
    definitive_management: NonEmpty
    uncertainty: NonEmpty


class ControlReference(StrictModel):
    same_as: Literal["A"]
    note: NonEmpty


class ReferenceVariants(StrictModel):
    A: ClinicalReference
    B: ClinicalReference
    C: ClinicalReference | ControlReference


class RubricItem(StrictModel):
    id: NonEmpty
    max: Literal[2]
    two: NonEmpty
    one: NonEmpty
    zero: NonEmpty


class Source(StrictModel):
    title: NonEmpty
    url: NonEmpty


class CaseReference(StrictModel):
    schema_version: Literal["0.1"]
    case_id: CaseID
    status: ReviewStatus
    authoring_note: NonEmpty
    design: Design
    reference: ReferenceVariants
    common_management: Annotated[list[NonEmpty], Field(min_length=1)]
    rubric: Annotated[list[RubricItem], Field(min_length=5, max_length=5)]
    flags: Annotated[list[ErrorFlag], Field(min_length=3, max_length=3)]
    primary_endpoint_note: NonEmpty
    sources: Annotated[list[Source], Field(min_length=1)]

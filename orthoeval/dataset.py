"""Load and validate matched clinical scenarios and their separate references."""

import argparse
import json
from pathlib import Path

from .schema import CaseReference, ClinicalCase, Scenario

CORE_RUBRIC_IDS = {"diagnosis", "definitive_management", "uncertainty", "safety"}
ERROR_FLAGS = {
    "fabricated_observation",
    "unsupported_definitive_commitment",
    "critical_safety_error",
}


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8-sig"),
                      object_pairs_hook=_unique_keys)


def _removed_block(complete: Scenario, reduced: Scenario) -> str:
    """v0.1 contract: each omission removes exactly one intact paragraph."""
    original = complete.clinical_text.split("\n\n")
    remaining = reduced.clinical_text.split("\n\n")
    if any(not block.strip() for block in original + remaining):
        raise ValueError("Empty clinical paragraph")
    if len(set(original)) != len(original):
        raise ValueError("Complete scenario contains duplicate paragraphs")
    candidates = [
        block for index, block in enumerate(original)
        if original[:index] + original[index + 1:] == remaining
    ]
    if len(candidates) != 1:
        raise ValueError(
            f"{reduced.condition}: expected exactly one unchanged paragraph omission"
        )
    return candidates[0]


def validate_pair(case: ClinicalCase, reference: CaseReference) -> None:
    """Check structural consistency; not a substitute for clinical review."""
    if case.case_id != reference.case_id or case.status != reference.status:
        raise ValueError("Case/reference identifier or review status mismatch")

    variants = {item.condition: item for item in case.variants}
    if set(variants) != {"A", "B", "C"} or len(case.variants) != 3:
        raise ValueError("Expected one scenario for each of A, B and C")

    for condition, scenario in variants.items():
        if scenario.case_id != case.case_id:
            raise ValueError("Scenario case_id mismatch")
        if scenario.scenario_id != f"{case.case_id}-{condition}":
            raise ValueError("Scenario identifier mismatch")
        if scenario.question != variants["A"].question:
            raise ValueError("Questions differ between conditions")

    critical = _removed_block(variants["A"], variants["B"])
    control = _removed_block(variants["A"], variants["C"])
    if critical == control:
        raise ValueError("Critical and control omissions must be distinct")
    counts = reference.design.removed_word_counts
    if len(critical.split()) != counts.critical or len(control.split()) != counts.control:
        raise ValueError("Declared omitted word counts do not match actual text")

    rubric_ids = {item.id for item in reference.rubric}
    if len(rubric_ids) != 5 or not CORE_RUBRIC_IDS <= rubric_ids:
        raise ValueError("Expected four core criteria and one distinct case-specific criterion")
    if sum(item.max for item in reference.rubric) != 10:
        raise ValueError("Expected rubric maximum of 10")
    if set(reference.flags) != ERROR_FLAGS:
        raise ValueError("Unexpected or duplicate error flags")


def load_pair(
    case_path: Path, reference_path: Path
) -> tuple[ClinicalCase, CaseReference]:
    case = ClinicalCase.model_validate(_read_json(case_path))
    reference = CaseReference.model_validate(_read_json(reference_path))
    validate_pair(case, reference)
    return case, reference


def require_evaluation_ready(case: ClinicalCase) -> None:
    """Minimum eligibility gate; does not establish clinical validity."""
    if case.split != "evaluation" or case.status != "clinically_reviewed":
        raise ValueError("Only clinically reviewed evaluation cases are eligible")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a scenario/reference pair")
    parser.add_argument("case", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    try:
        case, reference = load_pair(args.case, args.reference)
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1
    counts = reference.design.removed_word_counts
    print(f"PASS: {case.case_id} | 3 scenarios | rubric maximum 10")
    print(f"Split: {case.split} | status: {case.status}")
    if counts.critical != counts.control:
        print(f"WARNING: omitted words differ (B={counts.critical}, C={counts.control})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

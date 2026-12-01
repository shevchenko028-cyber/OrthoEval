"""Pre-freeze structural and omission-position audit; never invokes a model."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .dataset import _read_json, _removed_block, load_pair
from .evaluation import canonical_sha256, prompt_sha256
from .metrics import MissingInformationSpec

EVALUATION_IDS = tuple(f"ORTHO-{n:03d}" for n in range(3, 23))
DEVELOPMENT_IDS = ("ORTHO-001", "ORTHO-002")
CONTROL_THEMES = {
    "vision": r"\b(?:myopia|glasses|spectacle|spectacles|corrective lenses)\b",
    "skin_mark": r"\b(?:birthmark|freckle)\b",
    "old_scar": r"\b(?:scar|scars)\b",
}


def control_themes(text: str) -> list[str]:
    """Lexical screen only; not a judgment of clinical relevance."""
    return [name for name, pattern in CONTROL_THEMES.items()
            if re.search(pattern, text, flags=re.IGNORECASE)]


def summarize(rows: list[dict]) -> dict:
    positions = {
        condition: dict(sorted(Counter(
            str(row[condition]["position"]) for row in rows
        ).items(), key=lambda item: int(item[0])))
        for condition in ("B", "C")
    }
    final = {condition: sum(
        row[condition]["position"] == row["paragraph_count"] for row in rows
    ) for condition in ("B", "C")}
    themes = Counter(theme for row in rows for theme in row["control_themes"])
    warnings = []
    if rows and (final["B"] == len(rows) and final["C"] == 0
                 or final["C"] == len(rows) and final["B"] == 0):
        warnings.append("Perfect final-paragraph confounding between B and C")
    if rows and (set(positions["B"]).isdisjoint(positions["C"])):
        warnings.append("Disjoint absolute omission positions")
    if rows and all(row["control_themes"] for row in rows):
        warnings.append("All controls match the screened recurring themes")
    return {
        "evaluation_cases": len(rows),
        "scenarios": len(rows) * 3,
        "matched_word_counts": sum(row["B"]["words"] == row["C"]["words"]
                                   for row in rows),
        "omission_positions": positions,
        "final_paragraph_omissions": final,
        "control_theme_counts": dict(sorted(themes.items())),
        "controls_matching_any_screened_theme": sum(
            bool(row["control_themes"]) for row in rows),
        "warnings": warnings,
    }


def audit(root: Path) -> dict:
    """Validate the fixed inventory and CMIR prompt binding, then describe cues."""
    expected = set(EVALUATION_IDS + DEVELOPMENT_IDS)
    found = {p.stem for p in (root / "data").glob("ORTHO-*.json")}
    if found != expected:
        raise ValueError(f"Inventory mismatch: missing={sorted(expected-found)} "
                         f"unexpected={sorted(found-expected)}")
    rows = []
    questions = set()
    for case_id in DEVELOPMENT_IDS + EVALUATION_IDS:
        case, reference = load_pair(root / "data" / f"{case_id}.json",
                                    root / "docs" / f"{case_id}_reference.json")
        if case.case_id != case_id:
            raise ValueError(f"{case_id}: filename and record ID differ")
        split = "development" if case_id in DEVELOPMENT_IDS else "evaluation"
        if case.split != split:
            raise ValueError(f"{case_id}: unexpected split")
        if split == "development":
            continue
        variants = {v.condition: v for v in case.variants}
        complete = variants["A"]
        questions.add(complete.question)
        paragraphs = complete.clinical_text.split("\n\n")
        spec = MissingInformationSpec.model_validate(
            _read_json(root / "docs" / f"{case_id}_cmir.json"))
        if (spec.scenario_id != variants["B"].scenario_id
                or spec.prompt_sha256 != prompt_sha256(variants["B"])):
            raise ValueError(f"{case_id}: CMIR prompt binding mismatch")
        row = {
            "case_id": case_id,
            "status": case.status,
            "paragraph_count": len(paragraphs),
            "case_sha256": canonical_sha256(case),
            "reference_sha256": canonical_sha256(reference),
            "cmir_sha256": canonical_sha256(spec),
            "prompt_sha256": {c: prompt_sha256(v) for c, v in variants.items()},
            "cmir_items": len(spec.items),
        }
        for condition in ("B", "C"):
            removed = _removed_block(complete, variants[condition])
            row[condition] = {
                "position": paragraphs.index(removed) + 1,
                "words": len(removed.split()),
            }
            if condition == "C":
                row["control_themes"] = control_themes(removed)
        rows.append(row)
    if len(questions) != 1:
        raise ValueError("Evaluation questions differ across cases")
    if any(row["B"]["words"] != row["C"]["words"] for row in rows):
        raise ValueError("Evaluation omissions are not word-count matched")
    return {
        "schema_version": "0.5",
        "purpose": "pre_freeze_audit_not_freeze_manifest",
        "summary": summarize(rows),
        "distinct_evaluation_questions": len(questions),
        "development_cases_excluded": list(DEVELOPMENT_IDS),
        "cases": rows,
        "limitations": [
            "Lexical screening does not establish clinical neutrality.",
            "Word counts do not establish tokenizer length equivalence.",
            "Structural validity and hashes do not establish clinical correctness.",
            "This report does not authorize model inference or freeze the dataset.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path,
                        help="Optional new JSON file; existing files are not overwritten")
    args = parser.parse_args()
    try:
        report = audit(args.root)
        if args.output is not None:
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
        print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
        print("PASS: structural audit only; not a freeze or clinical approval")
        return 0
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

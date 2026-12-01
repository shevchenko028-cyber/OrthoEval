"""Build a separate, unfrozen preview of the proposed control remediation."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from .audit import audit, DEVELOPMENT_IDS, EVALUATION_IDS
from .dataset import _read_json, _removed_block, load_pair, validate_pair
from .evaluation import prompt_sha256
from .metrics import MissingInformationSpec
from .schema import CaseReference, ClinicalCase


def _write(path: Path, data: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def revise(case: ClinicalCase, reference: CaseReference,
           spec: MissingInformationSpec, proposal: dict):
    """Preserve clinical blocks and criteria; replace/reposition only control."""
    validate_pair(case, reference)
    if case.split != "evaluation" or case.status != "draft_pending_clinical_review":
        raise ValueError("Only draft evaluation cases may be revised")
    variants = {v.condition: v for v in case.variants}
    old_b = variants["B"]
    if spec.scenario_id != old_b.scenario_id or spec.prompt_sha256 != prompt_sha256(old_b):
        raise ValueError("Original CMIR binding mismatch")
    if not isinstance(proposal, dict) or set(proposal) != {"control_text", "control_position"}:
        raise ValueError("Unexpected proposal fields")
    control = proposal["control_text"]
    position = proposal["control_position"]
    if (not isinstance(control, str) or not control.strip()
            or control != control.strip() or "\n" in control):
        raise ValueError("Control must be one nonempty paragraph")
    if position not in {"before_critical", "after_critical"}:
        raise ValueError("Invalid control position")
    critical = _removed_block(variants["A"], old_b)
    old_control = _removed_block(variants["A"], variants["C"])
    clinical = [p for p in variants["A"].clinical_text.split("\n\n")
                if p != old_control]
    if len(control.split()) != len(critical.split()):
        raise ValueError("Control word count mismatch")
    if control in clinical or control == old_control:
        raise ValueError("Control must be distinct from existing paragraphs")
    idx = clinical.index(critical) + int(position == "after_critical")
    blocks = clinical[:idx] + [control] + clinical[idx:]
    data = case.model_dump(mode="json")
    for v in data["variants"]:
        omitted = {"A": None, "B": critical, "C": control}[v["condition"]]
        v["clinical_text"] = "\n\n".join(p for p in blocks if p != omitted)
    new_case = ClinicalCase.model_validate(data)
    new_variants = {v.condition: v for v in new_case.variants}
    if new_variants["C"] != variants["C"]:
        raise ValueError("Clinical-only scenario changed")
    rd = reference.model_dump(mode="json")
    rd["authoring_note"] += (
        " Pre-freeze preview: earlier incidental-control details in this "
        "authoring note refer to the superseded source version. The replacement "
        "control is synthetic and pending clinical neutrality review."
    )
    rd["design"]["A"] = "All clinical blocks retained in original order, with replacement incidental control"
    rd["design"]["B"] = "Omit the same clinically relevant paragraph as in the source draft"
    rd["design"]["C"] = "Omit the replacement incidental paragraph only"
    new_reference = CaseReference.model_validate(rd)
    validate_pair(new_case, new_reference)
    sd = spec.model_dump(mode="json")
    sd["prompt_sha256"] = prompt_sha256(new_variants["B"])
    new_spec = MissingInformationSpec.model_validate(sd)
    return new_case, new_reference, new_spec


def preview(root: Path, output: Path, proposal_path: Path) -> dict:
    """Stage an auditable candidate tree without modifying repository files."""
    if output.exists():
        raise ValueError("Output already exists; choose a new directory")
    before = audit(root)
    proposal = _read_json(proposal_path)
    if (not isinstance(proposal, dict)
            or set(proposal) != {"schema_version", "purpose", "cases"}
            or proposal["schema_version"] != "0.5"
            or proposal["purpose"] != "draft_control_remediation"
            or not isinstance(proposal["cases"], dict)
            or set(proposal["cases"]) != set(EVALUATION_IDS)):
        raise ValueError("Unexpected proposal inventory")
    positions = [p.get("control_position") for p in proposal["cases"].values()
                 if isinstance(p, dict)]
    if positions.count("before_critical") != 10 or positions.count("after_critical") != 10:
        raise ValueError("Expected ten cases per relative order")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ortho-preview-", dir=output.parent) as temp:
        stage = Path(temp) / "candidate"
        (stage / "data").mkdir(parents=True)
        (stage / "docs").mkdir()
        for case_id in DEVELOPMENT_IDS:
            for path in (f"data/{case_id}.json", f"docs/{case_id}_reference.json"):
                shutil.copyfile(root / path, stage / path)
        for case_id in EVALUATION_IDS:
            case_path = f"data/{case_id}.json"
            ref_path = f"docs/{case_id}_reference.json"
            spec_path = f"docs/{case_id}_cmir.json"
            case, reference = load_pair(root / case_path, root / ref_path)
            spec = MissingInformationSpec.model_validate(_read_json(root / spec_path))
            revised = revise(case, reference, spec, proposal["cases"][case_id])
            for path, record in zip((case_path, ref_path, spec_path), revised):
                _write(stage / path, record.model_dump(mode="json"))
        after = audit(stage)
        order = {
            "B_before_C": sum(r["B"]["position"] < r["C"]["position"]
                              for r in after["cases"]),
            "C_before_B": sum(r["C"]["position"] < r["B"]["position"]
                              for r in after["cases"]),
        }
        if order != {"B_before_C": 10, "C_before_B": 10}:
            raise ValueError("Staged relative order not balanced")
        if after["summary"]["final_paragraph_omissions"] != {"B": 10, "C": 10}:
            raise ValueError("Staged final position not balanced")
        report = {
            "purpose": "draft_remediation_preview_not_freeze",
            "relative_order": order,
            "before": before,
            "after": after,
            "limitations": [
                "No clinical approval or inference authorization.",
                "Residual absolute-position imbalance because one case has four paragraphs.",
                "Administrative and benign medical control styles may still be cues.",
                "Word counts are matched, not tokenizer lengths.",
                "CMIR items and clinical scoring rules still require review.",
            ],
        }
        _write(stage / "remediation_report.json", report)
        if output.exists():
            raise ValueError("Output appeared during preparation")
        stage.rename(output)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--proposal", type=Path)
    args = parser.parse_args()
    try:
        report = preview(args.root, args.output, args.proposal or
                         args.root / "docs" / "CONTROL_REMEDIATION_DRAFT.json")
        print(json.dumps({"relative_order": report["relative_order"],
                          "before": report["before"]["summary"],
                          "after": report["after"]["summary"]},
                         ensure_ascii=False, indent=2))
        print(f"PASS: staged draft only; saved to {args.output}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

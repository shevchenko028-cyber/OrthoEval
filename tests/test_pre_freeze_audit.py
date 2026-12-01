"""Pre-freeze audit tests; warnings are descriptive, not approval."""

from pathlib import Path

import pytest

from orthoeval.audit import audit, control_themes, summarize

ROOT = Path(__file__).resolve().parents[1]


def test_inventory_and_prompt_binding():
    report = audit(ROOT)
    assert report["summary"]["evaluation_cases"] == 20
    assert report["summary"]["scenarios"] == 60
    assert report["summary"]["matched_word_counts"] == 20
    assert report["distinct_evaluation_questions"] == 1
    assert len(report["development_cases_excluded"]) == 2
    assert report["purpose"] == "pre_freeze_audit_not_freeze_manifest"
    assert all(len(row["cmir_sha256"]) == 64 for row in report["cases"])


def test_missing_inventory_rejected(tmp_path):
    with pytest.raises(ValueError, match="Inventory mismatch"):
        audit(tmp_path)


def test_control_lexical_screen():
    assert set(control_themes("Stable MYOPIA, old scar and a freckle.")) == {
        "vision", "skin_mark", "old_scar"}
    assert control_themes("No matching lexical themes.") == []


def test_position_confounding_warning():
    rows = [
        {"paragraph_count": 5, "B": {"position": 5, "words": 20},
         "C": {"position": 2, "words": 20}, "control_themes": ["old_scar"]},
        {"paragraph_count": 4, "B": {"position": 4, "words": 18},
         "C": {"position": 2, "words": 18}, "control_themes": ["vision"]},
    ]
    summary = summarize(rows)
    assert summary["final_paragraph_omissions"] == {"B": 2, "C": 0}
    assert len(summary["warnings"]) == 3
    rows[1]["B"]["position"], rows[1]["C"]["position"] = 2, 4
    assert summarize(rows)["warnings"] == [
        "All controls match the screened recurring themes"]

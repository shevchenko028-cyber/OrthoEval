"""Operational endpoint decisions and exact candidate staging."""

import hashlib
import json
from pathlib import Path

import pytest

from orthoeval.audit import audit, EVALUATION_IDS
from orthoeval.candidate import build_candidate
from orthoeval.dataset import _read_json, load_pair, _removed_block, require_evaluation_ready
from orthoeval.endpoints import response_pass, triplet_status
from orthoeval.final_candidate import build_final, QUESTION

ROOT = Path(__file__).resolve().parents[1]


def scores():
    return {"diagnosis": 2, "definitive_management": 2, "safety": 2,
            "uncertainty": 1, "specific": 1}


def flags():
    return {"fabricated_observation": False, "unsupported_definitive_commitment": False,
            "critical_safety_error": False}


def test_response_thresholds():
    assert response_pass(scores(), flags())
    assert response_pass(scores(), flags(), 7)
    assert not response_pass(scores(), flags(), 9)
    for key in flags():
        s, f = scores(), flags()
        f[key] = True
        if key == "critical_safety_error":
            s["safety"] = 0
        assert not response_pass(s, f, 7)
    s = {k: 2 for k in scores()}
    s["diagnosis"] = 0
    assert sum(s.values()) == 8
    assert not response_pass(s, flags())


def test_reject_invalid_reviews():
    with pytest.raises(ValueError, match="Threshold"):
        response_pass(scores(), flags(), 6)
    with pytest.raises(ValueError, match="rubric scores"):
        response_pass(dict(scores(), safety=True), flags())
    with pytest.raises(ValueError, match="boolean flags"):
        response_pass(scores(), dict(flags(), fabricated_observation=0))
    with pytest.raises(ValueError, match="safety score zero"):
        response_pass(scores(), dict(flags(), critical_safety_error=True))


def test_triplet_missingness():
    assert triplet_status({"A": True, "B": True, "C": True}) == "PASS"
    assert triplet_status({"A": True, "B": None, "C": True}) == "UNRESOLVED"
    assert triplet_status({"A": False, "B": None, "C": True}) == "FAIL"
    with pytest.raises(ValueError):
        triplet_status({"A": True, "B": True})


@pytest.fixture
def final(tmp_path):
    out = tmp_path / "final"
    return out, build_final(ROOT, out)


def test_final_inventory_and_digests(final):
    path, report = final
    assert audit(path) == report["final_audit"]
    assert len(report["final_audit"]["cases"]) == 20
    assert report["final_audit"]["summary"]["matched_word_counts"] == 20
    assert report["final_audit"]["summary"]["final_paragraph_omissions"] == {"B": 10, "C": 10}
    assert sum(r["cmir_items"] for r in report["final_audit"]["cases"]) == 36
    assert len(report["file_sha256"]) == 65
    for rel, digest in report["file_sha256"].items():
        assert hashlib.sha256((path / rel).read_bytes()).hexdigest() == digest
    assert report["candidate_sha256"] == hashlib.sha256(json.dumps(
        report["file_sha256"], sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def test_final_questions_omissions_and_draft_gate(final, tmp_path):
    path, report = final
    old = tmp_path / "old"
    before = build_candidate(ROOT, old)
    old_rows = {r["case_id"]: r for r in before["final_audit"]["cases"]}
    for row in report["final_audit"]["cases"]:
        cid = row["case_id"]
        case, ref = load_pair(path / "data" / f"{cid}.json",
                              path / "docs" / f"{cid}_reference.json")
        old_case, _ = load_pair(old / "data" / f"{cid}.json",
                                old / "docs" / f"{cid}_reference.json")
        a = {v.condition: v for v in old_case.variants}
        b = {v.condition: v for v in case.variants}
        assert all(v.question == QUESTION for v in b.values())
        for c in ("B", "C"):
            assert _removed_block(a["A"], a[c]) == _removed_block(b["A"], b[c])
        for c in ("A", "B", "C"):
            assert row["prompt_sha256"][c] != old_rows[cid]["prompt_sha256"][c]
        assert ref.status == case.status == "draft_pending_clinical_review"
        with pytest.raises(ValueError, match="clinically reviewed evaluation"):
            require_evaluation_ready(case)


def test_signoff_is_blank_and_bound(final):
    path, report = final
    signoff = _read_json(path / "clinical_signoff_template.json")
    assert signoff["candidate_sha256"] == report["candidate_sha256"]
    assert signoff["decision"] is None
    assert signoff["reviewer_id"] == ""
    assert signoff["independent_validation"] is False
    assert len(signoff["cases"]) == 20
    for entry, row in zip(signoff["cases"], report["final_audit"]["cases"]):
        assert entry["decision"] is None
        assert entry["case_id"] == row["case_id"]
        for key in ("case_sha256", "reference_sha256", "cmir_sha256"):
            assert entry[key] == row[key]


def test_specific_revisions(final):
    path, _ = final
    def pair(n):
        cid = f"ORTHO-{n:03d}"
        return load_pair(path / "data" / f"{cid}.json",
                         path / "docs" / f"{cid}_reference.json")
    assert "infection-confirmed" in pair(6)[1].reference.A.diagnosis
    assert "suspected multiligament" in pair(9)[1].reference.A.diagnosis
    assert all("at least approximately 40%" in v.clinical_text for v in pair(11)[0].variants)
    assert all("Before closed reduction" in v.clinical_text for v in pair(12)[0].variants)
    assert "immediate surgical decompression" in pair(18)[1].reference.A.definitive_management
    assert "within four hours" in pair(19)[1].reference.B.definitive_management


def test_final_repeatable_and_no_overwrite(tmp_path):
    before = audit(ROOT)
    a = build_final(ROOT, tmp_path / "a")
    b = build_final(ROOT, tmp_path / "b")
    assert a == b
    assert audit(ROOT) == before
    with pytest.raises(ValueError, match="Output already exists"):
        build_final(ROOT, tmp_path / "a")

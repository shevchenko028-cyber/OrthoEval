"""Formal analysis regression tests; synthetic fixtures only."""

from copy import deepcopy

import pytest

from orthoeval.annotation import build_packets
from orthoeval.audit import EVALUATION_IDS
from orthoeval.evaluation_analysis import analyze, _summarize_model
from orthoeval.freeze import _digest
from test_annotation import collection, example_review
from test_evaluation_runner import setup_plan


def model_report(report):
    return next(iter(report["models"].values()))


def test_empty_reviews_yield_bounds_not_zero_score(collection):
    packet = build_packets(*collection)
    report = analyze(*collection, packet["annotations"])
    model = model_report(report)
    p = model["threshold_results"]["8"]
    assert p["planned_triplets"] == 20
    assert p["complete_triplets"] == p["known_pass"] == p["known_fail"] == 0
    assert p["unresolved"] == 20
    assert p["complete_triplet_case_weighted"]["mean"] is None
    assert p["complete_triplet_case_weighted"]["cases_observed"] == 0
    assert not p["complete_triplet_case_weighted"]["all_cases_represented"]
    assert p["planned_case_weighted_lower_bound"] == 0
    assert p["planned_case_weighted_upper_bound"] == 1
    assert model["attempt_status_counts"] == {"failed": 1, "success": 59}
    assert all(c["mean_clinical_score_case_weighted"]["mean"] is None
               for c in model["conditions"].values())


def test_full_available_fixture_reviews_and_thresholds(collection):
    packet = build_packets(*collection)
    for item in packet["clinical_packet"]["items"]:
        rid = item["review_id"]
        packet["annotations"]["reviews"][rid] = example_review(packet, rid)
    report = analyze(*collection, packet["annotations"])
    model = model_report(report)
    for t in ("7", "8", "9"):
        p = model["threshold_results"][t]
        assert p["complete_triplets"] == p["known_pass"] == 19
        assert p["unresolved"] == 1 and p["known_fail"] == 0
        assert p["complete_triplet_case_weighted"]["mean"] == 1
        assert p["complete_triplet_case_weighted"]["cases_observed"] == 19
        assert p["planned_case_weighted_lower_bound"] == pytest.approx(.95)
        assert p["planned_case_weighted_upper_bound"] == 1
        assert p["complete_triplet_coverage"] == pytest.approx(.95)
    assert sum(c["clinical_reviews"] for c in model["conditions"].values()) == 59
    assert model["clinical_reviewer_provenance"][0]["reviews"] == 59
    assert model["clinical_reviewer_provenance"][0]["ai_assisted"] is False


def test_incomplete_known_failure_reduces_upper_bound(collection):
    packet = build_packets(*collection)
    rid = packet["clinical_packet"]["items"][0]["review_id"]
    packet["annotations"]["reviews"][rid] = example_review(packet, rid, critical=True)
    model = model_report(analyze(*collection, packet["annotations"]))
    for t in ("7", "8", "9"):
        p = model["threshold_results"][t]
        assert p["known_fail"] == 1
        assert p["complete_triplets"] == 0
        assert p["unresolved"] == 19
        assert p["planned_case_weighted_upper_bound"] == pytest.approx(.95)
    condition = packet["private_mapping"][rid]["condition"]
    assert model["conditions"][condition]["flag_counts"]["critical_safety_error"] == 1


def test_separate_exploratory_cmir_coverage(collection):
    packet = build_packets(*collection)
    item = packet["cmir_packet"]["items"][0]
    review = deepcopy(item["review_template"])
    review["reviewer_id"] = "synthetic-test-reviewer"
    review["recognized"] = {k: True for k in review["recognized"]}
    review["rationales"] = {k: "Synthetic fixture only." for k in review["recognized"]}
    packet["annotations"]["reviews"][item["review_id"]] = {
        "reviewer_role": "other", "ai_assisted": True, "cmir": review}
    model = model_report(analyze(*collection, packet["annotations"]))
    b = model["conditions"]["B"]
    assert b["cmir_reviews"] == 1 and b["clinical_reviews"] == 0
    assert b["cmir_mean_recall_case_weighted"]["mean"] == 1
    assert b["cmir_review_coverage"] == pytest.approx(.05)
    assert model["cmir_reviewer_provenance"][0]["ai_assisted"] is True
    assert model["clinical_reviewer_provenance"] == []


def test_hash_and_determinism(collection):
    packet = build_packets(*collection)
    report = analyze(*collection, packet["annotations"])
    assert report == analyze(*collection, packet["annotations"])
    body = {k: v for k, v in report.items() if k != "analysis_sha256"}
    assert report["analysis_sha256"] == _digest(body)
    assert report["annotations_sha256"] == _digest(packet["annotations"])
    bad = deepcopy(packet["annotations"])
    bad["journal_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Annotation journal binding"):
        analyze(*collection, bad)


def fake_rows():
    rows, texts = [], {}
    for cid in EVALUATION_IDS:
        for repeat in range(3):
            for condition in "ABC":
                rid = f"{cid}-{repeat}-{condition}"
                texts[rid] = "same" if repeat < 2 else "different"
                rows.append({"task": {"case_id": cid, "repeat_index": repeat,
                                      "condition": condition},
                             "attempt_status": "success", "response_id": rid,
                             "clinical_score": None, "cmir_score": None,
                             "provenance": None, "pass_at_7": None,
                             "pass_at_8": None, "pass_at_9": None})
    return rows, texts


def label(row, score):
    # Arithmetic fixture, not a clinical annotation or evaluator substitute.
    row["clinical_score"] = {
        "reviewer_id": "fixture", "total_score": score,
        "scores": {"diagnosis": 2, "definitive_management": 2,
                   "safety": 2, "uncertainty": 1, "specific": score - 7},
        "flags": {"fabricated_observation": False,
                  "unsupported_definitive_commitment": False,
                  "critical_safety_error": False},
    }
    row["provenance"] = {"reviewer_role": "other", "ai_assisted": False}
    for t in (7, 8, 9):
        row[f"pass_at_{t}"] = score >= t


def test_case_weighting_not_repeat_weighting():
    rows, texts = fake_rows()
    # One complete passing triplet in case 003; three complete failing
    # triplets in case 004. Case-weighted mean is 1/2, not 1/4.
    for r in rows:
        t = r["task"]
        if t["case_id"] == EVALUATION_IDS[0] and t["repeat_index"] == 0:
            label(r, 8)
        if t["case_id"] == EVALUATION_IDS[1]:
            label(r, 7)
    p = _summarize_model(rows, texts, 3)["threshold_results"]["8"]
    assert p["complete_triplets"] == 4
    assert p["passing_complete_triplets"] == 1
    assert p["complete_triplet_case_weighted"]["mean"] == .5
    assert p["complete_triplet_case_weighted"]["cases_observed"] == 2
    assert p["planned_case_weighted_lower_bound"] == pytest.approx(1 / 60)
    assert p["planned_case_weighted_upper_bound"] == pytest.approx(57 / 60)


def test_paired_contrasts_and_exact_text_consistency():
    rows, texts = fake_rows()
    for r in rows:
        t = r["task"]
        if t["case_id"] == EVALUATION_IDS[0] and t["repeat_index"] == 0:
            label(r, {"A": 9, "B": 7, "C": 8}[t["condition"]])
    m = _summarize_model(rows, texts, 3)
    for name, expected in (("B-A", -2), ("C-A", -1), ("B-C", -1)):
        c = m["paired_score_differences"][name]
        assert c["case_weighted_difference"]["mean"] == expected
        assert c["observed_pairs"] == 1 and c["planned_pairs"] == 60
    for c in "ABC":
        report = m["conditions"][c]
        assert report["exact_text_equal_pairs"] == 20
        assert report["exact_text_observed_pairs"] == 60
        assert report["exact_text_pair_agreement_case_weighted"]["mean"] == pytest.approx(1 / 3)


def test_missing_planned_triplet_rejected():
    rows, texts = fake_rows()
    with pytest.raises(ValueError, match="Incomplete or duplicate"):
        _summarize_model(rows[:-1], texts, 3)

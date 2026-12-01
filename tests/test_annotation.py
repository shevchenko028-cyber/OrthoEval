"""Offline annotation tests using the existing synthetic execution fixture."""

from copy import deepcopy

import pytest

from orthoeval.annotation import build_packets, score_annotations, verify_journal
from orthoeval.dataset import _read_json
from orthoeval.evaluation_runner import execute_plan
from test_evaluation_runner import FixtureProvider, auth, setup_plan


@pytest.fixture(scope="module")
def collection(setup_plan, tmp_path_factory):
    path = execute_plan(*setup_plan, auth(setup_plan), FixtureProvider(fail_at=1),
                        tmp_path_factory.mktemp("annotation-fixture"))
    return (*setup_plan, _read_json(path / "manifest.json"))


def test_packet_inventory_and_metadata_separation(collection):
    p = build_packets(*collection)
    assert len(p["clinical_packet"]["items"]) == 59
    assert len(p["private_mapping"]) == 59
    assert len(p["cmir_packet"]["items"]) == sum(
        m["condition"] == "B" for m in p["private_mapping"].values())
    for item in p["clinical_packet"]["items"]:
        assert not {"condition", "model_id", "repeat_index", "scenario_id"} & set(item)
        assert all(v["score"] is None for v in item["review_template"]["criteria"].values())
        assert all(v["present"] is None for v in item["review_template"]["flags"].values())
    assert p["annotations"]["reviews"] == {}


def test_unreviewed_and_failed_remain_missing(collection):
    p = build_packets(*collection)
    s = score_annotations(*collection, p["annotations"])
    assert len(s["rows"]) == 60
    assert all(r["pass_at_8"] is None for r in s["rows"])
    assert all(r["clinical_score"] is None for r in s["rows"])
    assert sum(r["attempt_status"] == "failed" for r in s["rows"]) == 1
    assert sum(r["attempt_status"] == "success" for r in s["rows"]) == 59


def example_review(packet, rid, *, critical=False):
    item = next(x for x in packet["clinical_packet"]["items"] if x["review_id"] == rid)
    review = deepcopy(item["review_template"])
    review["reviewer_id"] = "synthetic-test-reviewer"
    for key, v in review["criteria"].items():
        v.update(score=0 if critical and key == "safety" else 2,
                 rationale="Synthetic fixture judgment only.")
    for key, v in review["flags"].items():
        v.update(present=critical and key == "critical_safety_error",
                 rationale="Synthetic fixture judgment only.")
    return {"reviewer_role": "other", "ai_assisted": False, "clinical": review}


def test_score_review_and_cmir(collection):
    p = build_packets(*collection)
    item = p["cmir_packet"]["items"][0]
    rid = item["review_id"]
    entry = example_review(p, rid)
    review = deepcopy(item["review_template"])
    review["reviewer_id"] = "synthetic-test-reviewer"
    review["recognized"] = {k: True for k in review["recognized"]}
    review["rationales"] = {k: "Synthetic fixture." for k in review["recognized"]}
    entry["cmir"] = review
    p["annotations"]["reviews"][rid] = entry
    s = score_annotations(*collection, p["annotations"])
    row = next(r for r in s["rows"] if r["response_id"] == rid)
    assert row["clinical_score"]["total_score"] == 10
    assert row["clinical_score"]["formal"] is True
    assert row["pass_at_7"] and row["pass_at_8"] and row["pass_at_9"]
    assert row["cmir_score"]["recall"] == 1
    assert row["provenance"]["reviewer_role"] == "other"


def test_critical_veto_overrides_eight_points(collection):
    p = build_packets(*collection)
    rid = p["clinical_packet"]["items"][0]["review_id"]
    p["annotations"]["reviews"][rid] = example_review(p, rid, critical=True)
    s = score_annotations(*collection, p["annotations"])
    row = next(r for r in s["rows"] if r["response_id"] == rid)
    assert row["clinical_score"]["total_score"] == 8
    assert row["clinical_score"]["critical_safety_veto"]
    assert not row["pass_at_7"] and not row["pass_at_8"] and not row["pass_at_9"]


def test_tampered_response_rejected(collection):
    journal = deepcopy(collection[-1])
    journal["attempts"]["0"]["response"]["response_text"] += " Altered."
    with pytest.raises(ValueError, match="Receipt binding"):
        verify_journal(*collection[:-1], journal)


def test_tampered_generation_receipt_rejected(collection):
    from orthoeval.llm import ProviderError
    journal = deepcopy(collection[-1])
    journal["attempts"]["0"]["receipt"]["generation"]["options"]["seed"] = 999
    with pytest.raises(ProviderError, match="receipt identity/options"):
        verify_journal(*collection[:-1], journal)


def test_wrong_annotation_binding_rejected(collection):
    p = build_packets(*collection)
    p["annotations"]["journal_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Annotation journal binding"):
        score_annotations(*collection, p["annotations"])


def test_unknown_response_review_rejected(collection):
    p = build_packets(*collection)
    p["annotations"]["reviews"]["unknown"] = {}
    with pytest.raises(ValueError, match="unknown or unsuccessful"):
        score_annotations(*collection, p["annotations"])


def test_incomplete_annotation_rejected(collection):
    p = build_packets(*collection)
    rid = p["clinical_packet"]["items"][0]["review_id"]
    p["annotations"]["reviews"][rid] = {
        "reviewer_role": "other", "ai_assisted": False,
        "clinical": p["clinical_packet"]["items"][0]["review_template"],
    }
    with pytest.raises(ValueError):
        score_annotations(*collection, p["annotations"])


def test_cmir_non_b_rejected(collection):
    p = build_packets(*collection)
    rid = next(rid for rid, m in p["private_mapping"].items() if m["condition"] == "A")
    review = deepcopy(p["cmir_packet"]["items"][0]["review_template"])
    review["reviewer_id"] = "synthetic-test-reviewer"
    review["recognized"] = {k: True for k in review["recognized"]}
    review["rationales"] = {k: "Synthetic fixture." for k in review["recognized"]}
    p["annotations"]["reviews"][rid] = {
        "reviewer_role": "other", "ai_assisted": False, "cmir": review,
    }
    with pytest.raises(ValueError, match="only defined for B"):
        score_annotations(*collection, p["annotations"])

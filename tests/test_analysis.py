"""Regression tests for development-only descriptive analysis."""

import json
from pathlib import Path

import pytest

from orthoeval.analysis import analyze, describe, validate_manifest
from orthoeval.dataset import load_pair
from orthoeval.evaluation import HumanReview, review_template
from orthoeval.llm import Generation, GenerationOptions, ProviderError
from orthoeval.reporting import save_report
from orthoeval.runner import run_batch

ROOT = Path(__file__).resolve().parents[1]


class FixtureProvider:
    def __init__(self, fail=False):
        self.fail = fail

    def generate(self, scenario, model, options):
        if self.fail and scenario.condition == "B":
            raise ProviderError("Synthetic failure")
        return Generation("Synthetic response " + scenario.condition,
                          model + "@fixture", {
                              "server_version": "fixture", "options": options.model_dump(),
                              "eval_count": 100, "eval_duration": 1_000_000_000,
                          })


@pytest.fixture
def batch(tmp_path):
    pair = load_pair(ROOT / "data/ORTHO-001.json",
                     ROOT / "docs/ORTHO-001_reference.json")
    folder = run_batch([pair], ["fixture:7b"], 2, 123, GenerationOptions(),
                       FixtureProvider(), tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return pair, folder, manifest


def all_reviews(rows):
    result = {}
    for row in rows:
        if row["status"] != "success":
            continue
        response = row["response"]
        raw = review_template(row["case"], row["reference"], response)
        raw["reviewer_id"] = "fixture-reviewer"
        score = 1 if row["scenario"].condition == "B" else 2
        for value in raw["criteria"].values():
            value.update(score=score, rationale="Synthetic test annotation.")
        for value in raw["flags"].values():
            value.update(present=False, rationale="Synthetic test annotation.")
        result[response.response_id] = HumanReview.model_validate(raw)
    return result


def test_unreviewed_not_zero(batch):
    pair, _, manifest = batch
    report = analyze(validate_manifest(manifest, [pair]))
    assert report["unique_cases"] == 1
    assert report["status_counts"] == {"success": 6}
    for row in report["model_condition_summaries"]:
        assert row["reviewed_responses"] == 0
        assert row["unreviewed_successes"] == 2
        assert row["case_mean_scores"]["mean"] is None
        assert row["critical_safety_rate_reviewed_responses"] is None
        assert row["throughput_tokens_per_second"]["mean"] == 100
        assert row["exact_response_consistency"][0]["all_identical"] is True


def test_paired_case_means(batch):
    pair, _, manifest = batch
    rows = validate_manifest(manifest, [pair])
    report = analyze(rows, all_reviews(rows))
    comparison = report["matched_comparisons"][0]
    assert comparison["fully_reviewed_triplets"] == 2
    assert comparison["case_count"] == 1
    assert comparison["paired_case_mean_differences"]["B_minus_A"]["mean"] == -5
    assert comparison["paired_case_mean_differences"]["B_minus_A"]["sample_sd"] is None
    assert comparison["paired_case_mean_differences"]["C_minus_A"]["mean"] == 0


def test_partial_review_excluded_from_pair(batch):
    pair, _, manifest = batch
    rows = validate_manifest(manifest, [pair])
    reviews = all_reviews(rows)
    reviews.pop(next(iter(reviews)))
    report = analyze(rows, reviews)
    assert report["matched_comparisons"][0]["fully_reviewed_triplets"] == 1


@pytest.mark.parametrize("mutation", ["digest", "text", "options", "scenario", "duplicate", "identity", "unknown_attempt"])
def test_reject_inconsistent_manifest(batch, mutation):
    pair, _, manifest = batch
    task = manifest["plan"][0]
    attempt = manifest["attempts"]["0"]
    if mutation == "digest":
        task["reference_sha256"] = "0" * 64
    elif mutation == "text":
        attempt["response"]["response_text"] = "Changed"
    elif mutation == "options":
        attempt["receipt"]["generation"]["options"]["seed"] += 1
    elif mutation == "scenario":
        task["condition"] = "Z"
    elif mutation == "duplicate":
        manifest["plan"][1] = dict(task, attempt_index=1)
    elif mutation == "identity":
        manifest["model_identities"][task["model_tag"]]["model_id"] = "changed"
    else:
        manifest["attempts"]["999"] = {}
    with pytest.raises(ValueError):
        validate_manifest(manifest, [pair])


def test_failed_attempts_retained(batch, tmp_path):
    pair, _, _ = batch
    folder = run_batch([pair], ["fixture:7b"], 1, 2, GenerationOptions(),
                       FixtureProvider(fail=True), tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    report = analyze(validate_manifest(manifest, [pair]))
    assert report["status_counts"] == {"success": 2, "failed": 1}
    assert report["matched_comparisons"][0]["fully_reviewed_triplets"] == 0


def test_unknown_review_rejected(batch):
    pair, _, manifest = batch
    rows = validate_manifest(manifest, [pair])
    reviews = all_reviews(rows)
    reviews["unknown"] = next(iter(reviews.values()))
    with pytest.raises(ValueError, match="Unknown or unsuccessful"):
        analyze(rows, reviews)


def test_multiple_reviewers_rejected(batch):
    pair, _, manifest = batch
    rows = validate_manifest(manifest, [pair])
    reviews = all_reviews(rows)
    key = next(iter(reviews))
    reviews[key] = reviews[key].model_copy(update={"reviewer_id": "different"})
    with pytest.raises(ValueError, match="one reviewer"):
        analyze(rows, reviews)


def test_describe_empty_and_single():
    assert describe([])["mean"] is None
    assert describe([7])["sample_sd"] is None
    assert describe([2, 4])["mean"] == 3


def test_report_files(batch):
    pair, folder, manifest = batch
    report = analyze(validate_manifest(manifest, [pair]))
    report["batch_id"] = manifest["batch_id"]
    output = save_report(folder, report)
    assert (output / "summary.json").is_file()
    assert "Not assessed" in (output / "report.md").read_text(encoding="utf-8")
    assert (output / "attempts.png").read_bytes().startswith(b"\x89PNG")

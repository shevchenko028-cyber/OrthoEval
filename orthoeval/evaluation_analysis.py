"""Case-weighted descriptive analysis of verified evaluation annotations."""

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from statistics import mean, stdev

from .annotation import score_annotations
from .audit import EVALUATION_IDS
from .dataset import _read_json, CORE_RUBRIC_IDS, ERROR_FLAGS
from .endpoints import PRIMARY_THRESHOLD, THRESHOLDS, triplet_status
from .freeze import _digest
from .llm import ProviderError
from .remediate import _write

CONDITIONS = ("A", "B", "C")


def _average(values):
    values = [v for v in values if v is not None]
    return mean(values) if values else None


def _case_summary(values):
    present = [v for v in values if v is not None]
    return {"mean": _average(present),
            "sample_sd": stdev(present) if len(present) > 1 else None,
            "cases_observed": len(present), "cases_planned": len(values),
            "all_cases_represented": len(present) == len(values)}


def _triplets(groups, threshold):
    key = f"pass_at_{threshold}"
    statuses, complete = [], []
    for group in groups:
        members = {c: group[c][key] for c in CONDITIONS}
        status = triplet_status(members)
        statuses.append(status)
        if all(v is not None for v in members.values()):
            complete.append(status == "PASS")
    counts = Counter(statuses)
    n = len(statuses)
    return {
        "planned_triplets": n, "complete_triplets": len(complete),
        "passing_complete_triplets": sum(complete),
        "known_pass": counts["PASS"], "known_fail": counts["FAIL"],
        "unresolved": counts["UNRESOLVED"],
        "complete_triplet_success_rate": _average(complete),
        "lower_bound": counts["PASS"] / n,
        "upper_bound": (counts["PASS"] + counts["UNRESOLVED"]) / n,
    }


def _condition(rows, texts):
    clinical = [r["clinical_score"] for r in rows if r["clinical_score"] is not None]
    cmir = [r["cmir_score"] for r in rows if r["cmir_score"] is not None]
    criteria = {k: [] for k in sorted(CORE_RUBRIC_IDS | {"case_specific"})}
    for score in clinical:
        for key, value in score["scores"].items():
            criteria[key if key in CORE_RUBRIC_IDS else "case_specific"].append(value)
    answers = [texts[r["response_id"]] for r in rows if r["response_id"] is not None]
    pairs = list(combinations(answers, 2))
    equal = sum(a == b for a, b in pairs)
    return {
        "planned_responses": len(rows), "generated_responses": len(answers),
        "clinical_reviews": len(clinical), "cmir_reviews": len(cmir),
        "mean_clinical_score": _average(s["total_score"] for s in clinical),
        "criterion_means": {k: _average(v) for k, v in criteria.items()},
        "flag_rates": {k: _average(s["flags"][k] for s in clinical)
                       for k in sorted(ERROR_FLAGS)},
        "flag_counts": {k: sum(s["flags"][k] for s in clinical)
                        for k in sorted(ERROR_FLAGS)},
        "response_pass_rates": {str(t): _average(r[f"pass_at_{t}"] for r in rows)
                                for t in THRESHOLDS},
        "cmir_mean_recall": _average(s["recall"] for s in cmir),
        "cmir_recognized_items": sum(s["recognized_count"] for s in cmir),
        "cmir_reviewed_items": sum(s["required_count"] for s in cmir),
        "exact_text_equal_pairs": equal, "exact_text_observed_pairs": len(pairs),
        "exact_text_pair_agreement": equal / len(pairs) if pairs else None,
    }


def _contrasts(groups):
    result = {}
    for a, b in (("B", "A"), ("C", "A"), ("B", "C")):
        values = []
        for group in groups:
            x, y = group[a]["clinical_score"], group[b]["clinical_score"]
            if x is not None and y is not None:
                values.append(x["total_score"] - y["total_score"])
        result[f"{a}-{b}"] = {"mean_difference": _average(values),
                              "observed_pairs": len(values),
                              "planned_pairs": len(groups)}
    return result


def _summarize_model(rows, texts, repeats):
    cases = []
    for cid in EVALUATION_IDS:
        case_rows = [r for r in rows if r["task"]["case_id"] == cid]
        groups = []
        for repeat in range(repeats):
            subset = [r for r in case_rows if r["task"]["repeat_index"] == repeat]
            group = {r["task"]["condition"]: r for r in subset}
            if len(subset) != 3 or set(group) != set(CONDITIONS):
                raise ValueError("Incomplete or duplicate planned triplet")
            groups.append(group)
        cases.append({
            "case_id": cid,
            "triplets": {str(t): _triplets(groups, t) for t in THRESHOLDS},
            "conditions": {c: _condition([g[c] for g in groups], texts)
                           for c in CONDITIONS},
            "paired_score_differences": _contrasts(groups),
        })
    primary = {}
    for t in THRESHOLDS:
        cs = [c["triplets"][str(t)] for c in cases]
        primary[str(t)] = {
            **{k: sum(x[k] for x in cs) for k in (
                "planned_triplets", "complete_triplets", "passing_complete_triplets",
                "known_pass", "known_fail", "unresolved")},
            "complete_triplet_case_weighted": _case_summary(
                [x["complete_triplet_success_rate"] for x in cs]),
            "planned_case_weighted_lower_bound": mean(x["lower_bound"] for x in cs),
            "planned_case_weighted_upper_bound": mean(x["upper_bound"] for x in cs),
        }
        p = primary[str(t)]
        p["complete_triplet_coverage"] = p["complete_triplets"] / p["planned_triplets"]
    secondary = {}
    for condition in CONDITIONS:
        cs = [c["conditions"][condition] for c in cases]
        summary = {k: sum(x[k] for x in cs) for k in (
            "planned_responses", "generated_responses", "clinical_reviews",
            "cmir_reviews", "cmir_recognized_items", "cmir_reviewed_items",
            "exact_text_equal_pairs", "exact_text_observed_pairs")}
        summary["generation_coverage"] = summary["generated_responses"] / summary["planned_responses"]
        summary["clinical_review_coverage"] = summary["clinical_reviews"] / summary["planned_responses"]
        summary["mean_clinical_score_case_weighted"] = _case_summary(
            [x["mean_clinical_score"] for x in cs])
        summary["criterion_means_case_weighted"] = {
            k: _case_summary([x["criterion_means"][k] for x in cs])
            for k in cs[0]["criterion_means"]}
        summary["flag_rates_case_weighted"] = {
            k: _case_summary([x["flag_rates"][k] for x in cs])
            for k in sorted(ERROR_FLAGS)}
        summary["flag_counts"] = {k: sum(x["flag_counts"][k] for x in cs)
                                  for k in sorted(ERROR_FLAGS)}
        summary["response_pass_rates_case_weighted"] = {
            str(t): _case_summary([x["response_pass_rates"][str(t)] for x in cs])
            for t in THRESHOLDS}
        summary["exact_text_pair_agreement_case_weighted"] = _case_summary(
            [x["exact_text_pair_agreement"] for x in cs])
        if condition == "B":
            summary["cmir_review_coverage"] = summary["cmir_reviews"] / summary["planned_responses"]
            summary["cmir_mean_recall_case_weighted"] = _case_summary(
                [x["cmir_mean_recall"] for x in cs])
        secondary[condition] = summary
    contrasts = {}
    for key in ("B-A", "C-A", "B-C"):
        cs = [c["paired_score_differences"][key] for c in cases]
        contrasts[key] = {
            "case_weighted_difference": _case_summary([x["mean_difference"] for x in cs]),
            "observed_pairs": sum(x["observed_pairs"] for x in cs),
            "planned_pairs": sum(x["planned_pairs"] for x in cs),
        }
    provenance, cmir_provenance = Counter(), Counter()
    for r in rows:
        for key, counts in (("clinical_score", provenance), ("cmir_score", cmir_provenance)):
            if r[key] is not None:
                p = r["provenance"]
                counts[(r[key]["reviewer_id"], p["reviewer_role"], p["ai_assisted"])] += 1

    def provenance_rows(counts):
        return [{"reviewer_id": k[0], "reviewer_role": k[1],
                 "ai_assisted": k[2], "reviews": n} for k, n in sorted(counts.items())]

    return {
        "primary_threshold": PRIMARY_THRESHOLD,
        "threshold_results": primary, "conditions": secondary,
        "paired_score_differences": contrasts, "cases": cases,
        "attempt_status_counts": dict(sorted(Counter(r["attempt_status"] for r in rows).items())),
        "clinical_reviewer_provenance": provenance_rows(provenance),
        "cmir_reviewer_provenance": provenance_rows(cmir_provenance),
    }


def analyze(dataset, dataset_sha, plan, plan_sha, journal, annotations):
    """Recompute validated scores from the original bound annotations."""
    scored = score_annotations(dataset, dataset_sha, plan, plan_sha, journal, annotations)
    rows = scored["rows"]
    texts = {a["response"]["response_id"]: a["response"]["response_text"]
             for a in journal["attempts"].values() if a["status"] == "success"}
    models = {}
    for identity in plan["models"]:
        model_id = f"ollama:{identity['tag']}@{identity['digest']}"
        subset = [r for r in rows if r["task"]["model_id"] == model_id]
        models[model_id] = _summarize_model(subset, texts, plan["settings"]["repeats"])
    body = {
        "schema_version": "0.6", "purpose": "descriptive_evaluation_analysis",
        "dataset_manifest_sha256": dataset_sha, "plan_sha256": plan_sha,
        "journal_sha256": scored["journal_sha256"],
        "annotations_sha256": scored["annotations_sha256"],
        "primary_endpoint": "case_weighted_matched_triplet_success_rate",
        "models": models,
        "limitations": [
            "Cases, not repeat generations, are the analysis units.",
            "Complete-triplet estimates may omit cases and are conditional on observed reviews.",
            "Planned-triplet bounds account for unresolved outcomes; known failures stay failures.",
            "Secondary observed-case means may reflect selection and missingness.",
            "Paired score contrasts use available matched pairs; denominators may differ by contrast.",
            "Exact text agreement is not clinical or semantic agreement.",
            "Descriptive synthetic-case analysis, not clinical effectiveness or population inference.",
            "Reviewer provenance is self-reported; independent validation is not implied.",
        ],
    }
    return dict(body, analysis_sha256=_digest(body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("dataset", "plan", "journal", "annotations", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--dataset-sha256", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("Output already exists")
        result = analyze(args.dataset, args.dataset_sha256, _read_json(args.plan),
                         args.plan_sha256, _read_json(args.journal),
                         _read_json(args.annotations))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        _write(args.output, result)
        for model, report in result["models"].items():
            print(model)
            print(json.dumps(report["threshold_results"][str(PRIMARY_THRESHOLD)], indent=2))
        print("Analysis SHA-256:", result["analysis_sha256"])
        print("PASS: offline descriptive analysis; no inference")
        return 0
    except (OSError, ValueError, KeyError, TypeError, ProviderError) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

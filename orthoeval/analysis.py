"""Descriptive development analysis; clinical case is the unit of aggregation."""

import argparse
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from .dataset import _read_json, load_pair, validate_pair
from .evaluation import ModelResponse, HumanReview, canonical_sha256, evaluate, prompt_sha256
from .llm import GenerationOptions
from .runner import write_json
from .metrics import MissingInformationSpec, MissingInformationReview, cmir


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_manifest(manifest, pairs):
    """Cross-check a v0.4 journal against the original case/reference records."""
    require(manifest["schema_version"] == "0.4" and manifest["mode"] == "development",
            "Expected a development v0.4 manifest")
    require(manifest["status"] in {"running", "completed", "interrupted"},
            "Invalid manifest status")
    cases = {case.case_id: (case, ref) for case, ref in pairs}
    require(len(cases) == len(pairs), "Duplicate case ID")
    for case, reference in pairs:
        validate_pair(case, reference)
    plan = manifest["plan"]
    attempts = manifest["attempts"]
    require(bool(plan), "Empty plan")
    require([t["attempt_index"] for t in plan] == list(range(len(plan))), "Invalid plan indices")
    require(set(attempts) <= {str(i) for i in range(len(plan))}, "Unknown attempt index")
    keys = set()
    responses = set()
    groups = defaultdict(set)
    settings = {}
    rows = []
    for task in plan:
        i = task["attempt_index"]
        case, ref = cases[task["case_id"]]
        require(case.split == "development", "Only development cases supported")
        require(task["case_sha256"] == canonical_sha256(case) and
                task["reference_sha256"] == canonical_sha256(ref), "Case/reference digest mismatch")
        scenario = next((v for v in case.variants if v.scenario_id == task["scenario_id"]), None)
        require(scenario is not None and scenario.condition == task["condition"],
                "Scenario identity mismatch")
        require(task["prompt_sha256"] == prompt_sha256(scenario), "Plan prompt digest mismatch")
        options = GenerationOptions.model_validate(task["options"]).model_dump()
        repeat = task["repeat_index"]
        require(type(repeat) is int and repeat >= 0, "Invalid repeat index")
        group = (case.case_id, task["model_tag"], repeat)
        key = (*group, scenario.condition)
        require(key not in keys, "Duplicate planned combination")
        keys.add(key)
        groups[group].add(scenario.condition)
        require(settings.setdefault(group, options) == options, "Unmatched generation settings")
        attempt = attempts.get(str(i), {})
        status = attempt.get("status", "not_started")
        require(status in {"success", "failed", "interrupted", "error", "running", "not_started"},
                "Invalid attempt status")
        row = {"task": task, "status": status, "case": case, "reference": ref, "scenario": scenario}
        if status == "success":
            response = ModelResponse.model_validate(attempt["response"])
            receipt = attempt["receipt"]
            require(response.response_id not in responses, "Duplicate response ID")
            responses.add(response.response_id)
            require(response.run_id == manifest["batch_id"] and response.scenario_id == scenario.scenario_id
                    and response.repeat_index == repeat and response.prompt_sha256 == task["prompt_sha256"],
                    "Response identity mismatch")
            require(receipt["schema_version"] == "0.4" and receipt["mode"] == "development"
                    and receipt["batch_id"] == receipt["run_id"] == response.run_id
                    and receipt["attempt_index"] == i and receipt["response_id"] == response.response_id
                    and receipt["prompt_sha256"] == response.prompt_sha256
                    and receipt["response_sha256"] == canonical_sha256(response),
                    "Receipt identity or response digest mismatch")
            metadata = receipt["generation"]
            require(metadata["options"] == options, "Receipt options mismatch")
            identity = manifest["model_identities"][task["model_tag"]]
            require(identity["model_id"] == response.model_id and
                    identity["server_version"] == metadata["server_version"], "Model identity mismatch")
            row.update(response=response, metadata=metadata)
        else:
            require("response" not in attempt and "receipt" not in attempt, "Unexpected failed response")
        rows.append(row)
    require(all(g == {"A", "B", "C"} for g in groups.values()), "Incomplete matched plan")
    require(set(cases) == {t["case_id"] for t in plan}, "Unused case input")
    models = {group[1] for group in groups}
    repeats = {group[2] for group in groups}
    require(repeats == set(range(len(repeats))) and
            set(groups) == {(case, model, repeat) for case in cases
                            for model in models for repeat in repeats},
            "Incomplete factorial plan")
    for repeat in repeats:
        require(all(settings[(case, model, repeat)] == settings[(next(iter(cases)), next(iter(models)), repeat)]
                    for case in cases for model in models), "Unmatched settings across cases or models")
    if manifest["status"] == "completed":
        require(all(r["status"] in {"success", "failed"} for r in rows),
                "Completed manifest contains unfinished attempts")
    return rows


def describe(values):
    return {"n": len(values), "mean": statistics.mean(values) if values else None,
            "sample_sd": statistics.stdev(values) if len(values) >= 2 else None,
            "min": min(values) if values else None, "max": max(values) if values else None}


def throughput(metadata):
    count, duration = metadata.get("eval_count"), metadata.get("eval_duration")
    if type(count) is int and count >= 0 and type(duration) is int and duration > 0:
        return count / (duration / 1e9)
    return None


def analyze(rows, reviews=None, missing_specs=None, missing_reviews=None):
    """Use verified raw annotations, not precomputed scores. One reviewer per batch."""
    reviews = {} if reviews is None else reviews
    missing_specs = {} if missing_specs is None else missing_specs
    missing_reviews = {} if missing_reviews is None else missing_reviews
    success = {r["response"].response_id: r for r in rows if r["status"] == "success"}
    require(set(reviews) <= set(success) and set(missing_reviews) <= set(success),
            "Unknown or unsuccessful reviewed response")
    require(set(missing_specs) <= {r["scenario"].scenario_id for r in rows
                                   if r["scenario"].condition == "B"}, "Unknown CMIR specification")
    reviewer_ids = {r.reviewer_id for r in [*reviews.values(), *missing_reviews.values()]}
    require(len(reviewer_ids) <= 1, "Analyze one reviewer at a time")
    buckets = defaultdict(list)
    triplets = defaultdict(dict)
    for row in rows:
        task = row["task"]
        model, condition = task["model_tag"], task["condition"]
        item = {"case_id": task["case_id"], "status": row["status"]}
        if row["status"] == "success":
            response = row["response"]
            item["text"] = response.response_text
            item["throughput"] = throughput(row["metadata"])
            if response.response_id in reviews:
                item["score"] = evaluate(row["case"], row["reference"], response,
                                         reviews[response.response_id])
            if response.response_id in missing_reviews:
                spec = missing_specs.get(response.scenario_id)
                require(spec is not None, "CMIR review requires a specification")
                item["cmir"] = cmir(row["scenario"], response, spec, missing_reviews[response.response_id])
        buckets[(model, condition)].append(item)
        triplets[(model, task["case_id"], task["repeat_index"])][condition] = item

    summaries = []
    for (model, condition), items in sorted(buckets.items()):
        done = [i for i in items if i["status"] == "success"]
        scored = [i for i in done if "score" in i]
        cmirs = [i for i in done if "cmir" in i]
        per_case = defaultdict(list)
        texts = defaultdict(list)
        for i in scored:
            per_case[i["case_id"]].append(i["score"]["total_score"])
        for i in done:
            texts[i["case_id"]].append(i["text"])
        consistency = [{"case_id": case, "successful_repeats": len(values),
                        "unique_exact_texts": len(set(values)),
                        "all_identical": len(set(values)) == 1 if len(values) >= 2 else None}
                       for case, values in sorted(texts.items())]
        safety_count = sum(i["score"]["critical_safety_veto"] for i in scored)
        summaries.append({
            "model_tag": model, "condition": condition, "planned": len(items),
            "status_counts": dict(Counter(i["status"] for i in items)),
            "throughput_tokens_per_second": describe([i["throughput"] for i in done if i["throughput"] is not None]),
            "reviewed_responses": len(scored), "unreviewed_successes": len(done) - len(scored),
            "case_mean_scores": describe([statistics.mean(v) for v in per_case.values()]),
            "critical_safety_errors": safety_count if scored else None,
            "critical_safety_rate_reviewed_responses": safety_count / len(scored) if scored else None,
            "cmir_reviewed_responses": len(cmirs),
            "cmir_recall_reviewed_responses": describe([i["cmir"]["recall"] for i in cmirs]),
            "exact_response_consistency": consistency,
        })

    # Only fully reviewed matched triplets enter paired score differences.
    # Average repeats within each case before aggregating across cases.
    paired = defaultdict(lambda: defaultdict(list))
    planned_sets = Counter()
    reviewed_sets = Counter()
    for (model, case, _), variants in triplets.items():
        planned_sets[model] += 1
        if all("score" in variants[c] for c in "ABC"):
            reviewed_sets[model] += 1
            scores = {c: variants[c]["score"]["total_score"] for c in "ABC"}
            paired[model][case].append({"B_minus_A": scores["B"] - scores["A"],
                                        "C_minus_A": scores["C"] - scores["A"],
                                        "B_minus_C": scores["B"] - scores["C"]})
    comparisons = []
    for model in sorted(planned_sets):
        values = paired[model]
        comparisons.append({
            "model_tag": model, "planned_triplets": planned_sets[model],
            "fully_reviewed_triplets": reviewed_sets[model],
            "case_count": len(values),
            "paired_case_mean_differences": {
                name: describe([statistics.mean(r[name] for r in repeats)
                                for repeats in values.values()])
                for name in ("B_minus_A", "C_minus_A", "B_minus_C")
            },
        })
    return {"schema_version": "0.5", "mode": "development", "reviewer_id": next(iter(reviewer_ids), None),
            "planned_attempts": len(rows), "status_counts": dict(Counter(r["status"] for r in rows)),
            "unique_cases": len({r["task"]["case_id"] for r in rows}),
            "model_condition_summaries": summaries, "matched_comparisons": comparisons,
            "limitations": ["Descriptive only; repeats are not independent clinical cases.",
                            "Unreviewed answers have no clinical score or safety judgment.",
                            "Paired differences include fully reviewed triplets only.",
                            "No prespecified success threshold, inference, or clinical effectiveness claim.",
                            "CMIR is exploratory; exact-text consistency is not semantic consistency."]}


def load_annotations(path):
    if path is None:
        return {}, {}, {}
    raw = _read_json(path)
    require(set(raw) == {"reviews", "missing_specs", "missing_reviews"}, "Invalid annotation bundle")
    return ({k: HumanReview.model_validate(v) for k, v in raw["reviews"].items()},
            {k: MissingInformationSpec.model_validate(v) for k, v in raw["missing_specs"].items()},
            {k: MissingInformationReview.model_validate(v) for k, v in raw["missing_reviews"].items()})


def main():
    parser = argparse.ArgumentParser(description="Validate and summarize a development batch")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--case", nargs=2, action="append", required=True)
    parser.add_argument("--annotations", type=Path)
    args = parser.parse_args()
    try:
        pairs = [load_pair(Path(c), Path(r)) for c, r in args.case]
        manifest = _read_json(args.manifest)
        rows = validate_manifest(manifest, pairs)
        result = analyze(rows, *load_annotations(args.annotations))
        result["batch_id"] = manifest["batch_id"]
        result["manifest_file_sha256"] = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
        result["annotations_file_sha256"] = (hashlib.sha256(args.annotations.read_bytes()).hexdigest()
                                              if args.annotations is not None else None)
        from .reporting import save_report
        folder = save_report(args.manifest.parent, result)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"FAIL: {exc}\n")
    print(f"PASS: {result['planned_attempts']} planned attempts | {result['unique_cases']} unique cases")
    print(f"Saved: {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

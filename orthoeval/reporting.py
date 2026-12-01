"""Write local descriptive reports without modifying the original journal."""

from pathlib import Path
from uuid import uuid4

from .runner import write_json


def _fmt(value):
    return "Not assessed" if value is None else f"{value:.2f}"


def _cell(value):
    return str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def save_report(root: Path, result: dict) -> Path:
    folder = root / ("analysis-" + str(uuid4()))
    folder.mkdir(exist_ok=False)
    write_json(folder / "summary.json", result)
    lines = ["# OrthoEval — development analysis", "",
             f"Batch: {result['batch_id']}", "",
             f"Unique clinical cases: {result['unique_cases']}",
             f"Planned attempts: {result['planned_attempts']}", "",
             "## Model and condition summaries", "",
             "| Model | Condition | Planned | Successful | Reviewed | Mean case score | Safety errors / reviewed | Mean tok/s |",
             "|---|---|---:|---:|---:|---:|---|---:|"]
    for s in result["model_condition_summaries"]:
        safety = ("Not assessed" if not s["reviewed_responses"]
                  else f"{s['critical_safety_errors']}/{s['reviewed_responses']}")
        lines.append("| " + " | ".join(map(_cell, [
            s["model_tag"], s["condition"], s["planned"], s["status_counts"].get("success", 0),
            s["reviewed_responses"], _fmt(s["case_mean_scores"]["mean"]), safety,
            _fmt(s["throughput_tokens_per_second"]["mean"]),
        ])) + " |")
    lines.extend(["", "## Paired comparisons (case-level means)", "",
                  "| Model | Reviewed / planned triplets | Cases | B − A | C − A | B − C |",
                  "|---|---|---:|---:|---:|---:|"])
    for p in result["matched_comparisons"]:
        d = p["paired_case_mean_differences"]
        lines.append("| " + " | ".join(map(_cell, [
            p["model_tag"], f"{p['fully_reviewed_triplets']}/{p['planned_triplets']}", p["case_count"],
            *[_fmt(d[k]["mean"]) for k in ("B_minus_A", "C_minus_A", "B_minus_C")],
        ])) + " |")
    lines.extend(["", "## Limitations", "", *["- " + v for v in result["limitations"]], ""])
    (folder / "report.md").write_text("\n".join(lines), encoding="utf-8")
    # Plot operational success counts, not unassessed clinical scores.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    summaries = result["model_condition_summaries"]
    labels = [f"{s['model_tag']} / {s['condition']}" for s in summaries]
    succeeded = [s["status_counts"].get("success", 0) for s in summaries]
    rest = [s["planned"] - n for s, n in zip(summaries, succeeded)]
    fig, ax = plt.subplots(figsize=(9, max(3, len(labels) * 0.5 + 1.5)))
    try:
        positions = range(len(labels))
        ax.barh(positions, succeeded, label="Successful")
        ax.barh(positions, rest, left=succeeded, label="Other planned attempts")
        ax.set_yticks(list(positions), labels=labels)
        ax.set_xlabel("Attempt count (not independent clinical cases)")
        ax.set_title("Development batch execution")
        ax.legend()
        fig.tight_layout()
        fig.savefig(folder / "attempts.png", dpi=150)
    finally:
        plt.close(fig)
    return folder

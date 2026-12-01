# Core v0.6 — descriptive evaluation analysis

The formal analysis recomputes validated clinical and CMIR scores from
the original journal and annotations using the pinned dataset and plan.
It performs no inference and generates no clinical judgments. The
existing development analysis.py is unchanged.

## Primary endpoint

For each model, group A/B/C by base case and repeat index. A triplet
passes only when every member passes the frozen threshold and flag rules.
A known failing member makes a triplet fail even if another member is
missing. Otherwise any missing member makes the triplet unresolved.

Report at thresholds 8 (primary), 7 and 9 (sensitivity):

- complete, known passing, known failing and unresolved triplet counts;
- coverage of all planned triplets;
- descriptive complete-triplet rate, averaged within each case and then
  equally across cases that have at least one complete triplet;
- case coverage and sample standard deviation of observed case rates;
- lower and upper planned-triplet bounds (unresolved = fail/pass,
  respectively), averaged equally across all 20 cases.

A complete-triplet rate with missing cases does not represent the whole
inventory. Missing clinical annotations are not zero clinical scores.
The bounds are missing-data bounds, not confidence intervals.

## Secondary endpoints

For each condition, report clinical score, five criterion scores
(the case-specific criterion is grouped under a common label), flag
rates, response pass rates, generation and review coverage. Average
observed repeats within a case first, then weight observed cases equally.
CMIR is B-only, exploratory and reported separately with item counts and
review coverage. Additional information seeking remains unscored.

Pair B-A, C-A and B-C by case and repeat. Use available scored pairs for
each contrast; average within case then across cases. Denominators may
differ across contrasts, and observed-case estimates may be affected by
missingness. Exact text consistency is the fraction of identical pairs of
successful repeats within a case/condition, not semantic agreement.
Cases with fewer than two successful repeats have no consistency estimate.

Reviewer IDs, declared roles and AI assistance are summarized separately
for clinical and CMIR annotations. These are self-reported, not proof of
independent review. No inferential p-values or population-generalization
claims are made for these curated synthetic cases.

## After actual collection and review

    python -m orthoeval.evaluation_analysis --dataset results/raw/dataset-v1 --dataset-sha256 DATASET_SHA --plan results/raw/evaluation-plan-v1.json --plan-sha256 PLAN_SHA --journal JOURNAL --annotations ANNOTATIONS --output ANALYSIS.json

Substitute actual pinned digests and paths. The output includes all 20
per-case summaries per model, counts, coverage, case-weighted estimates
and a normalized analysis SHA-256. The command refuses to overwrite an
existing result. It does not generate a journal, clinical scores or a
research conclusion before data collection. Tests use only fixture data.

    .\.venv\Scripts\python.exe -m pytest -q

Public experimental execution and final authorization remain separate.

# Development analysis v0.5

From the repository root, run the analysis against a v0.4 batch and the
exact original case/reference pairs. For example, substitute your batch ID:

    .\.venv\Scripts\python.exe -m orthoeval.analysis results/raw/batches/<batch-id>/manifest.json --case data/ORTHO-001.json docs/ORTHO-001_reference.json

Repeat --case for every pair in the original plan. This command does not
invoke a model. It verifies plan indices, factorial coverage, case/reference
and prompt digests, response IDs, receipt links, generation settings and
recorded model/server identity. It is an internal consistency check, not
cryptographic authentication of the experiment or proof of clinical validity.

A new analysis directory inside the batch contains summary.json, report.md
and attempts.png (operational success counts). The original manifest is
not modified. The JSON contains the input manifest file digest. Outputs
remain under the ignored results/raw directory.

## Optional clinical annotations

Supply --annotations PATH with a JSON object containing exactly three
mapping keys:

- reviews: response ID -> completed HumanReview from v0.2.
- missing_specs: scenario ID -> MissingInformationSpec from v0.4.
- missing_reviews: response ID -> completed MissingInformationReview.

Empty mappings are allowed. Use review_template(case, reference, response)
to prepare the initial rubric record, then have a clinician enter every
judgment and rationale. CMIR uses separate manually completed records and
is exploratory. See EVALUATION_WORKFLOW.md and BATCH_RUNNER.md. The analysis
recomputes scores and CMIR from the raw records and checks their digests.
Only one reviewer is analyzed per invocation; independent review and
adjudication are not yet implemented.

## Statistical interpretation

- Operational status counts include all planned attempts; absent attempts
  are not_started. Throughput uses output tokens divided by generation
  duration, summarized over successful attempts with valid timing metadata.
- Unreviewed answers have no score or safety assessment; missing values
  are null, not zero. Clinical score summaries first average reviewed
  repetitions within a case, then summarize across cases.
- B minus A, C minus A and B minus C are computed only within fully
  reviewed matched triplets. Repeat-level differences are averaged within
  each case before descriptive aggregation across cases.
- Safety error rate is response-level among reviewed responses, not a
  patient risk estimate. CMIR is response-level among annotated B answers.
- Exact text consistency counts distinct normalized response strings for
  each model, case and condition. This is not semantic consistency.
- Sample standard deviation is undefined when fewer than two values are
  available. No confidence intervals, hypothesis tests, formal success
  endpoint or head-to-head significance claims are implemented.

The current ORTHO-001 is a development case, not an independent validation
dataset. Its initial responses and the exploratory CMIR definition were
examined before this module existed. Do not treat those observations as
confirmatory evidence. This prototype does not support clinical care.

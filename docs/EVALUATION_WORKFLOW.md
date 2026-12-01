# Evaluation workflow v0.2

This is a human-annotation engine, not an automated clinical judge. It
calculates scores from explicitly entered expert reviews. Its software tests
use fabricated annotations and do not provide evidence of LLM performance.

## Records

A ModelResponse includes schema_version (0.2), response_id, run_id,
scenario_id, model_id, zero-based repeat_index, prompt_sha256, and
response_text. A future model runner will capture model versions, inference
settings, timing, and execution failures in a separate run manifest.

The prompt digest is produced by prompt_sha256(scenario) from the exact
model-facing message structure. It is a consistency check, not proof that a
provider received those messages. Response and reference digests link an
annotation to normalized validated content, not to original file bytes.

A HumanReview requires a reviewer pseudonym, matching response and reference
digests, exactly one integer score (0, 1, 2) and rationale per rubric criterion,
and a boolean plus rationale for every error flag. The engine does not infer
clinical quality or error flags from the response text.

## Manual scoring

From the repository root, after installing the pinned dependencies:

1. Prepare a response JSON record following ModelResponse. For development,
   it can contain a manually collected answer from a synthetic case.
2. Generate a blank review template (PowerShell):

       .\.venv\Scripts\python.exe -m orthoeval.evaluation template data/ORTHO-001.json docs/ORTHO-001_reference.json results/raw/response.json |
           Set-Content results/raw/review.json -Encoding UTF8

   Create results/raw first if it does not exist. The directory is ignored
   by Git. The template is intentionally incomplete and will not score.
3. Review the actual response, scenario and correct variant-specific reference.
   Use the A reference for C if the C reference points to A. Fill every
   criterion, flag, rationale and reviewer ID. Keep the digests unchanged.
4. Score the completed review:

       .\.venv\Scripts\python.exe -m orthoeval.evaluation score data/ORTHO-001.json docs/ORTHO-001_reference.json results/raw/response.json results/raw/review.json

   The command prints structured JSON. It may be redirected to a new file.

## Interpretation

The five criterion scores are summed to a raw score of 0–10.
A reviewer-identified critical safety error requires a zero safety score
and activates a separate critical_safety_veto. The raw score is retained
for descriptive analysis, but a vetoed answer cannot count as successful
under a future endpoint rule. Other flags remain separate outcomes.
The engine does not define a passing total score or matched-set endpoint.

The optional --formal switch enforces reviewed evaluation status and equal
whitespace-delimited omission word counts. Exact word-count equality is a
conservative provisional design constraint, not proof of clinical or
linguistic comparability. ORTHO-001 cannot enter formal scoring. This gate
does not replace dataset freeze, independent review, preregistered thresholds
or a run manifest. Development scoring remains available.

## Next steps

Collect model responses through a reproducible provider interface; design
blinded review and adjudication, matched-set aggregation, and statistical
analysis before formal testing. Reviewers should not see model identity
when feasible. This release does not implement blinding, CSV export,
inter-rater agreement or automatic grading. Never use real patient data.

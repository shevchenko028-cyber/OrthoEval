# Development batch runner v0.4

Run from the repository root after installing dependencies and starting
local-only Ollama. See LOCAL_LLM.md.

## Execute a batch

    .\.venv\Scripts\python.exe -m orthoeval.runner --case data/ORTHO-001.json docs/ORTHO-001_reference.json --model qwen2.5:7b --repeats 3 --order-seed 2026

This plans nine attempts: A, B, C for each of three repeat indices.
Add another --model argument for another installed local model, and another
--case CASE_JSON REFERENCE_JSON pair for another development case.

The plan is shuffled with a separate order seed. Each repeat uses the base
generation seed plus its zero-based repeat index; all conditions and models
share that repeat seed. Temperature defaults to zero, so repeated runs may
produce identical answers; they are not independent clinical observations.
Changing temperature is an explicit experimental decision.

The plan, prompt and case/reference digests, generation settings, and
timestamps are written before generation. Each attempt is marked running
before the provider call and its outcome saved immediately afterward.
Provider failures are recorded with an error message and not retried.
Other exceptions abort the batch; a normal keyboard interrupt records an
interrupted attempt and leaves subsequent attempts unstarted. An abrupt
process or power failure may leave a running record and no final CSV.
There is no automatic resume or repair. Keep the original manifest.

## Outputs

The command prints the unique directory under results/raw/batches:

- manifest.json: plan, successful responses, generation receipts, model
  identities, errors and attempt states.
- attempts.csv: one row per planned attempt, including not_started rows
  and failed attempts, with available token counts, times and throughput.

A nonzero exit code indicates at least one failure or interruption.
The manifest status completed means the plan was traversed, not that
every response succeeded. Do not discard unsuccessful attempts when
reporting outcomes. CSV text cells have spreadsheet-formula escaping;
JSON remains the source of exact values.

Throughput is output token count divided by generation duration in
seconds, not total wall-clock time. Cold-start and warm runs are not
directly comparable; cache and model reload effects are not controlled.
The first successful identity for each tag is recorded and subsequent
identity changes are rejected. This does not pre-pin all model identities
before the batch. Full environment capture, formal failure handling and
held-out evaluation remain future work.

## Exploratory CMIR

Critical Missing Information Recall is the proportion of predefined
missing clinical information items explicitly identified by the answer
as necessary or decision-relevant. Generic requests for more information
do not count. Review each item manually and provide a rationale.

Use MissingInformationSpec and MissingInformationReview from
orthoeval.metrics and call cmir(scenario, response, spec, review). The
function checks scenario identity, prompt, response and spec digests and
requires explicit judgments and rationales for all specified items.
Only condition B is eligible; CMIR is not assigned a zero for A or C.

For ORTHO-001-B the exploratory item list is surgical-neck translation,
greater-tuberosity displacement and head-shaft alignment. This list was
proposed after observing the first development outputs, so any resulting
score is post hoc, not a preregistered endpoint. Future evaluation cases
need a clinician-approved, frozen item list before generation. Recall
alone does not measure unnecessary information requests or clinical safety.
CMIR is a Python function, not an automated judge or a batch CLI output.

## Scope

Development cases only. No external API or patient data. Model-facing
input remains the clinical text and question. Do not publish held-out
references before testing. Raw results remain ignored by Git. This
release does not implement formal statistical analysis, reviewer blinding,
matched-set success thresholds, or automatic clinical scoring.

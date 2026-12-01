# Core v0.6 — clinical annotation pipeline

Offline receipt validation and review preparation. No model inference,
automatic clinical scoring, or independent clinician review is performed.

## Verify before annotation

The module reconstructs the pinned evaluation plan from the frozen
dataset, validates journal identity, authorization, task order, attempt
inventory, terminal states, response identity, normalized response
digests and generation receipts. Failed and unstarted tasks have no
clinical score. Only closed journals (completed or interrupted) are
accepted; a hard-crash journal still marked running requires a separately
documented recovery procedure, not implemented here.

Checks establish internal consistency relative to the pinned dataset and
plan, not authenticity of a self-reported provider receipt. Retain the
original journal privately and record its normalized digest independently.

## Prepare review materials after collection

The CLI requires an actual closed evaluation journal; no real journal
exists yet in the project workflow. Do not invoke the live execution
API before the analysis and authorization gates are tested.

Example (replace JOURNAL and OUTPUT with actual paths):

    python -m orthoeval.annotation --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d --plan results/raw/evaluation-plan-v1.json --plan-sha256 ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c --journal JOURNAL packet --output OUTPUT

Outputs:
- clinical_packet.json: review IDs, exact clinical prompts, answers,
  applicable clinical references, common management, rubrics, flag
  definitions and incomplete review templates.
- cmir_packet.json: separate B-only exploratory items and templates.
- private_mapping.json: experiment condition, model identity and repeat
  index; withhold from initial review where feasible.
- annotations.json: empty, journal-bound review collection.
- packet_metadata.json: journal digest and limitations.

Clinical packets omit explicit condition/model/repeat metadata, but
rubric wording or answer content can reveal these facts. Do not claim
complete blinding. Review clinical responses before the CMIR packet
where feasible. Keep the private mapping separate from reviewer materials.
Review IDs correspond to response UUIDs; they are not anonymization of
real patient records (the cases are synthetic).

## Record and calculate scores

Each entry in annotations.json reviews is keyed by review_id and contains
reviewer_role (clinical_author, independent_clinician, or other),
ai_assisted (explicit boolean), clinical (completed clinical template,
optional), and cmir (completed CMIR template, optional and B only).
Copy templates and fill all judgments and rationales explicitly.
Omit unreviewed entries; never interpret a blank template as a review.
When both reviews appear in an entry, they must have the same reviewer ID.
The clinical author must disclose AI assistance; this module validates
declared provenance, not qualifications or independence.

Use the same common arguments as above, followed by:

    score --annotations OUTPUT/annotations.json --output SCORES.json

Scores include one row for every planned attempt, including failed,
unstarted and unreviewed responses. A missing review is null, not a
failing clinical score. Validated human judgments are scored by the
existing formal evaluator and frozen response endpoint at thresholds
7, 8 and 9. The CMIR score remains separate and exploratory. The output
binds the exact journal and annotation digests. No independent reviewer
is created by this process.

## Tests and remaining gate

    .\.venv\Scripts\python.exe -m pytest -q

Tests use a synthetic fixture provider and fabricated test-only review
judgments, not actual clinical model responses. The case-weighted analysis
engine and final public execution authorization are still pending.

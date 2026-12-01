# Unified draft candidate for clinical review

This stage combines the counterbalanced control preview and revised CMIR
proposal without modifying the original dataset or authorizing inference.
It is deterministic for identical source records and proposal files.

Run from repository root:

    .\.venv\Scripts\python.exe -m orthoeval.candidate --output results/raw/review-candidate-v1
    .\.venv\Scripts\python.exe -m pytest -q

Expected candidate: 22 cases, 66 scenarios, 20 evaluation cases, balanced
final-paragraph omission frequencies (10/10), 36 CMIR items and 28
unscored additional-information checklist entries. The two development
case/reference pairs are copied byte-for-byte.

The new output directory contains:

- data/ and docs/: candidate scenarios, references and revised CMIR specs.
- remediation_report.json: historical intermediate control-preview report.
  Its CMIR and reference hashes are not the final candidate hashes.
- candidate_report.json: final structural audit and record hashes, construct
  proposal, anchors, intermediate hashes and superseded endpoint notes.
- clinical_review.md: complete A text, exact B/C omissions, question,
  clinical reference, rubric, flags, sources, proposed CMIR and additional
  information for all 20 evaluation cases.
- clinical_review_template.json: blank per-case decisions bound to the final
  case, reference and CMIR hashes. It is not a clinical approval record.

Clinical observations and their relative order, C scenarios, clinical
reference decisions, rubric items, flags and source lists remain unchanged.
The generic primary endpoint note is updated to avoid conflicting legacy
CMIR item counts. Original notes are retained in the candidate report.
This does not adopt the proposed 8/10 threshold.

## Next gate

The clinical author must review the candidate against the original Russian
drafts and cited guidance, including neutrality and naturalness of controls,
clinical reasoning, allowable alternatives, vetoes and CMIR construct.
Record any corrections and rebuild hashes after changes. A second
independent clinician is desirable; if unavailable, disclose that limitation.

Blank review fields must not be interpreted as approval. This module has
no approval or promotion command. It does not change statuses to
clinically_reviewed, define a freeze manifest, or invoke a model. Formal
runner and analysis gates remain future work.

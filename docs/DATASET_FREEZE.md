# Dataset Freeze v1.0

This is a dataset-only freeze. It does not authorize model inference or
claim independent clinical validation. The clinical author previously
agreed to the proposed edits and endpoint; exact-record approval is
a separate explicit local attestation.

## Verify and test

From the repository root, with the existing reviewed v2 candidate:

    .\.venv\Scripts\python.exe -m orthoeval.freeze check-candidate --candidate results/raw/review-candidate-v2 --expected-sha256 5e3488ad586b455f04d38a32b0964c9d05f53a4e57747878b81ea3d15848ddb2
    .\.venv\Scripts\python.exe -m pytest -q

The stated candidate hash was reported by the author's local v2 build.
Different byte representations (e.g., line endings) may produce a
different fingerprint. Do not substitute a new fingerprint without
reviewing the changed records.

## Explicit sign-off and dataset freeze

Inspect clinical_review.md and the exact records in data/, docs/ and
endpoint_policy.json of the candidate before approving. Only the clinical
author may make this attestation. Use a self-chosen, stable reviewer ID.
If any case requires changes, do not approve; revise the candidate and
review its new fingerprint instead.

    .\.venv\Scripts\python.exe -m orthoeval.freeze freeze --candidate results/raw/review-candidate-v2 --output results/raw/dataset-v1 --approve-sha256 5e3488ad586b455f04d38a32b0964c9d05f53a4e57747878b81ea3d15848ddb2 --reviewer-id YOUR_REVIEWER_ID --acknowledge-limitations

This explicit command attests approval of all 20 evaluation cases, their
references and CMIR specifications, and the endpoint policy in the exact
candidate. It also acknowledges the limitations below. It is not a
digital signature, verified identity or independent clinical review.

- No independent clinical validation.
- Full bibliographic audit incomplete.
- Residual control style and omission-position imbalance may remain.
- Synthetic curated cases; no clinical effectiveness claim.
- Dataset freeze does not authorize inference.

The tool never overwrites the candidate or an existing output directory.
The frozen output contains 65 input files, with the original approved
65 files preserved byte-for-byte under provenance/approved_candidate/.
Only evaluation-case and reference review status and superseded sign-off
notes are changed. Clinical texts, prompts, clinical reference decisions,
rubrics, flags, source lists, CMIR and endpoint policy are unchanged.
The development cases remain unchanged and excluded from evaluation.

The dataset_manifest.json records both source and frozen file hashes,
the clinical author attestation, normalized audit, and manifest digest.
Record the manifest digest independently and use it when verifying:

    .\.venv\Scripts\python.exe -m orthoeval.freeze verify --dataset results/raw/dataset-v1 --expected-manifest-sha256 YOUR_MANIFEST_SHA256

Verification detects changes relative to the recorded digests and
approved-source derivation. It does not make files physically immutable
or authenticate the reviewer. Pin the manifest fingerprint outside the
local dataset, retain the approved dataset privately, and never silently
replace it. No generated local data is committed by this module.

## Remaining experiment gate

The manifest explicitly states inference_authorized=false. Before
running evaluation models, bind this frozen dataset to the model
identities/digests, inference settings, randomized run plan, annotation
provenance and prespecified analysis. Implement and test the formal
runner and analysis gates. The current development runner is unchanged.

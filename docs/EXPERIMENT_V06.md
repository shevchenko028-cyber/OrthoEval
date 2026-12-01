# Core v0.6 — explicit experiment authorization and collection

The public experiment CLI separates authorization from execution. The
clinical author approved Dataset v1.0; the exact experimental plan must
also be explicitly approved before any live evaluation inference.

## Pinned experiment

- Dataset manifest: b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d
- Plan: ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c
- Local qwen2.5:7b, Q4_K_M, Ollama 0.40.19.
- 20 cases, 3 conditions, 3 repeats, 180 planned attempts.
- Temperature 0; seeds 42/43/44; order seed 2026; context 4096;
  output cap 2048 tokens. Repeats are not independent clinical cases.

Run tests before approval:

    .\.venv\Scripts\python.exe -m pytest -q

## Explicit authorization (no inference)

Review the exact plan, frozen endpoint and annotation policy. Acknowledge
that this is a synthetic-case study without independent clinical
validation, that all planned tasks are attempted at most once, and that
failed or missing results remain in the analysis. No selective retries.

    .\.venv\Scripts\python.exe -m orthoeval.experiment --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d --plan results/raw/evaluation-plan-v1.json --plan-sha256 ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c authorize --authorized-by YOUR_REVIEWER_ID --acknowledge-policy

This records a local attestation and its digest under
results/raw/evaluation_authorizations/. It verifies metadata without
sending a chat request. Record the printed authorization digest
independently. The envelope also records the Python package source
file hashes, Python/Pydantic versions and platform. These are local
provenance, not a verified build signature or complete hardware record.

## Run once (real inference)

Only after approval and testing, substitute the actual authorization
digest in the command below:

    .\.venv\Scripts\python.exe -m orthoeval.experiment --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d --plan results/raw/evaluation-plan-v1.json --plan-sha256 ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c run --authorization-sha256 YOUR_AUTHORIZATION_SHA

Keep the local model and software unchanged. The CLI checks the
authorization, source/runtime identity, dataset/plan and live model
before collection. The output is fixed under results/raw/evaluation_runs/
followed by the plan digest. An existing run is never overwritten or
resumed. This guard is local to this repository installation, not a
global registry or protection against deliberate file deletion.

The journal and attempts.csv preserve attempt status. On normal closure
the CLI verifies the journal and writes collection_summary.json with
counts and journal/collection digests. A nonzero exit status may reflect
ordinary failed attempts; preserve all results. In an interrupted or
hard-crash run, the collection summary may not exist; retain the original
journal and do not restart the plan. Hard-crash recovery is not implemented.

All files are local, ignored by Git. Save a separate private backup of
the approved dataset, plan, authorization, journal and their digests.
No patient care, clinical scores or independent validation are generated
by the collection command. Clinical annotation and descriptive analysis
follow the existing offline procedures. The development runner remains
unchanged.

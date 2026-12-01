# Core v0.6 — evaluation runner, preflight stage

The execution core is implemented and exercised with a synthetic fixture
provider only. The public CLI exposes metadata-only preflight. Do not
call the execution API with a real provider before the experimental plan,
annotation and analysis gates are approved and tested.

## Local preflight

The author's local plan reported:

- dataset manifest: b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d
- plan: ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c
- model: qwen2.5:7b, Q4_K_M, Ollama 0.40.19
- model digest: 845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e
- 180 planned attempts, no evaluation generations performed.

From the repository root:

    .\.venv\Scripts\python.exe -m orthoeval.evaluation_runner preflight --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d --plan results/raw/evaluation-plan-v1.json --plan-sha256 ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c
    .\.venv\Scripts\python.exe -m pytest -q

Preflight verifies the frozen dataset, reconstructs the exact plan, checks
live local model metadata and validates case/reference/prompt hashes.
No chat request is sent.

## Execution API

The execution core requires an explicit authorization record matching both
pinned digests. An attestation is not a verified identity or digital
signature. Authorization issuance and public execution remain future work.
Each planned attempt has exactly one invocation at most within a run.
Model identity is checked before and after generation; an identity or
receipt inconsistency terminates the run. Ordinary provider failures are
recorded without retry, and collection continues only if identity can
still be verified. Responses and receipts bind the run, prompt, dataset,
plan, reference and CMIR digests as applicable. The journal also records
interruption and the CSV lists unstarted tasks.

An exclusive directory named by the plan digest prevents overwrite or
repeat execution in the same output root; it is not a global registry.
There is no automatic resume, retry or selective regeneration. The JSON
journal uses file replacement, not a guarantee of durability after power
loss. Unexpected termination can leave a running attempt unresolved.
No clinical judgments or independent validation are created by the runner.

## Remaining gates

Before any live evaluation, implement and validate the annotation,
attempt/receipt verification and case-weighted analysis pipeline, including
explicit missingness, and obtain explicit approval of the exact plan.
The old development runner is unchanged. No inference is authorized by
this PR.

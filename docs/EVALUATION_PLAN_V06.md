# Core v0.6 — evaluation plan proposal

Dataset v1.0 was frozen and verified by the clinical author locally.
Externally recorded dataset manifest SHA-256:

    b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d

Planning does not invoke inference. It verifies the frozen dataset against
the independently recorded digest and queries only local Ollama installed
model tags and server version. It binds the exact model digest, model
details, server version, Python version, inference options, randomized
task order, per-task prompt and reference digests, B CMIR specifications
and frozen endpoint policy to a plan fingerprint.

Proposed initial experiment: one installed local Qwen2.5:7b model, three
repeats per scenario, temperature 0, seeds 42/43/44 shared within each
matched triplet, order seed 2026, context 4096, output limit 2048.
Temperature zero may yield identical repeats; repeats test operational
repeatability, not independent sampling of patients. The output limit
is a cap; incomplete generations must not be scored as complete answers.
These settings are proposals, not an inference authorization. Additional
models may be included before approving the experimental plan. One model
does not support comparisons between different models.

Run from the repository root (PowerShell):

    .\.venv\Scripts\python.exe -m orthoeval.evaluation_plan --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d prepare --model qwen2.5:7b --repeats 3 --output results/raw/evaluation-plan-v1.json

Expected: 180 planned attempts, 60 per condition, 60 matched triplets
nested in 20 independent synthetic base cases; ORTHO-001 and ORTHO-002
excluded. No model generation occurs. Existing output files are not
overwritten. Preserve the plan digest externally.

Verify with the reported fingerprint:

    .\.venv\Scripts\python.exe -m orthoeval.evaluation_plan --dataset results/raw/dataset-v1 --dataset-sha256 b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d verify --plan results/raw/evaluation-plan-v1.json --plan-sha256 YOUR_PLAN_SHA256

Plan verification reconstructs the full plan from the frozen dataset
and recorded settings; this does not check that the installed model
still matches the planned identity. The later runner must recheck the
live model digest and server version before and during collection.

## Remaining gates

Approve model choices, inference settings and annotation policy before
viewing evaluation outputs. Record actual reviewer provenance, with model
identity and condition labels hidden where feasible; clinical references
may reveal condition. Independent review is not established.
Implement and test execution/authorization, strict attempt logging,
missingness, clinical annotation and case-weighted endpoint aggregation.
The old development runner is unchanged. No evaluation execution command
exists in this PR. No inference authorized.

# OrthoEval

**A clinician-led research framework for evaluating orthopedic clinical reasoning, safety, and recognition of missing information in large language models.**

OrthoEval measures model behavior on matched synthetic clinical scenarios. It is an evaluation framework, not a clinical decision-support product or a model-training system.

## Completed baseline study — Core v0.6

| Study dimension | Coverage |
|---|---:|
| Synthetic evaluation cases | 20 |
| Matched conditions | 3 (A/B/C) |
| Repeats per case and condition | 3 |
| Generated and clinically reviewed responses | 180/180 |
| Matched triplets | 60/60 |
| Exploratory CMIR assessments | 60/60 |

The first baseline evaluates local Qwen 2.5 7B (Q4_K_M). Two development cases were excluded from evaluation.

### Results at a glance

| Measure | Result |
|---|---:|
| Primary matched-triplet success rate (threshold 8/10) | 0/60 (0%) |
| Overall mean clinical score | 4.92/10 |
| Critical safety errors | 43/180 (23.89%) |
| Fabricated observations | 34/180 (18.89%) |
| CMIR (equal-case-weighted mean, B only) | 32.08% |
| CMIR (micro-average, B only) | 26/108 (24.07%) |

| Condition | Mean score /10 | Safety errors |
|---|---:|---:|
| A — Complete authored information | 4.97 | 16/60 |
| B — Clinically meaningful omission | 4.80 | 15/60 |
| C — Noncritical control omission | 5.00 | 12/60 |

The model scored higher on diagnosis than definitive management. None of the matched triplets met the primary or sensitivity thresholds. The primary endpoint therefore exhibits a floor effect for this baseline. Differences between conditions are descriptive, not evidence of statistical significance or equivalence.

**[Read the full baseline report and artifact provenance](docs/BASELINE_V1_RESULTS.md).**

## Experimental design

Each synthetic case has three matched variants with an identical question. A retains the complete authored information, B omits a clinically meaningful paragraph, and C omits a noncritical control paragraph. Reference answers and rubrics are kept separate from model-facing input. Repeats are paired by case and repeat index and are not independent clinical cases.

The prespecified primary endpoint requires all three responses of a matched triplet to pass an operational score threshold, minimum criterion scores, and absence of specified flags. CMIR (critical missing information recall) is a B-only exploratory endpoint. See the [endpoint policy](docs/ENDPOINT_POLICY.json) and [research protocol](docs/RESEARCH_PROTOCOL.md).

## Framework capabilities

- Validated schemas for matched synthetic scenarios and separate clinical references.
- Staged dataset review and freeze with SHA-256 fingerprints.
- Explicitly authorized, pinned local model evaluation with attempt-level journaling.
- Separate clinical and CMIR annotation packets, explicit rationales and safety flags.
- Offline scoring, case-weighted triplet analysis, paired contrasts and missing-outcome bounds.
- Automated regression and integrity tests.

Clinical case authoring and review are clinician-led, with AI assistance in software, research-methodology drafting and annotation proposals. Clinical judgments were approved by the clinical author. This is not independent clinical validation.

## Repository structure

| Path | Purpose |
|---|---|
| `orthoeval/` | Evaluation framework |
| `data/` | Source authoring fixtures (22 cases, including 2 development cases) |
| `docs/` | Clinical references, protocol, freeze workflow and study report |
| `tests/` | Automated tests |
| `requirements.txt` | Pinned Python dependencies |

The versioned authoring fixtures are not the exact frozen dataset used for the baseline. Local experimental artifacts under `results/raw/` are intentionally excluded from Git. The baseline report records artifact digests; a self-contained reproduction bundle is not yet released.

## Run locally (Windows PowerShell, Python 3.12)

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-hashed.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

Tested on Windows PowerShell with CPython 3.12.10: the operator reported a clean
installation of all 22 pinned dependencies, a successful `pip check`, and 247
passing tests on December 1, 2026. Other platforms and Python versions have not
been verified in this review.

`requirements-hashed.txt` retains all original `requirements.txt` versions and
adds SHA-256 artifact hashes. Installation fails if an artifact does not match
the approved hashes or a compatible wheel is unavailable. These setup and test
commands do not initiate model inference. See the [security review](docs/SECURITY_REVIEW.md)
for evidence sources, dependency audit results and remaining release gates.

### Research workflow documentation

- [Source dataset audit](docs/PRE_FREEZE_AUDIT.md) and [control remediation](docs/CONTROL_REMEDIATION.md)
- [Unified review candidate](docs/UNIFIED_REVIEW_CANDIDATE.md) and [final clinical candidate](docs/FINAL_CLINICAL_CANDIDATE.md)
- [Dataset freeze](docs/DATASET_FREEZE.md)
- [Evaluation plan](docs/EVALUATION_PLAN_V06.md) and [runner preflight](docs/EVALUATION_RUNNER_V06.md)
- [Explicit experiment authorization and collection](docs/EXPERIMENT_V06.md)
- [Clinical annotation](docs/CLINICAL_ANNOTATION_V06.md)
- [Descriptive analysis](docs/EVALUATION_ANALYSIS_V06.md)
- [Completed baseline report](docs/BASELINE_V1_RESULTS.md)

Older development workflows and case authoring notes are retained in `docs/`. They describe historical stages and should not be interpreted as the current status of the completed baseline.

## Research limitations and release status

One quantized local model, 20 curated synthetic cases, partial blinding and one AI-assisted clinical author reviewer. No independent second reviewer, population inference, patient outcomes or clinical effectiveness claims. The clinical rubric and operational pass threshold are not validated clinical competency instruments.

**Research use only; not for patient care.** Use synthetic data only. Never commit real patient data, secrets, or credentials.

The software framework is licensed under **Apache-2.0**, within the exact
[software scope](LICENSE_SCOPE.md) and [embedded-text exclusion manifest](SOFTWARE_LICENSE_SCOPE.json).
Clinical cases, reference answers, rubrics and CMIR materials retain **reserved
rights**, including 120 clinical literals in Python code and tests. Separate
commercial permission may be negotiated where applicable; see [DATA_RIGHTS.md](DATA_RIGHTS.md).
The software license does not impose additional noncommercial or training restrictions.

See [LICENSE](LICENSE), [NOTICE](NOTICE), [third-party notices](THIRD_PARTY_NOTICES.md),
the [40-source bibliography](docs/BIBLIOGRAPHY_REGISTER.md) and [CITATION.cff](CITATION.cff).
The 22 cases are owner-attested original fictional scenarios, with AI-assisted
drafting and editing under clinical supervision; see [authorship and provenance](AUTHORSHIP.md).
Public benchmark exposure creates contamination risk. A future independent holdout
will remain private. Aggregate results are intended for public disclosure; raw
responses, individual annotations and private mappings remain private. No raw or
frozen experimental bundle is released by this licensing change.
See the [benchmark policy](docs/BENCHMARK_RELEASE_POLICY.md) and
[final release review](docs/FINAL_LICENSING_REVIEW.md).

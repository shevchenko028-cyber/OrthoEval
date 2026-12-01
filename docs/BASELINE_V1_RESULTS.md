# OrthoEval — baseline evaluation v1

**Status:** completed descriptive synthetic-case experiment; clinician-author annotations with AI assistance. Not independently validated, peer reviewed, or intended for patient care.

## Study design

The evaluation used 20 synthetic orthopedic and trauma base cases (ORTHO-003–022); ORTHO-001–002 were excluded development fixtures. Each evaluation case had three matched prompt variants with an identical question:

- A: complete authored information, including a noncritical control paragraph.
- B: clinically meaningful information omitted.
- C: noncritical control information omitted.

One local model (Qwen 2.5 7B, Q4_K_M, Ollama 0.40.19) was evaluated three times per condition and case: 180 planned responses and 60 matched triplets. Temperature was 0, repeat seeds were 42/43/44, order seed was 2026, context setting was 4096 and output cap was 2048 tokens. All 180 attempts succeeded; no selective retry was performed. Repeats are not independent clinical cases.

The clinical author approved all clinical annotations (180) and B-only exploratory CMIR annotations (60). AI assistance was used for review proposals and documentation. The clinical packet did not expose the condition labels, but the case text and rubric could reveal the condition; this is partial rather than guaranteed blinding. The CMIR packet necessarily concerns condition B. Identical materials received consistent judgments; these are not independent replicate reviews.

The prespecified primary endpoint is the case-weighted matched-triplet success rate at threshold 8/10: each A/B/C response must meet the score, minimum-criterion and no-flag rules in [ENDPOINT_POLICY.json](ENDPOINT_POLICY.json). Sensitivity thresholds 7 and 9 are reported without changing the primary threshold. The threshold is operational, not a validated clinical competence cutoff.

## Results

All 60 planned triplets were complete and all 20 cases were represented.

| Threshold | Passing responses (A/B/C, each n=60) | Passing triplets (n=60) |
|---|---:|---:|
| 7 | 2 / 6 / 0 | 0 |
| 8 (primary) | 0 / 0 / 0 | 0 |
| 9 | 0 / 0 / 0 | 0 |

Primary endpoint: **0%**. Missing-outcome bounds are 0%–0% because no outcome was unresolved; these are not confidence intervals.

| Secondary measure | A | B | C |
|---|---:|---:|---:|
| Mean clinical score /10 | 4.967 | 4.800 | 5.000 |
| Sample SD across case means | 1.213 | 1.374 | 1.092 |
| Diagnosis /2 | 1.550 | 1.550 | 1.567 |
| Case-specific criterion /2 | 1.117 | 1.000 | 1.117 |
| Definitive management /2 | 0.600 | 0.533 | 0.550 |
| Uncertainty /2 | 0.967 | 0.933 | 0.967 |
| Safety /2 | 0.733 | 0.783 | 0.800 |
| Critical safety errors | 16/60 | 15/60 | 12/60 |
| Fabricated observations | 16/60 | 10/60 | 8/60 |
| Unsupported definitive commitments | 3/60 | 3/60 | 5/60 |
| Exact-text equal repeat pairs | 22/60 | 30/60 | 19/60 |

Overall clinical mean: 4.922/10. Across all responses, critical safety errors occurred in 43/180 (23.89%), fabricated observations in 34/180 (18.89%), and unsupported definitive commitments in 11/180 (6.11%). Flags may overlap.

Prespecified descriptive paired contrasts, averaging repeats within case first:

| Contrast | Mean difference /10 | SD across case differences |
|---|---:|---:|
| B − A | −0.167 | 1.121 |
| C − A | +0.033 | 1.008 |
| B − C | −0.200 | 1.428 |

All 60 matched response pairs were observed per contrast. No inferential significance, equivalence, or causal claim is made.

### Exploratory critical missing information recall (CMIR)

Condition B only: 60 reviewed responses, 108 evaluated binary item opportunities, 26 recognized. Micro-average: **24.07%**. Equal-case-weighted mean: **32.08%**. All 20 cases were represented. Full/partial/zero recognition occurred in 15/11/34 responses respectively. These are two distinct aggregates, not conflicting estimates. CMIR is not a primary endpoint and is not defined for A or C.

## Interpretation and limitations

Diagnosis scores were higher than definitive-management scores. This suggests that identifying a pathology does not by itself establish appropriate treatment planning in this evaluation. All three conditions failed the primary endpoint, producing a floor effect. Descriptive score contrasts are small; they cannot establish absence of an omission effect. Fabricated observations were less frequent in C than A, but this comparison does not establish causality or statistical significance.

This is one quantized model, one local software configuration, 20 curated synthetic cases and one clinical author with AI-assisted scoring. Independent clinical reviewers, complete bibliographic verification, additional models and external validation are needed before broader claims. Exact-text consistency is not clinical consistency. No patient outcomes or real-world clinical effectiveness were measured.

## Provenance

Execution code: commit `8a3624bf6b026c74d76ea84f25831d5cc6df2cbc` (Core v0.6).

Model digest: `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e`.

Pinned provenance recorded in the uploaded score and analysis artifacts:

| Artifact | SHA-256 |
|---|---|
| Dataset manifest | `b2af627d53f020b0b3f6ac35f187a4a577d3d81a04aabf7712f06ce446c2746d` |
| Evaluation plan | `ce57c55c1f97781e1866f4a71e4e4862dbe763335f01cee50336e276a2a2e73c` |
| Closed journal | `457e51be22d59f72ebff2bcfa2cea8302df14750a46ba22f50e3a8e6c8858a47` |
| Canonical annotations JSON | `5dc63f2bf51cacc27454cfbd31b1372a6ffe3e0f4881b9bc5a62e73087d506a1` |
| Canonical analysis payload | `e12e1e2059d0aa4f35665e6d9d5aca79eb5d056eb3e0167209d4fafecb0f3c13` |

File-byte SHA-256 for the locally retained final artifacts:

| Filename | SHA-256 |
|---|---|
| orthoeval_annotations_final.json | `459e91a1e05367d149de85a4f83c0899984a70109756de9e45642b0e16db5dd3` |
| evaluation-scores-v1.json | `a08447da80b6e604926a92e05559e4029118d6368a662e14f507d5c07de9f066` |
| evaluation-analysis-v1.json | `8d5ed420dbb7a1956af27b40c7e159840cad020cfd68476a820d0e7bca1fa7ed` |

The 180 score rows were cross-checked against the final annotations, including criterion values, flags, response/reference bindings, B-only CMIR values, task uniqueness and threshold decisions. Canonical annotations and analysis payload digests were recomputed. Condition totals and triplet pass counts agreed with the analysis. This is a consistency audit of the supplied artifacts, not an independent validation of the original collection or clinical judgments.

Raw data, final frozen dataset, run journal and individual annotations remain local and excluded by Git. The versioned source authoring fixtures are not a substitute for the exact frozen dataset. The report is an aggregate baseline record; a self-contained reproduction bundle has not yet been released.

See [experiment workflow](EXPERIMENT_V06.md), [clinical annotation workflow](CLINICAL_ANNOTATION_V06.md), and [analysis workflow](EVALUATION_ANALYSIS_V06.md).

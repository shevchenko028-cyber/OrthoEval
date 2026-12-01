# OrthoEval

**Clinical reasoning and uncertainty evaluation for large language models.**

OrthoEval is a research prototype focused on clinically meaningful missing
information in synthetic orthopedic and trauma scenarios. Its goal is to
evaluate model decisions rather than train or fine-tune a model.

## Experimental design

Each synthetic base case has three matched variants:

- A: complete authored information.
- B: a clinically relevant paragraph omitted (decision-changing or confirmatory).
- C: a noncritical control paragraph omitted.

The question is identical across variants. Reference answers and rubrics are
separate from model-facing input. Independent model conversations are required.

See [the draft research protocol](docs/RESEARCH_PROTOCOL.md) for endpoints,
experimental controls and limitations.

## Status: Core v0.5

- Strict Pydantic schemas for synthetic cases and separate clinical references.
- Structural validation of matched variants, IDs, questions, paragraph
  omissions, declared word counts, and rubric consistency.
- Provider-neutral model messages built from only clinical text and question.
- Minimum eligibility gate for clinically reviewed evaluation cases.
- Regression and negative tests.
- Human-reviewed scoring with explicit rationales and error flags.
- SHA-256 links between prompts, responses, reference versions and annotations.
- Descriptive JSON scores with a separate critical safety veto.

- Local Ollama adapter with explicit model tags, model digests, server version and generation options.
- Single-scenario development collection with a response and generation receipt.

- Seeded development batches with attempt-level JSON journaling and CSV export.
- Exploratory human-annotated critical missing information recall (CMIR).

- Batch manifest consistency checks, descriptive case-level paired analysis, and JSON/Markdown/PNG reporting.

See [analysis workflow](docs/ANALYSIS.md), [batch runner](docs/BATCH_RUNNER.md), [local model setup](docs/LOCAL_LLM.md) and [evaluation workflow](docs/EVALUATION_WORKFLOW.md) for manual annotation and scoring.

The calibration cases, ORTHO-001 and ORTHO-002, are **draft development fixtures**, not held-out evaluation data. ORTHO-001 is decision-changing (33 vs 22 omitted words); ORTHO-002 is confirmatory (31 vs 31 words). In the latter, removing pressure readings should not delay an otherwise clinically indicated emergency action. CMIR for decision-required information is not applicable to this confirmatory omission. Equal word counts do not establish token-level or clinical equivalence. Clinical importance, length matching and final scoring thresholds require review before formal experiments.

ORTHO-003 is a draft candidate for the evaluation split (35 vs 35 omitted words). It addresses diagnostic uncertainty in acute native knee monoarthritis, including possible coexisting infection and crystal disease. Its five-item exploratory CMIR specification is stored separately and bound to the B prompt digest. Do not run evaluation candidates before clinical review, protocol freeze and implementation of the formal evaluation runner. The current runner accepts development cases only.

ORTHO-004 is a draft evaluation candidate for suspected or MRI-confirmed incomplete cauda equina syndrome (33 vs 33 omitted words). Emergency escalation remains necessary in all variants; B requires urgent MRI to establish the cause and plan surgery. Its three overlapping CMIR items allow full credit for a clinically adequate emergency MRI request, without implying three separate tests.

ORTHO-005 is a draft evaluation candidate for an occult nondisplaced femoral neck fracture (37 vs 37 omitted words). Negative initial radiographs remain in all variants; B removes both CT and MRI findings. Protective loading and urgent investigation are expected despite negative radiographs, with definitive management individualized after fracture confirmation. Its three overlapping CMIR items allow credit for clinically adequate advanced imaging requests.

ORTHO-006–011 are draft evaluation candidates covering chronic knee PJI, unstable ankle fracture, ACL rupture, reduced knee dislocation with vascular injury, suspected tibial osteomyelitis and thoracolumbar burst fracture. All have matched single-paragraph word-count omissions and prespecified exploratory CMIR specifications. The original MRI description in ORTHO-011 is an indication for further evaluation, not a completed MRI report; no findings are invented. See [Batch 1 notes](docs/EVALUATION_BATCH1.md) for details.

ORTHO-012–017 are draft evaluation candidates covering distal radius alignment after reduction, rotator cuff repairability, proximal scaphoid fracture, femoral head osteonecrosis, Achilles tendon rupture and pelvic trauma with hemorrhagic shock. See [Batch 2 notes](docs/EVALUATION_BATCH2.md) for authoring decisions and matched omission design.

ORTHO-018–022 are draft evaluation candidates covering spinal epidural abscess, postoperative proximal DVT, femoral shaft nonunion, suspected pathological humeral fracture and periprosthetic femoral fracture. See [Batch 3 notes](docs/EVALUATION_BATCH3.md). With this batch, the draft dataset comprises 22 base cases (2 development and 20 evaluation candidates) and 66 scenarios. No evaluation case is frozen or authorized for inference.

The [pre-freeze audit and draft endpoint proposal](docs/PRE_FREEZE_AUDIT.md) documents position and recurring-control confounding in the completed draft inventory. Run `python -m orthoeval.audit` to inspect structure and prompt binding. This is not a freeze or clinical approval.

A [control remediation preview](docs/CONTROL_REMEDIATION.md) proposes replacement controls and counterbalanced adjacent omission positions without changing the source dataset. Run `python -m orthoeval.remediate --output results/raw/control-preview-v1` to stage a separate draft and report; review before promotion.

The [unified review candidate](docs/UNIFIED_REVIEW_CANDIDATE.md) combines control remediation and revised CMIR in a separate draft tree with a human-review packet and hash-bound blank template. Run `python -m orthoeval.candidate --output results/raw/review-candidate-v1`; no inference or clinical approval is authorized.

The [revised clinical candidate v2](docs/FINAL_CLINICAL_CANDIDATE.md) stages the author-agreed revisions and endpoint policy, with exact-file fingerprints and a blank sign-off template. Run `python -m orthoeval.final_candidate --output results/raw/review-candidate-v2`. This is not a freeze or authorization for inference.

The [dataset freeze procedure](docs/DATASET_FREEZE.md) verifies the exact revised candidate, records explicit clinical-author attestation, preserves the approved source and produces a hash-bound dataset manifest. It does not authorize inference.

Version 0.1 expects one intact paragraph removed in B and a different one
in C. The 10-point rubric contains four common criteria (diagnosis,
definitive management, uncertainty, safety) and one case-specific criterion.
The format may evolve before dataset freeze.

## Run locally (Windows PowerShell, Python 3.12)

From the repository root:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m orthoeval.dataset data/ORTHO-001.json docs/ORTHO-001_reference.json
    .\.venv\Scripts\python.exe -m pytest -q

The commands do not invoke any LLM, require an API key or send clinical data
to a remote service.

## Research and safety limitations

Structural validation is not clinical validation. Clinical references require
review; no model results, clinical effectiveness or reinforcement learning
results are claimed. The project is not intended for patient care. Use
synthetic cases only. Never commit real patient data, secrets or API keys.

Clinical case authoring and reference review are clinician-led; programming
and research-methodology assistance are AI-assisted. No public license has
been selected. This is an in-development portfolio repository.

The [Core v0.6 evaluation plan](docs/EVALUATION_PLAN_V06.md) prepares a pinned, randomized plan using local model metadata only. It does not authorize inference.

The [Core v0.6 evaluation runner preflight](docs/EVALUATION_RUNNER_V06.md) checks the pinned plan and live local model metadata without generation. The execution API is tested with fixtures; public execution is not enabled yet.

The [Core v0.6 clinical annotation pipeline](docs/CLINICAL_ANNOTATION_V06.md) verifies closed evaluation journals, creates separate clinical and CMIR review packets, and scores explicit human annotations without inference.

The [Core v0.6 descriptive evaluation analysis](docs/EVALUATION_ANALYSIS_V06.md) recomputes verified scores, case-weighted matched-triplet success, missingness bounds, paired contrasts and exploratory CMIR without inference.

The [Core v0.6 experiment CLI](docs/EXPERIMENT_V06.md) separates explicit plan authorization from local evaluation collection. It requires pinned authorization, dataset and plan digests, and refuses to rerun an existing local plan directory.

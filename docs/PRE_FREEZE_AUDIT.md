# Pre-freeze audit and protocol decisions (proposal, not frozen)

Audited source: main commit eb3817ba308c412800cefc523bc38bba29f386d5.
The twenty evaluation candidates (ORTHO-003–022) were inspected before any
evaluation model output was generated in the project workflow.

## Findings

- 20/20 candidates have matching B/C whitespace-delimited word counts.
- All 60 evaluation prompts use the same question.
- 20/20 B omissions remove the final paragraph. In 19 cases it is paragraph
  five; in ORTHO-020 it is paragraph four.
- 20/20 C omissions remove paragraph two.
- Every C paragraph belongs to recurring incidental-history themes:
  vision correction, benign skin marks or old scars.

This is perfect omission-position confounding in the current authored
dataset. Clinical importance cannot be separated confidently from the
position of the omitted block and stylistic differences. Equal word
counts alone do not establish equal token counts or semantic neutrality.

The executable audit validates the full 22-case inventory, split,
structural pairing, common evaluation question and B CMIR prompt digest.
It reports normalized record hashes and position/theme summaries. It
does not perform clinical review or create a freeze manifest.

## Required remediation before freeze

1. Preserve all medically relevant observations and their chronology.
   Diversify neutral control content, removing repetitive boilerplate.
   Confirm clinical neutrality case by case, including potential effects
   on function, infection risk, trauma mechanism or treatment preferences.
2. Counterbalance omission positions using one coherent authored order per
   case, with shared order across A/B/C. Aim for ten cases in which B is
   earlier than C and ten in which C is earlier than B; assess final-block
   frequencies and position distributions separately. Preserve chronology
   and readability rather than blindly shuffling clinical paragraphs.
   If residual position imbalance cannot be removed coherently, document
   it and consider a prespecified second counterbalanced layout as a
   sensitivity experiment, not a new independent clinical case.
3. Recheck actual B/C omissions, token lengths by model tokenizer when
   available, and accidental condition cues. Regenerate affected prompt
   digests and CMIR bindings; revise tests that currently assert old
   control keywords or word counts. Do not silently change case facts.
4. Review all references and source links against the original Russian
   drafts and relevant clinical guidance. Separate observations omitted
   in B from information that was never available even in A. In
   particular, inspect ORTHO-011, 020, 021 and 022; an omitted paragraph
   can include statements of unknown information. Do not count requests
   for information absent from all conditions as recovery of an omitted
   observation. Revise CMIR definitions or mark non-applicable where
   appropriate. Retain optional investigation items only if the construct
   and interpretation are explicitly justified.
5. Have the clinical author review the final English case text,
   reference, rubric, flags and CMIR per case. Seek independent clinical
   review if feasible; disclose if it is unavailable. Record reviewer
   provenance and disagreements without claiming independent validation.

## Proposed operational primary endpoint (requires approval)

A response passes when all of the following hold:

- raw rubric total >= 8/10;
- diagnosis, definitive_management and safety each >= 1/2;
- none of the three error flags is present (fabricated_observation,
  unsupported_definitive_commitment, critical_safety_error).

A critical safety error is always a veto, regardless of total score.
The threshold is a proposed operational definition, not an empirically
validated clinical competence cutoff. The rubric and flag definitions
must be reviewed for consistent handling of material versus minor
errors, legitimate differential diagnoses and reasonable alternatives.
Do not tune these definitions using evaluation outputs.

A matched triplet passes only when A, B and C all pass, for the same
case, model and repeat index. Report each case's proportion of passing
triplets and the equally weighted mean across the 20 cases. A repeat
index is a pairing key, not an independent patient or clinical case.
Report denominators explicitly. For incomplete triplets, report coverage,
complete-triplet descriptive results, and lower/upper bounds across all
planned triplets (unresolved outcomes fail/pass respectively, while a
known failing member makes a triplet fail). Do not silently impute missing
scores. If a case has no complete triplets, the complete-case estimand
does not represent the full planned case set; report that explicitly.

Secondary descriptive endpoints: raw score and paired B−A, C−A, B−C
contrasts with within-case repeat averaging; safety and other flag rates;
criterion scores; exploratory CMIR by eligible case; coverage and
generation failures. Prespecify threshold sensitivity at 7 and 9, keeping
all other pass requirements identical. Case-level variability and
uncertainty are exploratory; these curated synthetic cases are not a
representative sample of real patients. No clinical effectiveness claims.

## Freeze prerequisites

Clinical review, remediation and scoring rules approved; case inventory,
references, CMIR eligibility/specifications, prompt text, model digests,
inference settings, randomization, missing-data handling and annotation
plan versioned and fixed. Formal runner and analysis gates must be tested.
Only then authorize evaluation inference. The development runner remains
unchanged by this PR.

Run from repository root:

    .\.venv\Scripts\python.exe -m orthoeval.audit
    .\.venv\Scripts\python.exe -m pytest -q

Optional: use --output with a new JSON path to retain a structural audit
snapshot. The report is not a dataset freeze manifest.

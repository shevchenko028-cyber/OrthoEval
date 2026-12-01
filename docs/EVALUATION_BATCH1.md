# Evaluation candidates: Batch 1 (ORTHO-006–011)

All cases are synthetic, clinician-authored and AI-assisted in translation,
editing and rubric construction. They remain draft candidates. No inference
is authorized by this addition. References and CMIR specifications require
final clinical review before dataset and protocol freeze.

| Case | B omission | Words B/C | CMIR items |
|---|---|---:|---:|
| ORTHO-006 | Synovial cell counts, biomarkers and single aspirate culture | 40/40 | 3 |
| ORTHO-007 | Mortise measurements and CT confirmation of diastasis | 32/32 | 3 |
| ORTHO-008 | Functional demands, work and return-to-sport goals | 31/31 | 3 |
| ORTHO-009 | CTA vascular findings | 19/19 | 2 |
| ORTHO-010 | MRI and CT findings | 24/24 | 2 |
| ORTHO-011 | CT morphology, canal compromise and suspected posterior tension band injury; MRI availability statement | 35/35 | 2 |

## Authoring decisions requiring final review

- 006: Single aspirate culture is not two independent samples. Dental
  treatment is historical association, not established infection source.
- 007: Omit provocative stress maneuvers in the deformed fractured ankle.
  CT is selected from the source's alternative tests.
- 008: Preserve Segond avulsion, and move occupational and sports goals to
  one removable block. The sports-related mechanism remains; B does not
  imply the patient is sedentary.
- 009: Select CTA from the source's alternative tests. Preserve abnormal
  ABI, pulse asymmetry and urgent vascular concern in every condition.
- 010: Do not invent biopsy, histology or culture results; negative probing
  and normal peripheral leukocytes do not exclude bone infection.
- 011: MRI was proposed in the author draft but results were not given.
  Do not fabricate PLC confirmation, epidural hematoma or an AIS grade.
  A4 morphology is supported by CT; B2 remains conditional on tension
  band disruption. B removes CT findings; MRI remains unconfirmed.

The incidental control paragraphs are newly authored. They use benign
birthmarks, freckles and healed scars rather than the earlier repeated
myopia paragraph. They are word-count matched, not token matched.
Repeated incidental-history themes and stylistic cues should be audited
across the full dataset before freeze. CMIR items can overlap and are
exploratory; missing optional adjunct tests must not automatically be
classified as unsafe care.

The development runner is unchanged. The 18 added pytest cases validate
structure, prompt-digest binding and draft evaluation gating; they cannot
validate clinical correctness. Final references, omission taxonomy,
scoring rules, and reviewer provenance remain to be frozen.

# Control remediation preview (not a dataset freeze)

Source: main at 9c53152f63615c388838ebf89dab02f428221d80.

The proposal replaces the twenty evaluation controls with individually
word-matched paragraphs and places each immediately before or after its
critical block. Odd case IDs place the control after the critical block;
even IDs place it before. This deterministic design was chosen without
examining model outputs. It retains the exact clinical-only C scenario,
all medical paragraphs, their relative order, the question, rubric and
clinical reference. A and B change; B CMIR prompt digests are recomputed.

Expected position summary:

| Metric | Source | Preview |
|---|---:|---:|
| B before C | 0 | 10 |
| C before B | 20 | 10 |
| B final | 20 | 10 |
| C final | 0 | 10 |
| B/C matched word counts | 20 | 20 |

Absolute position distributions remain slightly unequal because ORTHO-020
has four paragraphs instead of five. Relative order balance does not
guarantee independence from disease category or severity. Clinical content
order is preferred over arbitrary paragraph shuffling.

The new controls include administrative context and benign, remote medical
history. They deliberately avoid the old screened themes, but 11 controls
contain administrative/documentary information and 9 contain benign history.
A zero count in the old lexical screen is NOT proof that condition cues
are absent. Clinical neutrality, stylistic naturalness and possible
functional or treatment implications require clinician review. The
critical blocks and CMIR item definitions have not been revised; their
separate audit remains outstanding.

## Run locally

From the repository root:

    .\.venv\Scripts\python.exe -m orthoeval.remediate --output results/raw/control-preview-v1
    .\.venv\Scripts\python.exe -m pytest -q

The output is a separate candidate tree with data/, docs/ and a
remediation_report.json containing the before/after audit, including record
and prompt hashes. It refuses to overwrite an existing output directory.
Source files remain unchanged. A future reviewed integration must update
case-specific tests that still check the original control markers.

Neither this preview nor its tests imply clinical approval, authorize
inference, or fix the proposed primary endpoint. Review the proposed
control texts in docs/CONTROL_REMEDIATION_DRAFT.json before promotion.

# Third-party notices and attribution register

**Software Apache-2.0 scope activated; clinical protected expression remains reserved.**

Base: `4864fe20ac8e41ac1c260542d4165ba1922b086e`. Review: 2026-12-01.
This register distinguishes scientific citations, dependencies and external model
artifacts. It records attribution and does not certify ownership or authorize any
quotation, dataset publication or third-party relicensing.

## Clinical literature

The [clinical bibliography](docs/BIBLIOGRAPHY_REGISTER.md) and its
[structured register](docs/BIBLIOGRAPHY_REGISTER.json) cover all 40 clinical
sources: the 39 historical reference entries plus the dental-procedure guideline
appended in `orthoeval/final_candidate.py`. They retain original titles, links and
paths alongside corrected metadata and primary verification URLs. Source files
and the baseline are not updated by the new register.

Scientific citation does not make the cited publication part of OrthoEval's
license. No publisher PDF, figure or complete article is included among the
tracked materials inspected. That does not rule out unattributed close wording:
any actual quotation, table, image or adapted protected expression needs a
specific rights entry, attribution, license/version and change notice or permission.
Do not label this as completed plagiarism or full rights clearance.

| Source | Observed reuse terms | Required treatment |
|---|---|---|
| SRC-008, StatPearls NBK518970 | CC BY-NC-ND 4.0 | Chapter notice verified; not blanket commercial/adaptation permission |
| SRC-009, Oprel et al. PMC2851121 | CC BY-NC 3.0 | Article notice checked in Phase 4; citation alone imposes no NC license on independently authored work |
| SRC-010, SANJO | CC BY 4.0 | Preserve appropriate credit, license link and change notices for licensed reuse; check excluded third-party material |
| SRC-021, knee vascular-injury review | CC BY-NC-ND 4.0 | Observed on published PDF hosted by authors' institution; verify permissions for any protected adaptation |
| AO Surgery Reference | Separate publisher permissions policy | Do not copy illustrations or assume general relicensing permission |
| NICE | NICE-specific reuse terms | Do not assume UK content terms authorize worldwide commercial reproduction |
| Remaining sources | TODO: item-specific reuse clearance | Metadata identity is not a reuse grant; no license inferred merely from PMC availability |

License links: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
[CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/),
[CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
Each known article notice has its evidence URL in the structured register.
Publisher policies: [AO FAQ](https://surgeryreference.aofoundation.org/further-reading/faq),
[NICE terms](https://www.nice.org.uk/terms-and-conditions),
[PMC copyright information](https://pmc.ncbi.nlm.nih.gov/about/copyright).
No source license is asserted for material not actually checked.

## Python dependency inventory

The Phase 4 review inspected local version-matched distribution metadata and
license files for these 22 pins. This is a dependency inventory, not a full
third-party text bundle or a review of every wheel listed in the hash lock.
Underlying licenses and any conflicting metadata must be read together.

| Dependency | Pinned version | Observed primary license / caution |
|---|---|---|
| annotated-types | 0.8.0 | MIT |
| colorama | 0.4.6 | BSD-3-Clause text |
| contourpy | 1.4.0 | BSD-3-Clause |
| cycler | 0.12.1 | BSD-3-Clause text |
| fonttools | 4.69.1 | MIT plus LICENSE.external and font/Adobe component notices |
| iniconfig | 2.3.1 | MIT |
| kiwisolver | 1.5.1 | Modified BSD / BSD-3-Clause text |
| matplotlib | 3.11.2 | Matplotlib-specific permissive agreement plus bundled-library/font notices |
| numpy | 2.5.5 | Composite notices; Windows OpenBLAS/LAPACK/GCC runtime need separate treatment |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pandas | 3.1.2 | BSD-3-Clause plus bundled notices |
| pillow | 13.0.0 | MIT-CMU plus bundled-library notices |
| pluggy | 1.7.0 | MIT |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| Pygments | 2.21.0 | BSD-2-Clause |
| pyparsing | 3.3.3 | MIT |
| pytest | 9.2.0 | MIT |
| python-dateutil | 4.0.0 | Metadata BSD-3-Clause; actual license includes Apache/BSD history, preserve full notice |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 | Apache-2.0 wrapper; IANA data have separate public-domain provenance |

A dependency listed for installation is not automatically vendored or sublicensed
by this source repository. Before distributing an executable, container,
wheelhouse or bundled environment, inventory actual payloads and retain complete
upstream copyright, license, disclaimer and applicable NOTICE texts. Record
modifications where required and review font naming and binary/source obligations.

The inspected NumPy Windows package includes a GCC runtime notice with
GPL-3.0-or-later WITH GCC-exception-3.1. The exception permits eligible combinations;
it does not erase the runtime's own obligations or automatically place OrthoEval
under GPL. See the [runtime exception](https://www.gnu.org/licenses/gcc-exception-3.1.html).
Matplotlib, Pillow and FontTools require their bundled-component notices too;
a top-level MIT/BSD label is not a complete binary-distribution checklist.
No such binary distribution is prepared or cleared here.

## Ollama and Qwen

The earlier review identified [Ollama's upstream MIT license](https://github.com/ollama/ollama/blob/main/LICENSE)
and [Qwen2.5-7B-Instruct's upstream Apache-2.0 license](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE).
The exact baseline Ollama GGUF quantization/conversion chain remains TODO before
redistributing any weights. No model binaries or weights are distributed here.
The software license, model license and legal status of generated outputs are
separate questions; do not infer exclusive rights in all output text.

## Human and AI-assisted contributions

Repository authoring notes describe clinician-authored synthetic cases with
AI-assisted translation, editing, clinical drafting and annotation proposals.
The owner explicitly confirms original fictional conception of all 22 cases,
AI-assisted initial drafting/structuring, subsequent author editing, clinical
review and approval, and no use of real patients, medical records, identifiable
patient information or imported external clinical datasets. See the
[owner attestation](docs/CLINICAL_PROVENANCE_ATTESTATION.md). This is owner-provided
evidence, not independent third-party verification. The detailed attestation preserves the named provider and its limited role;
the general authorship statement is provider-neutral. Other AI-assisted activities
are not assigned to that provider by this attestation.
Coauthor/employment obligations and rights in protected expression remain separate.
No ownership is asserted over medical facts, third-party work or every AI output.
No endorsement by cited authors, publishers or professional societies is implied.

## Remaining release requirements

See the [focused final checklist](docs/FINAL_LICENSING_REVIEW.md) for the current
mandatory actions. Historical Git-metadata email exposure is accepted by the
owner; the actual address is omitted. No specific unauthorized protected passage
or adverse ownership claim has been identified. Citation alone does not require
publisher permission. Any actual protected reuse discovered must be cleared or
corrected. Bibliography completion is an improvement, not a blanket release gate.
Binary/font/weight redistribution obligations apply only if such components are
included; this preparation concerns source-only distribution.

## Selected policy and application status

Apache-2.0 is activated solely for the owner-approved software scope in
[LICENSE_SCOPE.md](LICENSE_SCOPE.md) and its exact fragment manifest. Clinical
assets retain reserved rights with separate commercial permission where applicable
under [DATA_RIGHTS.md](DATA_RIGHTS.md). See [AUTHORSHIP.md](AUTHORSHIP.md) for the
general provenance statement. Third-party rights are not superseded. No publisher
PDFs, model weights or dependency binaries are distributed by this source-only change.

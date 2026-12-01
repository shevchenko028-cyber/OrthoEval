# Licensing activation and final release review

Owner scope approval and activation: 2026-12-01.
Reviewed baseline: `4864fe20ac8e41ac1c260542d4165ba1922b086e`.
Branch: `docs/pre-release-licensing`. This change does not make the repository public.

## Approved and activated scope

Apache-2.0 covers owner-controlled software portions of 49 baseline files: all
46 tracked Python implementation/test files plus `.gitignore`, `requirements.txt`
and `requirements-hashed.txt`. The exact 120 clinical literals in 12 mixed files
are excluded by the owner-approved manifest. The 67 clinical assets remain
reserved rights; the 21 original Markdown documents and new policy/bibliography
prose are outside the software grant. Third-party rights remain unaffected.
See [LICENSE_SCOPE.md](../LICENSE_SCOPE.md) and the
[binding manifest](../SOFTWARE_LICENSE_SCOPE.json) for coordinates and hashes.

| Mixed file | Reserved literal spans |
|---|---:|
| `orthoeval/candidate.py` | 1 |
| `orthoeval/final_candidate.py` | 41 |
| `orthoeval/remediate.py` | 10 |
| `tests/test_final_candidate.py` | 6 |
| `tests/test_ortho002.py` | 6 |
| `tests/test_ortho003.py` | 4 |
| `tests/test_ortho004.py` | 4 |
| `tests/test_ortho005.py` | 6 |
| `tests/test_ortho_batch1.py` | 14 |
| `tests/test_ortho_batch2.py` | 15 |
| `tests/test_ortho_batch3.py` | 12 |
| `tests/test_pre_freeze_audit.py` | 1 |

No additional noncommercial, training or clinical-use conditions are imposed on
Apache software. Clinical protected expression and separate commercial permission
are governed by [DATA_RIGHTS.md](../DATA_RIGHTS.md). Public benchmark exposure and
contamination risk are acknowledged; a future independent holdout remains private.
Aggregate results may be public; raw responses, individual annotations and private
mappings remain private. No raw/frozen run bundle or model weights are included.

## Final document inventory

| Document | Purpose |
|---|---|
| [LICENSE](../LICENSE) | Canonical unmodified Apache-2.0 text |
| [NOTICE](../NOTICE) | Copyright owner and scoped license notice |
| [LICENSE_SCOPE.md](../LICENSE_SCOPE.md) | Active software scope |
| [SOFTWARE_LICENSE_SCOPE.json](../SOFTWARE_LICENSE_SCOPE.json) | 137 baseline file bindings and exact exclusions |
| [DATA_RIGHTS.md](../DATA_RIGHTS.md) | Reserved clinical and private artifact policy |
| [AUTHORSHIP.md](../AUTHORSHIP.md) | Human authorship and provider-neutral AI-assistance statement |
| [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) | Literature, dependency and model rights inventory |
| [CITATION.cff](../CITATION.cff) | Schema-validated scoped software citation metadata |
| [BIBLIOGRAPHY_REGISTER.md](BIBLIOGRAPHY_REGISTER.md) | Human-readable 40-source register |
| [BIBLIOGRAPHY_REGISTER.json](BIBLIOGRAPHY_REGISTER.json) | Corrected metadata, source evidence and explicit unknowns |
| [CLINICAL_PROVENANCE_ATTESTATION.md](CLINICAL_PROVENANCE_ATTESTATION.md) | Detailed owner-attested original fictional-case provenance |
| [BENCHMARK_RELEASE_POLICY.md](BENCHMARK_RELEASE_POLICY.md) | Public benchmark/private independent holdout policy |
| [LICENSING_VALIDATION.json](LICENSING_VALIDATION.json) | Agent-executed validation receipt and limitations |
| This document | Consolidated licensing and release review |

Five temporary proposal/review/heuristic inventory files were consolidated into
these final documents and excluded from the publication tree. Their working
copies were retained outside the repository. They were never baseline tracked
files. README now links the active policies. All 136 other original tracked
files remain byte-identical; no clinical/scoring/baseline artifact changed.

## Verification

- LICENSE matches Apache upstream Git blob
  `261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`; canonical wording is unchanged.
- All 137 baseline file bindings and 120 literal source/value hashes verified.
- CITATION.cff passes the official CFF 1.2.0 schema using isolated fastjsonschema
  2.21.2. Its Apache-2.0 field is explicitly scoped by the citation message. The
  previous base-commit field was removed to avoid implying licensing was already
  applied to that earlier commit. No DOI, ORCID, version or personal email invented.
- Complete offline suite: **247 passed in 20.81s**, Python 3.12.10. Network
  connections were blocked; external processes blocked except the exact Windows
  version metadata command. The initial overbroad guard blocked that command,
  causing six failures (241 passed); the corrected guard rerun passed without
  product-code changes. No model inference occurred.
- Final document JSON, relative links, whitespace and sensitive-pattern checks
  passed; no personal email, local absolute path or recognized secret pattern
  found in the changed publication documents. Pattern checks are not a proof of
  absence of every sensitive value. `git diff --check` passed.

The owner attests original fictional conception of all 22 clinical cases, with
AI-assisted drafting/editing and subsequent human clinical review and approval.
The detailed record preserves the named provider's initial role. This remains
owner evidence, not independent third-party verification. No specific unauthorized
protected passage or adverse ownership claim has been identified. Citation
verification alone is not a permission grant or full-text similarity clearance.

## Focused GitHub-side privacy review

Authenticated GitHub reads on 2026-12-01 found 25 closed PRs, zero standalone
issues, zero issue comments, zero inline review comments and zero review
submissions across all 25 PRs. PR descriptions contain development summaries,
not raw experimental responses or individual annotations; no body attachment
links were found. All 51 advertised refs (26 branch heads and 25 PR heads) point
into the already locally audited reachable history. No extra server-only head
was found. There are no releases and the Actions listing reports zero runs.
The repository remains private; no settings were changed.

Direct repository-wide Actions artifact enumeration is unsupported by the
connector. The fallback browser is unauthenticated and cannot inspect this
private repository. Therefore an owner check for retained/orphaned artifacts
outside the empty run listing remains a concrete privacy coverage gap. No
positive private-artifact finding was observed. Deleted/non-advertised GitHub
objects and backend retention are not enumerable through these interfaces.

Historical-email disclosure through existing Git metadata is explicitly accepted
by the owner. History is preserved; the address is not reproduced here. New
local commits use GitHub noreply for both author and committer.

## Remaining release gates and transport limitation

1. Owner confirmation that no retained/orphaned Actions artifacts contain private
   responses, annotations or mappings closes the remaining artifact-inventory gap.
2. The local Git client cannot resolve GitHub. The connected service can read the
   repository but its commit endpoint cannot explicitly set the required noreply
   identity. Do not create a replacement remote commit under another identity.
   Publishing the verified local commit requires a working authenticated Git
   transport; draft-PR creation then uses the existing branch against main.
3. Review/merge and any later public-release execution remain owner actions;
   this task does not merge or change visibility. No full public-release security
   sign-off is asserted while the artifact inventory gap remains.

Nonessential bibliography fields, optional independent legal/similarity review,
and extracting clinical literals from mixed files are future improvements, not
identified source-release blockers. Binary/font/model notices become mandatory
only if those components are actually redistributed. Any actual conflicting
rights discovered must be resolved for the affected material before publication.

# Clinical materials and research artifact rights

**Owner-approved reserved-rights policy, effective 2026-12-01.**
Software licensing is activated only within LICENSE_SCOPE.md; this document does not execute a public release.

Yury Shevchenko is the confirmed author and copyright holder of original
human-authored contributions. Protected clinical expression is reserved;
separate commercial licensing permission may be negotiated where the owner
holds the necessary rights. This is not an open-data or CC license.

## Materials and disclosure policy

| Material | Intended disclosure | Reuse/license treatment |
|---|---|---|
| Current 22 synthetic cases and their A/B/C variants | Public benchmark release intended, subject to release gates | Reserved protected expression |
| Reference answers, clinical rubrics and CMIR materials | Public current benchmark materials intended | Reserved protected expression; no automatic Apache grant |
| Embedded clinical expressions in Python/tests | In existing source; exact scope owner-approved | Exact exclusions listed in SOFTWARE_LICENSE_SCOPE.json |
| Aggregate research results | Public | No ownership claimed over facts; protected report prose has no additional open-content grant here |
| Raw model responses | Private | No release or software-license inclusion |
| Individual annotations and private mappings | Private | No release or software-license inclusion |
| Future independent holdout | Private | Access-controlled and separate from public Git |
| Exact frozen dataset, manifests and run bundle | No new bundle release authorized | Separate artifact review required; recorded provenance stays unchanged |

The covered clinical material includes `data/ORTHO-*.json`,
`docs/ORTHO-*_reference.json`, `docs/ORTHO-*_cmir.json`, clinical design/rubric
assets and the precisely listed embedded expressions. Bibliographic metadata,
medical facts, methods, generic labels and public-domain material do not become
exclusive property merely because they appear in these files.

Public visibility permits reading; it is not a blanket permission to train,
fine-tune, redistribute or commercially exploit protected expression. Any
requested permission must identify the version, use and rights the owner can
actually grant. No contract is assumed to bind every reader just because this
Markdown file is public; applicable statutory rights and exceptions remain intact.
Do not imply a universal legally enforceable prohibition on every form of training.

## Separate commercial permission

Commercial licensing of owner-controlled clinical expression is available for
separate consideration, not automatically granted here. Terms would need to
specify the assets, authorized activities, redistribution, recipient access,
attribution, privacy, retention and any training/evaluation scope. No pricing,
contact address or preapproved agreement is invented. Third-party expression
cannot be licensed on another rightsholder's behalf.

## Provenance and authorship

The 22 cases are owner-attested original fictional scenarios conceived by
Yury Shevchenko, MD, with AI-assisted drafting and editing under clinical
supervision. The author edited, clinically reviewed and approved the materials.
No real patients, medical records or identifiable patient information were used;
no external clinical dataset was imported. This is owner-attested, not independent
third-party verification. See [AUTHORSHIP.md](AUTHORSHIP.md) and the detailed
[attestation](docs/CLINICAL_PROVENANCE_ATTESTATION.md).

This does not claim exclusive copyright in every AI-generated element, clinical
fact or third-party wording. Source-specific quotation/adaptation clearance,
other contribution/employment rights and applicable service terms remain separate.

## Preservation and benchmark limits

The public current benchmark may become contaminated by exposure. That risk is
acknowledged; actual training membership is not asserted. A future independent
holdout will stay private. See the [benchmark policy](docs/BENCHMARK_RELEASE_POLICY.md).
All historical cases, references, scoring criteria, baseline results, recorded
hashes and experimental provenance are preserved. Bibliographic corrections live
only in the separate register and do not retroactively change baseline v1.

Apache-2.0 applies only to the owner-approved software scope in LICENSE_SCOPE.md. It does
not extend to clinical materials by proximity in the repository. The owner accepts public disclosure of the historical email already present in existing Git commit metadata. Preserve original history; use GitHub noreply for future commits. The actual historical address is not reproduced in documentation.

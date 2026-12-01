# Benchmark disclosure and holdout policy

**Owner-approved policy; release execution is not authorized by this document.**

The current benchmark is intended for public release with an explicit
acknowledgment of exposure and contamination risk. The future independent
holdout is private. Aggregate research results are public; raw responses,
individual annotations and private mappings remain private. Licensing boundaries
are stated in [DATA_RIGHTS.md](../DATA_RIGHTS.md).

## Current benchmark

The reviewed source includes 22 fictional cases and 66 A/B/C variants.
ORTHO-001–002 are development cases; ORTHO-003–022 are the 20 baseline evaluation
cases. References, rubrics, 20 case-specific CMIR files and clinical excerpts in
source/tests are also present. Publishing them makes those materials observable.
Keeping an exact frozen bundle private does not preserve secrecy of equivalent
visible cases. Public exposure is a contamination risk, not proof that a specific
model trained on any case. Reports must distinguish exposure from measured
training membership and avoid claims of perpetual unseen-test status.

No file is removed, relabeled, regenerated or rehashed to implement this policy.
Baseline v1 remains an historical experiment with its existing fingerprints,
results and provenance. The intended public release does not authorize upload
of the exact frozen bundle or any private run/annotation artifacts.

## Future independent private holdout

- Independently author new fictional cases with documented rights/provenance;
  do not rely on light rewrites of the public benchmark for independence.
- Keep cases, reference answers and case-specific scoring material outside public
  Git, package fixtures, PRs, issues, CI logs/artifacts and unrestricted attachments.
- Separate the public software harness from access-controlled evaluation assets.
  Any external AI-service use needs a separate confidentiality/data-use decision.
- Prespecify evaluation/analysis, document access and exposure, and freeze private
  fingerprints before authorized evaluation. Hashes aid integrity, not secrecy.
- Use generic synthetic fixtures in public tests. Avoid leaking exact holdout
  text through assertions, patches, answer fragments or guessable fingerprints.
- Record exposure declarations and retire/rotate compromised cases. Any later
  reproducibility package requires its own privacy and rights review.

Licensing is not a technical confidentiality control. The Apache software
license remains standard; clinical permissions and any access agreement are
separate. Repository visibility, release timing and public-release sign-off
remain separate decisions and are not changed by this preparation task.

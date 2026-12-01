# Software licensing scope

Owner-approved and activated 2026-12-01. Copyright holder of original
human-authored contributions: Yury Shevchenko.
Reviewed base: `4864fe20ac8e41ac1c260542d4165ba1922b086e`.

The software portions explicitly designated below are the Work licensed under
the Apache License, Version 2.0, in [LICENSE](LICENSE). See [NOTICE](NOTICE).
This is not a blanket grant for every file in this repository.

## Exact scope

The [binding manifest](SOFTWARE_LICENSE_SCOPE.json) identifies all 137 baseline
files by Git blob and SHA-256 and all 120 reserved clinical literal spans by
exact coordinates and hashes. The owner approved this manifest and its exclusions.

| Partition | Files | Treatment |
|---|---:|---|
| All tracked Python implementation/tests, plus three configuration/requirements files | 49 | Apache-2.0 for owner-controlled software portions, excluding listed clinical spans |
| Clinical JSON, cases, references, rubrics, CMIR and design assets | 67 | Reserved protected clinical expression under DATA_RIGHTS.md |
| Original Markdown documents, including aggregate reports | 21 | Separate rights; outside the Apache software grant |

The 49 software files are all 46 tracked `orthoeval/*.py` and `tests/*.py` files,
`.gitignore`, `requirements.txt` and `requirements-hashed.txt` at the reviewed base.
Third-party dependencies retain their own licenses. Newly added policy documents
and bibliography prose are outside the software grant. Standard third-party
license texts retain their existing terms. README licensing edits do not expand
the grant to research prose or change the software blob bindings.

## Mixed files and embedded clinical text

120 exact literals in 12 Python/test files are excluded: clinical prompts and
reference prose, management/design additions and case-derived test excerpts.
Their start/end lines, UTF-8 byte columns (exclusive end), source-span SHA-256
and decoded-literal SHA-256 bind them to the baseline Git blobs, independently
of Windows checkout line endings. The manifest, rather than a line-range summary,
controls the boundaries. The remaining implementation and generic test mechanics
are licensed software. No blanket Apache header overrides these exclusions.

Loading or emitting reserved clinical text does not relicense it. Medical facts,
methods, numbers, identifiers and short generic terms are not claimed as exclusive
property. The Apache software license has no additional noncommercial, training
or clinical-use restriction; clinical rights are separately described in
[DATA_RIGHTS.md](DATA_RIGHTS.md). No original code or clinical data was refactored.

This manifest binds the reviewed software versions. Future edits or new files
must identify their licensing scope explicitly; it does not silently designate
new clinical expression as Apache-licensed. Existing Apache grants remain intact.

## Other materials

Aggregate results are intended for public disclosure; facts are unclaimed and
protected report prose has no additional open-content grant. Raw responses,
individual annotations, private mappings and the future independent holdout
remain private. No frozen/raw experimental bundle or model weights are published
by this license activation. See [benchmark policy](docs/BENCHMARK_RELEASE_POLICY.md),
[authorship](AUTHORSHIP.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

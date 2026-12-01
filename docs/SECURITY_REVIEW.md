# Pre-release security and privacy review

Review date: 2026-12-01.

Base commit: `0693c484d9d688deddac207611e0791d410d4fe8`.

Branch: `security/pre-release-hardening`, created directly from the base in an
isolated working copy. The original checkout and its raw experimental artifacts
were not changed. Only tracked files and Git metadata were copied initially.

## Release assessment: INCOMPLETE

Phase 3 dependency and installation verification was completed manually by the
operator after the agent encountered package-index DNS failures. The reported
results are attributed below; they are not represented as agent-executed audits.
Local ignore checks and lock-file comparisons were executed by the agent.
GitHub-side review, privacy decisions and licensing remain release gates.
This document is not complete public-release security sign-off.

No clinical data, references, rubrics, endpoint policy, frozen dataset artifacts,
experimental results or original dependency pins were changed. No model
inference, history rewrite, raw artifact publication, merge or visibility change
was performed as part of this hardening work. Historical personal email
addresses and local absolute paths are deliberately omitted.

## Changes

- `.gitignore`: credential directories and authentication files, private-key
  containers, local databases and SQLite sidecars, backups, editor temporary
  files, additional virtual environments and designated private research outputs.
- Exact versioned exclusion `/prepare_ortho002_reviews.py`: a local batch-specific
  annotation helper previously excluded only through `.git/info/exclude`.
- `requirements-hashed.txt`: generated artifact hashes for the unchanged 22 pins.
- `README.md`: hash-verified wheel installation and tested platform information.
- This review records evidence and remaining gates.

No broad JSON/CSV or research directory exclusions were added. Legitimate
clinical fixtures, references, CMIR definitions and tests remain versioned.
Ignore rules do not remove tracked/history objects and can be overridden with
`git add -f`. Future legitimate key/database fixtures need a reviewed exception.

## Evidence executed by the agent

| Check | Result |
|---|---|
| Sensitive-path ignore probes | 43/43 passed |
| Public-path probes, including `.env.example` and research fixtures | 11/11 passed |
| Original tracked files matched by ignore rules | 0/135 |
| Earlier guarded offline test suite | 247 passed in 19.48 seconds |
| Earlier existing-environment `pip check` | No broken requirements found |
| Original pins versus hashed requirements | All 22 exact versions match; no additional or missing packages |
| SHA-256 syntax and presence | All 22 package entries have hashes; 704 hashes in total |
| Original `requirements.txt` versus base | Unchanged |

The earlier agent-run tests used the existing CPython 3.12.10 project environment,
not a clean installation. Socket connections and child processes were blocked
in that test process after initializing Windows platform metadata. The providers
used by these tests are mocks. Earlier harness issues involving long temporary
paths and platform initialization were resolved without application/test edits.
Local diagnostic outputs under ignored `reports/local/security/` are not public
release artifacts. The original history-wide audit was not repeated in full.

The lock comparison checks normalized package names, exact versions, unique
entries, SHA-256 syntax and hash presence. It does not independently authenticate
each hash against PyPI; successful artifact installation is operator evidence.

## Operator-provided external verification

Source: the repository operator's report in this review conversation, dated
December 1, 2026, for manual commands in Windows PowerShell in the same working
copy. Raw command transcripts were not supplied for independent review.

| Check | Operator-reported result |
|---|---|
| Python | CPython 3.12.10 |
| Audit tooling | pip-audit 2.10.1; pip-tools 7.7.0 |
| Original requirements vulnerability audit | No known vulnerabilities found; exit code 0 |
| Hash lock generation | Completed successfully |
| Hashed requirements vulnerability audit | No known vulnerabilities found |
| Clean Python 3.12 virtual environment | Created |
| Installation | All 22 dependencies installed with `--require-hashes --only-binary=:all:` |
| Clean-environment `pip check` | No broken requirements found |
| Full clean-environment pytest suite | 247 passed in 15.81 seconds |
| Original requirements diff | Empty |
| Tracked/ignored intersection | Empty |

The agent did not rerun external package or advisory queries in this follow-up.
The previously recorded DNS blocker is superseded by these operator-provided
results, not by an independently observed network recovery. No dependency
upgrade or automatic vulnerability fix was made. The generated lock header and
package entries were inspected locally by the agent.

No known vulnerabilities found means no matches reported by the audit at that
time; it does not establish freedom from undisclosed vulnerabilities or malicious
packages. The advisory service, complete invocation options and raw audit output
were not independently supplied. An audit that skips packages or fails resolution
must not be treated as a pass. Future verification should retain tool versions,
service identity, timestamps, audit coverage and exit codes locally.

## Installation and repeat verification

Tested scope: Windows PowerShell and CPython 3.12.10, based on operator evidence.
Other platforms, architectures and Python versions remain unverified. SHA-256
hashes pin approved artifact identities, not their security. Wheel-only installs
fail if no compatible wheel is available; do not silently fall back to a source
build or an unhashed install.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-hashed.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

For a fresh advisory audit using separately prepared tooling:

```powershell
.\.venv-security\Scripts\python.exe -m pip_audit --disable-pip --no-deps --strict -r requirements.txt
.\.venv-security\Scripts\python.exe -m pip_audit --disable-pip --no-deps --strict -r requirements-hashed.txt
```

`--no-deps` audits only the listed packages. Confirm dependency closure when
refreshing the lock; a successful `pip check` checks environment consistency,
not package security. Query only public package/advisory services; never upload
repository contents or raw experiments. Report findings before changing pins.

```powershell
git check-ignore -v --no-index -- .env .env.production .venv/probe results/raw/probe.json secrets/probe.json probe.pem probe.sqlite3 probe.bak private_mapping.json prepare_ortho002_reviews.py
git ls-files -ci --exclude-standard
git diff --check
```

Sensitive probes should match. The tracked/ignored intersection must be empty.
Public fixtures and `.env.example` must remain unignored. No sensitive dummy
files need to be created to perform these checks.

## Remaining release gates

1. TODO: Complete the GitHub-side review or explicitly accept documented gaps:
   open/closed/merged PR content, reviews, attachments, diffs and PR refs; issues,
   discussions, wiki and revisions; advertised branches, tags and notes; Actions
   workflows, historical runs, logs, summaries, artifacts and caches; draft and
   published releases/assets; Pages, deployments, packages, container layers and
   accessible forks. Identify inaccessible server-retained objects separately.
2. TODO: Review collaborators, teams, pending invitations, deploy keys, GitHub
   Apps, webhooks, Actions/environment secrets and variables, runners, rulesets,
   bypass permissions, force-push policy, token permissions, fork approvals and
   available secret/dependency security alerts. No GitHub-side clearance is implied
   by a successful push, local checks or draft pull request.
3. TODO: Record the owner's decision on historical personal email disclosure.
   Future noreply settings do not erase prior metadata; `.mailmap` is not erasure.
   No history rewrite is authorized by this report.
4. TODO: Confirm synthetic-case provenance and absence of real patient identifiers.
   The preceding base-commit audit found no confirmed secrets or PHI in available
   local Git objects, but synthetic labels and negative scans do not prove origin.
5. TODO: Complete public licensing and data/reference-rights review. The absence
   of a selected public license remains separate from this security hardening.
6. TODO: Review the final commit and draft PR, repeat relevant checks if changes
   are introduced, and obtain a separate public-release decision. Do not merge
   or change repository visibility as part of this task.

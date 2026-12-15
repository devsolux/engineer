# Local-first CI and security — 2026-12-15

## Policy

CI, tests, security scans, and scheduled checks run on the maintainer's host.
GitHub Actions is reserved for tag-push or manual releases. Such a workflow
starts read-only, serializes through a concurrency group, and pins every action
to a full commit SHA. `scripts/check-workflow-policy.py` enforces this inside
`make validate`; `scripts/test-workflow-policy.sh` covers 25 fixture cases.

## Audit before the change

| Item | Finding | Action |
|---|---|---|
| `.github/workflows/validate.yml` | `workflow_dispatch` only; read-only token, concurrency group, SHA-pinned actions. A four-lane matrix (Ubuntu with Python 3.10, TypeScript 5.8.3, Node 24; Ubuntu with 3.13, 7.0.2, Node 24; Ubuntu with 3.13, 7.0.2, Node 26; macOS with 3.13, 7.0.2, Node 24) ran `make check`, `make test`, `make verify-build`, and `make package`. actionlint 1.7.12: no findings. zizmor 1.33.1 `--offline`: one low `adhoc-packages` finding (TypeScript installed outside a lockfile) and two suppressed. | Deleted: pure CI. Every step was already a Make target and now runs as `make ci`. |
| `.github/dependabot.yml` | Absent. | The policy check rejects a future Dependabot configuration. |
| Releases | `make github-release` publishes with `gh release create` from the local checkout. | No release workflow is needed, so GitHub Actions is unused. |

## Tools observed

gitleaks 8.30.1; trivy 0.77.0 (vulnerability DB updated 2026-12-14 19:30 UTC);
actionlint 1.7.12; zizmor 1.33.1; act 0.2.99; pre-commit 4.7.0, whose bundled
Python 3.15.3 carries the pinned PyYAML 6.0.4 and served as `PYTHON` for these
runs. The Docker client is installed but its daemon was not running. `tsc` is
not installed.

## Baseline scans

- `gitleaks detect` over 20 commits (about 8.6 MB) reported four `generic-api-key`
  findings: two values, each in canonical source and its generated plugin copy.
  One is the base64 form of an `example.invalid` URL in the leak-gate fixture
  `scripts/test-oss-leaks.sh`. The other is the sample idempotency key
  `ack_fixture_001`. `.gitleaks.toml` allowlists each exact value only in its own
  file. A negative control with the same values in other paths still reported both.
- `trivy fs .` does not recognize `requirements-dev.txt` by default and reported no
  language files. With `--file-patterns 'pip:requirements-dev\.txt'` it scanned
  PyYAML 6.0.4: no vulnerabilities and no secrets.
- Clean `HEAD` (`b1e62ee`) before any edit: `make check` and `make verify-build`
  passed; `make test JOBS=4` passed 54 of 56 suites. `test-csp-reporting.sh` and
  `test-playwright-template.sh` failed because `tsc` is unavailable.

## Verification after the change

- `make lint` and `make check` passed. `make validate` now reports both
  "All shell and Python fixtures are discovered through make ci and the pre-push
  hook" and "Workflow policy: ok (no workflows; GitHub Actions unused)".
- `make fixtures` rebound two reviewed drifts and changed only hash values in five
  illustrative skill-eval samples under `templates/agentic/`. The canonical bundle went from
  `159d351fbb0f` to `231e7c158c42` (script and doc edits). The eval bank went from
  `f7efdba688ea` to `7ec528b7b39f`: eval 160 listed the deleted workflow as
  context, and now lists `Makefile`, which runs the same suites through `make ci`.
- `make build` and `make verify-build` passed.
- `make test JOBS=4`: 55 of 57 suites passed, including the new
  `test-workflow-policy.sh` (25 cases) and the updated `test-action-runtime-pins.sh`.
  The two `tsc` failures from the baseline remain. Two earlier runs at the 180 s
  default timed out `test-repo-validation.sh` while an unrelated `rustc` build kept
  the load average between 15 and 19 on 10 cores; every suite was 4 to 16 times
  slower. The suite passed in 61.4 s alone and in 59.5 s with
  `TEST_TIMEOUT=600` once the load fell. The baseline took 67.3 s.
- `make security` passed: gitleaks found no leaks in 20 commits; trivy found no
  vulnerabilities in `requirements-dev.txt`; no workflow remained to lint.
- `pre-commit validate-config` passed. With an isolated `PRE_COMMIT_HOME`,
  `pre-commit run --hook-stage pre-commit --all-files` passed both pre-commit hooks.
- A policy-compliant sample release workflow, kept outside the repository, passed
  `check-workflow-policy.py`, actionlint, and zizmor `--offline` with no findings.

## Not verified

- `act` and `trivy image`: the Docker daemon was not running. No workflow or
  image remains to simulate or scan.
- The Git hooks (`make hooks`) and the launchd agent (`make schedule-audit`) were
  not installed, because both change local state. `pre-commit validate-config`
  passed. The plist rendered and passed `plutil -lint` in a scratch home
  directory; its `launchctl` steps did not run.
- `make audit` refreshes the trivy DB over the network and was not run.
- The Linux, Python 3.10 and 3.13, TypeScript 7.0.2, and Node 26 combinations
  from the removed matrix no longer run anywhere.

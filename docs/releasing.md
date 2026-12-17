# Release procedure

1. Review source changes, threat boundaries, and dependency evidence. Update the
   single `SKILL.md` version and the version headers in `docs/README.md` and
   `docs/modules.md`. In `CHANGELOG.md` (Keep a Changelog 1.1.0), move the
   `[Unreleased]` entries under a new `## [<version>] - <YYYY-MM-DD>` heading,
   add its `[<version>]` compare link, and point `[Unreleased]` at the new tag.
   `make validate` runs `scripts/check-changelog.py`, which fails unless the
   newest release matches `SKILL.md`. Do not redate research notes without
   rechecking their sources. Run `python3 scripts/report-module-currency.py`: every
   module past its review cadence is re-verified against primary sources (then redated)
   or listed as past-due in the dated verification ledger — never redated blind.
2. Rebind only reviewed illustrative fixtures (`make fixtures`), then run
   `make build` and review the generated `plugins/engineer/` diff.
3. Run `make release-check` (`make ci` and `make security`: `check`, `test`,
   `verify-build`, gitleaks, trivy, and workflow linters). Review failures rather
   than loosening assertions. Run `make audit` first if the trivy DB is stale.
4. With the Claude CLI available, run `make host-validate` (strict manifest
   validation). Install from the local checkout into a disposable host profile,
   invoke a read-only workflow, update, and remove it. Record host version, OS,
   and observed results in a dated verification ledger.
5. Run `make dist` and review the plugin ZIP and its checksum in `dist/`. This must
   happen before `make release`, which refuses to run without that ZIP.
6. Publish only after explicit authorization:
   - first publication: `make github-bootstrap` (runs the gates, creates the
     public `devsolux/engineer` repository, and pushes `main`);
   - later changes: `make github-push GITHUB_COMMIT_MSG='…'`, which commits and
     pushes `main`;
   - tagged release: `make release`. It requires a clean `main` equal to
     `origin/main`, a `## [<version>] - <date>` CHANGELOG section, an empty
     `[Unreleased]` section, and no existing `v<version>` release. It reruns
     `make release-check`, rebuilds `dist/`, stops unless the rebuilt ZIP
     matches the reviewed one byte for byte, and then uploads the ZIP and its
     checksum with the CHANGELOG section as notes.
7. After publishing, install from GitHub with the commands in the README and
   confirm both hosts resolve `engineer@devsolux-engineer` at the new version, and
   that `git ls-remote --tags origin` lists `v<version>`; record both in the ledger.

Version is read from `SKILL.md`. The ZIP has sorted paths, fixed timestamps, explicit
file modes, no symlinks, and a SHA-256 sidecar. Rebuilding identical input should
produce identical bytes in the same Python/zlib toolchain; do not claim compressed
byte equivalence across untested zlib versions. The hash verifies transfer
integrity, not identity or trust. Sign or pin a reviewed release through your
supply-chain policy if required.

The installable ZIP has plugin metadata at its root. The Git repository also
includes the marketplace catalogs. `make dist` also builds a separate local
DeepSeek Harness tarball with its own checksum. It contains the same skills
and a DSH bundle manifest and patch. `make release` uploads only the plugin ZIP
and its checksum. There is no DSH registry publication configured.

## Host smoke acceptance

Both hosts must discover `engineer` in `devsolux-engineer`, load the same canonical
skill, preserve user approvals, and complete the chosen read-only task. A second
install or update must not duplicate tools or overwrite unrelated state. Validate
in the intended desktop or CLI surface, not merely in a manifest parser. Offline
fixture success does not waive these checks.

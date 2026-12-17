# Contributing

Read `AGENTS.md`, `SKILL.md`, and the relevant references before making changes.
Edit canonical source, not `plugins/engineer/`. Keep one owner per responsibility:
host reasoning; skill routing; deterministic validation; host-specific packaging.

Preserve existing user edits. Do not introduce network/model calls into offline
checks. Never suppress failed verification or re-label illustrative evidence as
captured execution. Add a regression test named `scripts/test-*.py` or
`scripts/test-*.sh`; the runner discovers both automatically.

```bash
make lint
make fixtures    # only after reviewing intended source/fixture changes
make check
make test
make build
make verify-build
make dist
make ci && make security   # the complete local CI; there is no hosted CI
```

GitHub Actions runs only tag or manual releases. Do not add workflows triggered
by branch pushes, pull requests, schedules, or Dependabot; `make check` rejects
them. Run `make hooks` once so the pre-push hook runs `make ci` and
`make security` before anything reaches GitHub.

Review generated diffs and the SHA-256 output. Record user-visible changes in
[CHANGELOG.md](CHANGELOG.md) under `## [Unreleased]`, grouped by the Keep a
Changelog change types; `make check` validates the format. Keep release version
in SKILL.md metadata and synchronize documentation headers. Reference modules
carry `Last verified` and `Review cadence`: monthly only for host-version modules,
6 months for version-insensitive ones, 2–3 months otherwise; a lapsed module is
re-verified or recorded as past-due in the release ledger, never redated blind
(`python3 scripts/report-module-currency.py`). Avoid floating executable
package commands and Action revisions. Dependency upgrades require explicit pins,
primary-source verification, and a passing compatible test environment.

Tests can create isolated temporary Git repositories; they must never commit,
push, install into the real home directory, or call an authenticated model host.
Build/check targets must not publish or install plugins. Report actual commands,
results, and limitations with the change. See [release procedure](docs/releasing.md).

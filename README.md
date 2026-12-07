# Engineer

**Version 1.4.0 · Repository `devsolux/engineer` · Plugin `engineer` · Marketplace `devsolux-engineer`**

A reusable full-stack engineering skill: inspect the existing project, select a
focused workflow, make the smallest coherent change, and verify the result.
The host supplies reasoning and tool permissions. Local scripts supply bounded,
deterministic checks. There is no daemon, second model, or MCP server to deploy.

## Contents

- [Installation](#installation)
  - [Claude Code](#claude-code)
  - [Codex CLI](#codex-cli)
  - [Antigravity CLI](#antigravity-cli)
  - [DeepSeek Harness Desktop](#deepseek-harness-desktop)
  - [Other hosts](#other-hosts)
- [Build and verify](#build-and-verify)
- [Repository layout](#repository-layout)

## Installation

Choose the section for your host. The marketplace install ID for Claude Code
and Codex CLI is `engineer@devsolux-engineer`.

### Claude Code

Use Claude Code with the `claude plugin` commands. Version 2.1.282 has prior
isolated install evidence and passed strict validation for this checkout.
The catalog on GitHub points to the bundled plugin.

```bash
claude plugin marketplace add https://github.com/devsolux/engineer
```

```bash
claude plugin install engineer@devsolux-engineer
```

This installs at user scope by default. Start a new session, check
`claude plugin list`, and find `/engineer:audit` or `/engineer:plan` in the
command picker. Refresh with `claude plugin marketplace update devsolux-engineer`,
then run `claude plugin update engineer@devsolux-engineer`. Remove with
`claude plugin uninstall engineer@devsolux-engineer`.

### Codex CLI

Use a Codex CLI that provides `codex plugin add`. An isolated install was
verified on 0.162.0-alpha.17.2, and 0.174.0-alpha.17 inspected this checkout.
The catalog on GitHub points to the same bundled plugin.

```bash
codex plugin marketplace add devsolux/engineer
```

```bash
codex plugin add engineer@devsolux-engineer
```

Check `codex plugin list`, start a new session, and select `$engineer`. Update
with `codex plugin marketplace upgrade` followed by
`codex plugin add engineer@devsolux-engineer`. Remove with
`codex plugin remove engineer@devsolux-engineer`. This is a local CLI install.
See the [checkout and removal commands](docs/getting-started.md).

### Antigravity CLI

Use a current Antigravity CLI with native overlay support and
`agy plugin validate`. Google documents `--json` validation from v1.4.0.
Run these commands from an Engineer checkout containing the adapter.

~~~bash
agy plugin validate --json ./plugins/engineer
agy plugin install ./plugins/engineer
agy plugin list --json
~~~

Confirm the installed `engineer` lists the `engineer` skill. In a new
session, use `/engineer`. To refresh, update the checkout and rerun the local
install. Remove it with `agy plugin uninstall engineer`.

The local directory is the install source for this nested plugin. The overlay
passed schema validation and Antigravity CLI 1.5.22 discovered one skill during
validation. The CLI reports that the native overlay takes precedence and that
the Claude command wrappers are ignored. Live skill loading and GitHub
subdirectory installation remain unverified.
See the [Antigravity CLI plugin guide](https://antigravity.google/docs/plugins/?tab=cli).

### DeepSeek Harness Desktop

The package targets the official Desktop prereleases
[`0.2.2-rc.5`](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.5)
and [`0.2.3-alpha.4`](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.3-alpha.4).
Get the app from the [official release page](https://github.com/deepseek-ai/deepseek-harness/releases).
Build the local tarball from a checkout containing the adapter.

~~~bash
make package
printf '%s\n' "$PWD/dist/devsolux-engineer-1.4.0.tgz"
~~~

In Desktop, open **Plugins → Add plugin**, enter the printed absolute tarball
path, and confirm the install. Check **Plugins → Installed** for the enabled
`devsolux-engineer` package and look for `/engineer` in a local workspace
session. Use **Uninstall** on that entry to remove it. To update, build the new
tarball, uninstall the old package, and add the new one.

The tarball is built locally and targets Desktop's installed-plugin profile.
DSH CLI `0.2.2-rc.5` composed the provider successfully in a disposable Web
profile. Desktop installation and skill loading are unverified. Opening the
checkout alone does not discover Engineer in DSH because the checkout has no DSH
workspace skill alias.
See the [official project](https://github.com/deepseek-ai/deepseek-harness).

### Other hosts

- **Cursor** has a schema-checked catalog at `.cursor-plugin/marketplace.json`
  pointing to `./plugins/engineer`. Cursor installation from that source is
  unverified.
- **GitHub Copilot CLI** can use a local Agent Plugins directory. With a
  version that supports direct local installation, run
  `copilot plugin install ./plugins/engineer` from the checkout and verify with
  `copilot plugin list`. To refresh a local package, run
  `copilot plugin uninstall engineer` before reinstalling. The manifests passed
  schema validation. See the [Copilot CLI plugin reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference).
- **VS Code and Windsurf** use workspace discovery. Open the repository root
  and look for the `engineer` skill in VS Code or the `/engineer` workflow in
  Windsurf. Updating the checkout updates the pointers. Live discovery is
  unverified. VS Code uses the deprecated `chat.agentSkillsLocations` setting.
- **Gemini Code Assist** PR review uses a separate GitHub app integration.
  Engineer ships no review configuration for it.

## Build and verify

Requirements: Python 3.10+, Bash, GNU Make, and PyYAML 6.0.4 for the complete
fixture suite. The TypeScript consumer fixtures additionally need Node.js and
`tsc` on PATH. Build and packaging themselves use Python's standard library.
See [compatibility](COMPAT.md) for tested toolchains.

```bash
make help
make setup         # optional, explicit network access: installs Python dev dependencies
make check         # syntax, integrity, security metadata, fixture bindings, static eval bank
make test          # all discovered offline shell and Python suites; no live model calls
make build         # refresh tracked plugins/engineer from canonical source
make verify-build  # fail on generated bundle drift
make package       # plugin ZIP, local DSH tarball, and SHA-256 sidecars in dist/
make clean         # only .build/ and dist/; never host state, source, or .engineer/
```

For an existing environment, set `PYTHON=/path/to/python`. `make test JOBS=4`
runs suites concurrently in isolated source copies. A failing or unavailable check
must remain a failure; no success fallback is permitted.

After a reviewed runtime edit, run `make fixtures` to explicitly rebind the
**illustrative** skill-eval samples, then repeat checks and rebuild. Rebinding is
never automatic inside a verification target and is not captured execution evidence.

Publishing is explicit and separate: `make release-check` runs every offline gate,
`make github-bootstrap` creates the public repository and pushes, and
`make github-release` attaches the plugin ZIP to a tagged release. See the
[release procedure](docs/releasing.md).

## Repository layout

```text
SKILL.md                    Canonical router and single release version
commands/                   Canonical task workflows
references/                 Progressive-disclosure engineering modules
scripts/                    Deterministic tools, installers, and offline fixtures
templates/                  Consumer examples, schemas, illustrative evidence
evals/                      Static scenarios and opt-in live smoke configuration
research/                   Dated research notes behind the reference modules
packaging/plugin.json       Shared identity metadata; no independent version
plugins/engineer/           Generated install-ready plugin; committed for Git installs
.claude-plugin/             Claude marketplace catalog
.agents/plugins/            Codex marketplace catalog
.cursor-plugin/             Cursor marketplace catalog
.vscode/ and .windsurf/      Workspace pointers to the bundled skill
docs/                       Installation, architecture, checks, releases
```

The native skill/command installers link a checkout into hosts without a plugin
marketplace and support checkout-linked development. They are an **alternative**
to marketplace install, not an additional step. See [native skills](docs/native-skills.md)
and the [command catalog](docs/slash-commands.md).

## Engineering and security boundaries

Inspect project instructions, lockfiles, architecture, and tests before choosing
frameworks or changing dependencies. Preserve detected stacks and authorized scope.
Tool availability does not imply permission to deploy, publish, spend tokens,
change production data, or install host integrations. Explicit install targets
change host state; none is a dependency of build/check/test/package.

Scanners are heuristics, not proof of absence of vulnerabilities. Captured evidence,
authorization, and state transitions must be verified outside model instructions.
See [security](SECURITY.md) and [architecture](docs/architecture.md).

[Documentation](docs/README.md) · [Module index](docs/modules.md) ·
[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) ·
[Host verification ledger](docs/verification-2026-12-07-antigravity-dsh.md) · [License](LICENSE)

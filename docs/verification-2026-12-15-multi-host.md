# Host contract verification — 2026-12-15

This ledger records the current host contracts that the generated plugin
targets, the sources they come from, and what was checked against them.
Earlier ledgers keep their dates and findings; this one supersedes their
packaging conclusions only where it says so.

Rules for this pass: sources were read at pinned revisions, and nothing was
installed, registered, signed into, or run as a plugin. Downloaded code was read
and never executed. The two host validators that ran did so under
`sandbox-exec` with network access denied, writes outside a scratch directory
denied, and a throwaway `HOME` (plus `CLAUDE_CONFIG_DIR` for Claude Code).

## Contract register

| Host and surface | Target release | Manifest the host reads | Discovery and invocation | Install source and catalog | Validation | Evidence level |
|---|---|---|---|---|---|---|
| Agent Plugins standard | 1.0.0, the only published release. Every 1.1.0 schema URL returns 404, and the specification repository marks 1.1.0 as a working draft. | Root `plugin.json` only. Closed schema: `$schema`, `name`, `version`, `description`, `author`, `homepage`, `repository`, `license`, `keywords`, `extensions`. | Skills at `skills/<name>/SKILL.md`, MCP at `mcp.json`; no portable hooks in 1.0.0. | Left to clients. | The pinned JSON schema; no official CLI. | Official specification and schema. |
| Claude Code CLI | 2.1.345 stable (npm `stable`), 2.1.347 `latest`; 2.1.282 installed here. | `.claude-plugin/plugin.json` only. The documentation lists no root manifest location, and the 2.1.345 binary contains no Agent Plugins strings. | `skills/` plus `commands/` as `/engineer:<name>`. Commands are the older format and stay supported; new work should use skills. | `.claude-plugin/marketplace.json`, `./plugins/engineer` relative source. | `claude plugin validate --strict` (exit 0, 1, 2). | Official documentation, string scan, sandboxed validation. |
| Codex CLI | 0.177.4 stable (`rust-v0.177.4`, 50c90d2e), 0.179.0-alpha.3 (507f9a20). Not installed here: the `codex` link points at a removed app. | Root `plugin.json` when its `$schema` is an agent-plugins.org URL; only the 1.0.0 identifier loads. An inline `extensions.com.openai` object replaces `.codex-plugin/plugin.json`; the two are not merged. | Skills at `skills/<name>/SKILL.md`; implicit invocation from the skill's `agents/openai.yaml`. Hooks only through an explicit `extensions.com.openai.hooks`. | `.agents/plugins/marketplace.json` (first in discovery order), local source; policy `AVAILABLE` and `ON_INSTALL` are valid enum values. | None. There is no `codex plugin validate`; marketplace registration changes state. | Release-tagged source and tests, official documentation. |
| Antigravity CLI | 1.5.22 installed; 1.5.30 latest (2026-12-12). Agent Plugins 1.0.0 is documented from CLI 1.5.9. | `.antigravity-plugin/plugin.json` or `.gemini-plugin/plugin.json` when present, otherwise root `plugin.json`. In 1.5.22 a 1.0.0 root loads as Agent Plugins while `enable-agent-plugins-spec` is on and as a native plugin otherwise. | Skills at `skills/<name>/SKILL.md` either way; bodies are truncated beyond 24,000 bytes. `commands/` is never loaded. | Local directory, `https://github.com/<owner>/<repo>`, or a marketplace name. | `agy plugin validate [--strict] [--json]`. | Official documentation and changelog, sandboxed validation. |
| DeepSeek Harness Desktop | 0.3.0-rc.1 (`dsh-v0.3.0-rc.1`, bb6cdc38) installed; 0.3.0-rc.2 (3c8592f5) latest. No stable release exists. | npm `package.json` with `engines.dsh` and `dsh.bundle.patch`. `engines.dsh` is checked with `semver.satisfies(..., { includePrerelease: true })`. | A bundle patch inserts a `@deepseek-ai/dsh-skill-filesystem` row scanning only the package's `skills/`. Sessions see skills when their preset mounts the skill tool. | Absolute tarball path in **Plugins → Add plugin**; relative paths are refused. | No non-executing validator. Composing a profile evaluates the patch's `!!js` expression, so it was not run. | Release-tag source; the installed app's shipped sources are byte-identical. |
| GitHub Copilot CLI | Version not stated; Agent Plugins support appears in the 1.0.74 changelog. | A root manifest with an Agent Plugins `$schema` takes precedence over `.plugin/plugin.json` and `.claude-plugin/plugin.json`. | Fixed `skills/`; client files under `com.github.copilot/`. | `copilot plugin install ./plugins/engineer`. | None; install reports rejection reasons. | Official documentation. |
| VS Code (Copilot harness) | 1.150 documentation (2026-12-09). | Root `plugin.json` with the canonical `$schema` is detected as Agent Plugins 1.0. `.plugin/plugin.json` is "Legacy OpenPlugin". | Plugin skills appear as `/plugin:skill`. `chat.agentSkillsLocations` is deprecated; the Local harness is removed by February 2027. | **Chat: Install Plugin from Source** with a local folder or Git URL; requires `chat.plugins.enabled`. | None. | Official documentation. |
| Cursor | Not established. `cursor.com/docs/plugins` and `docs.cursor.com` redirect (308) to `docs.grok.com`. | `.cursor-plugin/plugin.json` per the redirected page and `github.com/cursor/plugins` (f99500fa). | Unverified. | `.cursor-plugin/marketplace.json`. | None run. | Cross-origin redirect; route kept unchanged. |
| Windsurf | Not established. `windsurf.com` and `docs.windsurf.com` redirect (308) to `devin.ai`. | Workspace files; the successor documentation labels `.windsurf/rules` legacy and reads `.windsurf/workflows` as a fallback. | Rule and workflow pointing at the shared `SKILL.md`. | Open the checkout. | None run. | Cross-origin redirect; route kept unchanged. |

## Sources

| Source | Revision or date | SHA-256 (prefix) |
|---|---|---|
| https://agent-plugins.org/specification.md | Published 1.0.0, fetched 2026-12-15 | `34710a33979953fd` |
| https://agent-plugins.org/schemas/1.0.0/plugin.schema.json, vendored as `packaging/schemas/agent-plugins-1.0.0-plugin.schema.json` | fetched 2026-12-15; no external `$ref` | `0a4aad95ce337878` (full digest pinned in `scripts/build-plugin.py`) |
| https://agentskills.io/specification | fetched 2026-12-15 | `d0175a19dc9bade9` |
| https://code.claude.com/docs/en/plugins/manifest-reference.md | Last-Modified 2026-12-15 01:20 UTC | `35c2c5c58c78680d` |
| https://code.claude.com/docs/en/plugins/components.md | same | `0c8b34ed5059d614` |
| https://developers.openai.com/plugins/build/plugins.md | fetched 2026-12-15 | `c4c07152550e26f4` |
| openai/codex `rust-v0.177.4`, `rust-v0.179.0-alpha.3` | 50c90d2e9294, 507f9a20c0cf; shallow clones without hooks or submodules | — |
| https://antigravity.google/docs/build-plugins.md and changelog | Last-Modified 2026-12-15 02:47 UTC | raw copies in the research scratch ledger |
| deepseek-ai/deepseek-harness `dsh-v0.3.0-rc.1`, `dsh-v0.3.0-rc.2` | bb6cdc38265d, 3c8592f5417a | `plugin-compatibility.ts` `3aaddccc788734db`, `skill-filesystem/src/index.ts` `8c4c65d6f4dadf19` |
| https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference | fetched 2026-12-15 | `ba82d542125101fb` |
| https://code.visualstudio.com/docs/agent-customization/agent-plugins | 1.150, 2026-12-09 | `77322bd66484d9c0` |
| https://code.visualstudio.com/docs/agent-customization/migrate-customizations | same | `ef34a97d711815e6` |
| google/elephant-goldfish-model | 2718d152bacf (2026-12-14) | — |

No source redirected across origins except the Cursor and Windsurf documentation
noted above. Two same-site redirects were recorded: GitHub's plugin concepts page
and the VS Code updates page.

Between the two DeepSeek Harness prereleases, these files are byte-identical:
plugin compatibility, package manifest types, the filesystem skill provider, the
install-spec parser, the patch and loader sources, and the web-app bundle and
standard preset patches. `profile.ts` gained only an unrelated computer-use
bundle migration.

## Reference repository

`google/elephant-goldfish-model` at 2718d152 still ships a root `plugin.json`
without `$schema`, plus `.plugin/`, `.claude-plugin/`, `.codex-plugin/`, and
`.cursor-plugin/` manifests and `.vscode/settings.json`. Its documentation keeps
the root schema-less because another consumer's strict validator rejects a skill
field. Engineer does not copy that layout: under the precedence rules recorded
above, its overlays would shadow or duplicate a portable root. The reference adds
nothing to the Codex, Antigravity, or DeepSeek Harness contracts that the
official sources did not already establish.

## Changes

- The generated plugin now has three manifests: the portable root `plugin.json`
  (with `extensions.com.openai.interface`), `.claude-plugin/plugin.json`, and
  `.cursor-plugin/plugin.json`.
- Removed `.codex-plugin/plugin.json`. Codex already ignored it because the root
  carries the inline OpenAI extension.
- Removed `.antigravity-plugin/plugin.json`, which overrode the portable root on
  Antigravity. The overlay's `displayName` and `logo` are used only by the
  Antigravity marketplace, where Engineer is not listed, and the 1.0.0 schema has
  no field for them. Antigravity now shows the plugin name and a generic icon.
- Removed `.plugin/plugin.json`, a byte copy of the root that Copilot CLI and VS
  Code read only as a legacy fallback.
- `engines.dsh` is now `0.3.0-rc.1 || 0.3.0-rc.2`. The previous range admitted
  neither prerelease, so Desktop 0.3.0-rc.1 would have refused the package.
- Removed the tracked `.vscode/settings.json`. VS Code users install the plugin
  folder instead of relying on the deprecated workspace setting, which also
  enabled the skill implicitly for anyone who opened the checkout.
- The build checks the root manifest against the pinned schema, rejects duplicate
  JSON keys, limits `extensions` to `com.openai.interface`, and accepts only the
  reviewed plugin-root entries. A new MCP file, hook, rule, agent, `bin/`
  directory, namespace directory, or manifest fails until it is reviewed.

Claude Code commands, the Cursor manifest and catalog, and the Windsurf rule and
workflow are unchanged.

## Host validation

| Command | Version | Exit | Result |
|---|---|---|---|
| `claude plugin validate --strict .` | 2.1.282 | 0 | Marketplace manifest passed. |
| `claude plugin validate --strict ./plugins/engineer` | 2.1.282 | 0 | Plugin manifest passed. |
| `agy plugin validate --json ./plugins/engineer` | 1.5.22 | 0 | `manifest: plugin.json`, `agentPluginsSpec: true`; 1 skill; 0 agents, hooks, MCP servers, rules, sidecars. One warning: `commands` never loaded, and `plugin install` converts Claude Code commands. Two notes: the `enable-agent-plugins-spec` flag, and no logo. |
| `agy plugin validate --strict --json ./plugins/engineer` | 1.5.22 | 1 | Same findings; strict mode fails on the `commands` warning. |

Antigravity validation with the previous overlay also reported the `commands`
warning. The Claude command wrappers stay because Claude Code needs them, so a
strict Antigravity pass is not expected.

## Release 1.5.0 gates

On macOS arm64 with Python 3.15.3 and PyYAML 6.0.4, `make release-check JOBS=4
TEST_TIMEOUT=600` passed: 220 static eval scenarios, 57 of 57 offline suites, no
bundle drift, no leaks in 20 commits, and no vulnerabilities in
`requirements-dev.txt`. TypeScript is not installed globally on this host. The
gate ran with an existing TypeScript 5.8.3 compiler, the documented local
baseline, from another local project's `node_modules/.bin`, placed on `PATH`.
The two TypeScript suites also passed separately with an existing 7.0.2
compiler, the current target. Nothing was downloaded or installed.

`scripts/report-module-currency.py` reported 121 modules: 85 current and 36 past
their review cadence. This release did not re-verify or redate them: output-quality,
agent-incident-response, agent-memory, agentic-engineering, architecture,
backend-auth, backend-security, billing-stripe, browser-agent-security,
browser-qa, campaign-funnel-integration, coordination-transports, data-layer,
deep-research, design-accessibility, design-patterns, design-system,
enforcement-rules, frontend-i18n, multi-agent-orchestration,
secure-package-html-preview, conversion-ui, design-motion, frontend,
project-detect, stack-rules, frontend-streaming,
coding-agent-capability-playbooks, coding-agent-hosts, hermes-agent-integration,
composition, workflows, cloud-aws, cloud-gcp, cloud-platforms-iac, and
cloud-vercel.

## Publication

| Step | Result |
|---|---|
| Commit and push | `ff13bb8` ("Release Engineer 1.5.0") pushed to `origin/main` from `b1e62ee`. |
| `make dist` | `engineer-1.5.0-plugin.zip`: 531 sorted entries, no symlinks, version 1.5.0 in all three manifests, SHA-256 `134262b862cb424e10e3f79e36ffa37eabd282c29f53fea586048afd1b8e7cc7`. |
| `make release` | Exit 0. Preflight passed. `make release-check` passed again: 57 of 57 offline suites, no leaks, no vulnerabilities. The rebuilt ZIP matched the reviewed one byte for byte. |
| GitHub release | "Engineer 1.5.0", published 2026-12-15T10:29:37Z, marked Latest, not a draft or prerelease: https://github.com/devsolux/engineer/releases/tag/v1.5.0 |
| Tag | `git ls-remote --tags origin` lists `v1.5.0` at `ff13bb8c9e4be052ad2e665f8a8e632bfc53cc3c`. |
| Assets | `engineer-1.5.0-plugin.zip` (1,240,813 bytes) and its `.sha256` sidecar. GitHub's asset digest and a fresh download both match the reviewed SHA-256. |

The DeepSeek Harness tarball (`devsolux-engineer-1.5.0.tgz`, SHA-256
`895d66e9594a5de0176286313a4aba114e997cae4af8bc4a79b34376b54de26a`) was built
locally and not uploaded.

## Claude Code install from GitHub

With the user's authorization, Claude Code 2.1.282 updated its real user-scope
install on 2026-12-15. This was the user's own profile, not an isolated one.

| Step | Result |
|---|---|
| `claude plugin marketplace update devsolux-engineer` | Exit 0. Re-cloned `https://github.com/devsolux/engineer.git`; the marketplace clone is at `e5b048fce5b95e9241f2c126b209785ab14d3e26`. |
| `claude plugin update engineer@devsolux-engineer --scope user` | Exit 0: "updated from 1.4.1 to 1.5.0", update outcome `updated`. |
| `claude plugin list --json` | `engineer@devsolux-engineer` 1.5.0, user scope, enabled, at `~/.claude/plugins/cache/devsolux-engineer/engineer/1.5.0`. The claude.ai synced copy stays shadowed by this install. |
| Installed files | `plugin.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, and `SKILL.md` say 1.5.0. `diff -r` against `plugins/engineer` on `main` shows only the host's own `.in_use` marker. |
| `claude plugin validate --strict` on the install | Exit 0. |
| `claude plugin details engineer@devsolux-engineer` | 52 skills; 0 agents, hooks, MCP servers, and LSP servers; about 1,540 always-on tokens. |

Claude Code installs from the marketplace's `main` branch, not from the release
ZIP. The installed copy differs from `engineer-1.5.0-plugin.zip` in two files,
both from the later ledger commit `e5b048f`: this ledger and
`.engineer-build.json`. Claude Code applies the update after a restart. No
session was restarted and no model call exercised the installed skills. The 1.3.1
and 1.4.1 cache directories remain. Codex is not available on this machine, so
there was no Codex install.

## Claude desktop synced copies

After the update, `/engineer:doctor` in a Claude desktop session resolved to an
Engineer 1.3.0 copy uploaded to the claude.ai account in October, not to the
installed 1.5.0. The desktop app keeps synced plugins in
`~/Library/Application Support/Claude/local-agent-mode-sessions/<org>/<account>/rpm/plugin_<id>/`,
next to a `manifest.json` that records each plugin's marketplace. This upload has
no upstream repository, so it does not update from GitHub. The CLI's
`claude plugin list` reported the local install as taking precedence over the
synced copy, but this desktop session loaded the synced copy.

The doctor did not look there and reported the Claude install as current.
`engineer-doctor` now lists these copies with mode `synced` when `claude` is
checked, warns when one is older than the installed version, and fails
`--strict` on a stale or invalid copy. It locates only each copy's `SKILL.md`.
New fixtures in `scripts/test-native-skills.py` and
`scripts/test-engineer-doctor.sh` fail against the previous doctor and pass now.
Only the macOS layout was observed; Windows and Linux desktop paths are not
covered.

## Release 1.5.1 gates

Release 1.5.1 ships the `engineer-doctor` change for Claude desktop synced
copies. `make release-check JOBS=4 TEST_TIMEOUT=600` passed on the same host and
toolchain as 1.5.0, again with the existing TypeScript 5.8.3 compiler on `PATH`:
220 static eval scenarios, 57 of 57 offline suites, no bundle drift, no leaks in
24 commits, and no vulnerabilities in `requirements-dev.txt`.

## Release 1.5.1 publication

| Step | Result |
|---|---|
| Commit and push | `4b41e9f` ("Release Engineer 1.5.1") pushed to `origin/main` from `1765194`. |
| `make dist` | `engineer-1.5.1-plugin.zip`: 531 sorted entries, no symlinks, version 1.5.1 in all three manifests, SHA-256 `79e5b3c56ae1aa80cfc6ab7b9c2112b2d76b68e73352ddb9dfbfe183df81d288`. |
| `make release` | Exit 0. `make release-check` passed again (57 of 57 offline suites, no leaks), and the rebuilt ZIP matched the reviewed one byte for byte. |
| GitHub release | "Engineer 1.5.1", published 2026-12-15T15:49:51Z, marked Latest, not a draft or prerelease: https://github.com/devsolux/engineer/releases/tag/v1.5.1 |
| Tag | `git ls-remote --tags origin` lists `v1.5.1` at `4b41e9f3798e1c9363768d2704b24e53e8d9401a`. |
| Assets | `engineer-1.5.1-plugin.zip` (1,244,592 bytes) and its `.sha256` sidecar. GitHub's asset digest and a fresh download both match the reviewed SHA-256. |

The DeepSeek Harness tarball (`devsolux-engineer-1.5.1.tgz`, SHA-256
`7b991d214f07cfa19ee96644a0a73c8e56c28624cd9172293bd401a86fc81f2f`) was built
locally and not uploaded.

## Claude Code 1.5.1 install from GitHub

With the user's authorization, Claude Code 2.1.282 updated the same real
user-scope install on 2026-12-15.

| Step | Result |
|---|---|
| `claude plugin marketplace update devsolux-engineer` | Exit 0. The marketplace clone is at `549493dc8391f1b77a93437dce6b47a19ab281ab`. |
| `claude plugin update engineer@devsolux-engineer --scope user` | Exit 0: "updated from 1.5.0 to 1.5.1", update outcome `updated`. |
| `claude plugin list --json` | `engineer@devsolux-engineer` 1.5.1, user scope, enabled, at `~/.claude/plugins/cache/devsolux-engineer/engineer/1.5.1`. |
| Installed files | All three manifests and `SKILL.md` say 1.5.1. `diff -r` against `plugins/engineer` on `main` shows only the host's `.in_use` marker. Against the downloaded `engineer-1.5.1-plugin.zip`, only this ledger and `.engineer-build.json` differ, both from the publication-record commit `549493d`. |
| `claude plugin validate --strict` on the install | Exit 0. |
| `claude plugin details engineer@devsolux-engineer` | 52 skills; 0 agents, hooks, MCP servers, and LSP servers. |
| Installed doctor | `engineer-doctor.py` from the 1.5.1 install, run with `--root` set to the `main` checkout and `--hosts claude --strict`, reported the plugin cache 1.5.1 as current. It reported the 1.3.0 Claude desktop upload as stale and older than 1.5.1, with the warning, and exited 1 with `repair_required`. |

Desktop sessions will load 1.5.1 only once the 1.3.0 upload is replaced or
removed in claude.ai, which is the user's action. The update applies after a
restart. No session was restarted and no model call exercised the skills. The
1.3.1, 1.4.1, and 1.5.0 cache directories remain.

## Not verified

- Apart from the Claude Code updates recorded above, no host installed or loaded
  the current layout. Codex, Antigravity, Copilot CLI, VS Code, and DeepSeek
  Harness Desktop installs all need separate authorization and an isolated
  profile.
- No restarted Claude Code session loaded 1.5.0 or 1.5.1, and no model call ran
  their skills.
- Whether `agy plugin install` converts the 51 Claude command wrappers into
  Antigravity skills is unverified. If it does, Antigravity gains thin wrappers
  that reference `${CLAUDE_PLUGIN_ROOT}`; the same install route had this
  exposure before this change.
- Codex could not be run on this machine.
- The Cursor and Windsurf contracts could not be established from their own
  origins.

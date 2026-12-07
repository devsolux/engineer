# Antigravity and DeepSeek Harness packaging — 2026-12-07

## Sources

| Contract | Revision and evidence |
|---|---|
| Reference project | Shallow-cloned [google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model/tree/ca1b27a90d5a55d5d1f4091833b7919f3789c8f7) at `ca1b27a90d5a55d5d1f4091833b7919f3789c8f7` (2026-12-07). The requested manifests, catalogs, workspace files, harness docs, tests, and packer had no diff from `e295575105a0877cf5773d315001192d2993b775`. |
| Portable manifest | The [Agent Plugins 1.0 schema](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json) requires `$schema` and `name`, closes the object, and allows only `$schema`, `author`, `description`, `extensions`, `homepage`, `keywords`, `license`, `name`, `repository`, and `version`. Engineer retains the byte-identical Copilot copy. |
| Antigravity CLI | Google documents precedence for `.antigravity-plugin/plugin.json`, a [separate schema](https://antigravity.google/schemas/v1/plugin.json), and [default skill discovery](https://antigravity.google/docs/build-plugins/#agent-skills). The [CLI plugin guide](https://antigravity.google/docs/plugins/?tab=cli) documents local directories, GitHub repository URLs, validation, component listing, and uninstall. It does not establish a GitHub install of Engineer's nested root. The [CLI changelog](https://antigravity.google/docs/changelog/) records JSON validation from 1.4.0 and the warning for Claude-style `commands/` directories. |
| DeepSeek Harness release source | Inspected the official repo at [`da0d9842537f4ce472691d53ad9467eaa5a0b0a8`](https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f4ce472691d53ad9467eaa5a0b0a8) for [`0.2.3-alpha.4`](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.3-alpha.4), and [`9c2670d3bce5275e0d1610272958121af87787bb`](https://github.com/deepseek-ai/deepseek-harness/tree/9c2670d3bce5275e0d1610272958121af87787bb) for the installed [`0.2.2-rc.5`](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.5). Both are prereleases. |
| DSH Desktop installation | The [Desktop README](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/apps/desktop/README.md), [packaging notes](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/apps/desktop/packaging/README.md), [UI labels](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/client/ui-plugin-manager/src/client/locales.ts), and [install spec parser](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/boot/plugin-manager/src/install-spec.ts) establish the separate Desktop profile and absolute local tarball input under **Plugins → Add plugin**. |
| DSH bundle and profile | [Publishing docs](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/docs/user/develop/basic/publish.md), [profile loader and tests](https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/packages/boot/app-boot), [plugin manager](https://github.com/deepseek-ai/deepseek-harness/tree/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/packages/boot/plugin-manager), and [CLI reference](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/apps/cli/reference/README.md) establish `dsh.bundle.patch`, `engines.dsh`, additive inserts, and a boot-free config dump. The [plugin index format](https://github.com/deepseek-ai/deepseek-harness/blob/da0d9842537f4ce472691d53ad9467eaa5a0b0a8/docs/user/guide/plugin-market.md) is separate. |
| DSH skill mounting | The [filesystem provider and tests](https://github.com/deepseek-ai/deepseek-harness/tree/9c2670d3bce5275e0d1610272958121af87787bb/packages/skill/skill-filesystem), [Web preset](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/bundle/web-app/presets/standard.patch.yml), and [layered catalog](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/skill/skill/src/index.ts) establish package resolution via `createRequire(baseUrl)`, isolated skill roots, directory resources, and duplicate-name handling. Desktop preset scope can shadow the same name in the global provider. |
| Claude and Codex | The [Claude install guide](https://code.claude.com/docs/en/plugins/install) documents Git and local catalogs. The [OpenAI packaging guide](https://developers.openai.com/plugins/build/plugins) documents the relative local source object and portable extension preference. Technical evidence for the 1.4.0 distribution and earlier installs is in the [prior ledger](verification-2026-12-07-multi-host.md). |

Both schema URLs returned HTTP 200 without redirects. GitHub's DSH
`releases/latest` URL redirected within GitHub to its prerelease list. Claude's
old `discover-plugins` page redirected within the official docs to
`plugins/install`.

## Packaging decisions

- The Antigravity overlay uses default discovery for `skills/engineer`.
  The portable manifest remains at the canonical plugin root.
  Antigravity CLI initially reported that it would truncate the 35,754-byte
  skill body after 24,000 bytes. Routing, flow and audit examples, script examples,
  and the partner table now live in `references/task-routing.md`. The
  21,299-byte body retains the plan, approval, and verification gates. The
  offline generator rejects a future body that would be truncated.
- `make package` produces `dist/devsolux-engineer-1.4.0.tgz` locally. Its
  unique provider row scans only its package's skill directory, preserving the
  other global and preset providers. The tarball has the same skill resources as
  the ZIP, with no lifecycle scripts or package dependencies.
- There is no DSH index or registry distribution. DSH can scan project
  `.dsh/skills` and `.agents/skills` with its local filesystem provider. The
  bundle supplies the skill through the installed-plugin route, so the
  repository adds no workspace alias or checkout symlink.
- The project has no synchronized translated README or Gemini Code Assist review
  integration. The generated plugin README links to the repository's installation
  guide.

## Host verification

| Host | Observed on this checkout |
|---|---|
| Claude Code 2.1.282 | `claude plugin validate --strict .` and `claude plugin validate --strict ./plugins/engineer` each exited 0 with a disposable `CLAUDE_CONFIG_DIR`. |
| Codex CLI 0.174.0-alpha.17 | Local app-server `plugin/read` in a disposable `CODEX_HOME` resolved `engineer@devsolux-engineer` 1.4.0 and `engineer:engineer`. |
| Antigravity CLI 1.5.22 | `agy plugin validate --json ./plugins/engineer` exited 0 with a disposable home. Its output selected the native overlay and counted one skill, with zero agents, rules, hooks, MCP servers, or sidecars. |
| DeepSeek Harness Desktop | The 0.2.2-rc.5 CLI supplied with Desktop ran `dsh --profile engineer-fixture --dump-config` with scratch `DSH_HOME` and `DSH_AGENTS_HOME`. A tarball extracted into a synthetic Web profile yielded one additional provider and preserved all 202 baseline rows. A separate path test resolved the relocated package via `createRequire` from both the package and profile directories. This confirms composition in the CLI only. Desktop was not launched. |
| Other hosts | Portable manifests were schema-validated. Cursor, GitHub Copilot CLI, VS Code, and Windsurf retain the prior offline evidence. Gemini Code Assist remains out of scope. |

The final Antigravity JSON contains two expected distribution warnings. Root
`plugin.json` is ignored in favor of the native overlay, and Antigravity does
not load the root Claude `commands/` directory as native commands. The
verification allowed only those two warnings and found no truncation warnings
or errors.

Both portable manifest copies and the native overlay independently passed the
downloaded JSON Schemas. No host install, live skill load, sign-in, model call,
or Desktop runtime launch was part of this verification. Windows was not
exercised. The tarball uses regular files and package-relative resolution, so it
does not depend on Git symlink support.

## Repository checks

| Gate | Result |
|---|---|
| `make lint` and `make check` | 284 files checked, README host order and links validated, 220 static scenarios passed, and illustrative fixture bindings matched. |
| `make test JOBS=6` | 56/56 offline suites passed, including 20 packaging tests. The packaging suite exercises deliberate identity, schema, path, activation, truncation, and README drift. |
| DSH scratch mutations | Changing eligibility, enabling default roots, escaping the package skill path, and omitting the skill from the archive each failed the packaging fixture. |
| `make verify-build` and `make package` | The generated tree matched source. The plugin ZIP and the local DSH tarball have SHA-256 sidecars. |

Local checks used Python 3.11.18, PyYAML 6.0.4, and Node 24.23.0. Existing
research verification dates retain their original scope.

## 1.4.1 release checks

On 2026-12-07, `make release-check JOBS=6 TEST_TIMEOUT=600` passed 220
static scenarios and 56 offline suites with Python 3.13.18, PyYAML 6.0.4,
Node 24.23.0, and TypeScript 7.0.2. The 1.4.1 portable and Antigravity manifests
passed the same schemas. Claude Code again passed strict validation at both
roots, and Antigravity CLI found one skill with the two expected warnings.
The [same-day reference review report](verification-2026-12-07-multi-host.md#reference-review-cadence)
lists the 36 past-due modules. The release check did not refresh those reviews.

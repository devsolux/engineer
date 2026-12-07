# Multi-host packaging verification — 2026-12-07

## Sources

- The shallow clone of [google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model/tree/e295575105a0877cf5773d315001192d2993b775)
  matched the brief's commit, `e295575105a0877cf5773d315001192d2993b775` (2026-12-06).
  The reference uses the repository root as the plugin root, Claude-specific
  author metadata, and a separate Copilot manifest. Its portable root omits
  `$schema` for compatibility with its own skill frontmatter. Engineer's
  frontmatter does not use `disable-model-invocation`. Engineer retains its
  schema declaration and generates both portable files from the same bytes.
- The [Agent Plugins 1.0.0 JSON Schema](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json)
  was retrieved on 2026-12-07. It requires `$schema` and `name`, disallows
  additional top-level properties, and accepts only `$schema`, `author`,
  `description`, `extensions`, `homepage`, `keywords`, `license`, `name`,
  `repository`, and `version`.
- Cursor's [public marketplace validator](https://github.com/cursor/plugins/blob/main/scripts/validate-plugins.mjs)
  resolves a catalog entry's relative `source` against the repository root.
  Engineer's files passed Cursor's published [plugin schema](https://github.com/cursor/plugins/blob/main/schemas/plugin.schema.json)
  and [marketplace schema](https://github.com/cursor/plugins/blob/main/schemas/marketplace.schema.json).
  Installation from Engineer's subdirectory remains unverified.
- The [Copilot CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference)
  documents the portable schema and shared `skills/` directory.
  The [VS Code Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)
  documents the deprecated workspace compatibility setting.

## Repository checks

The initial packaging checks below used 1.3.1 metadata. The 1.4.0 release
adds the dependency updates documented in the next section.

| Gate | Result |
|---|---|
| `make lint` and `make check` | 284 syntax and structure inputs checked, 220 static scenarios passed, and the illustrative fixture bindings matched. |
| `make test JOBS=6` | 56 offline suites passed, including 16 packaging tests. Scratch mutations exercised the rejection paths. |
| `make verify-build` and `make package` | Generated bundle matched its source and produced a ZIP with a SHA-256 sidecar. |

## Release dependency verification

| Dependency | Pin for 1.4.0 | Source checked on 2026-12-07 |
|---|---|---|
| PyYAML | 6.0.4, requires Python 3.10+ | [PyPI package metadata](https://pypi.org/project/PyYAML/6.0.4/) |
| TypeScript | 7.0.2 is stable. 5.8.3 stays in the compatibility lane. | [npm stable tag](https://registry.npmjs.org/typescript/latest) |
| actions/setup-python | v7.1.0 at `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | [Upstream release](https://github.com/actions/setup-python/releases/tag/v7.1.0) |
| actions/setup-node | v7.2.0 at `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` | [Upstream release](https://github.com/actions/setup-node/releases/tag/v7.2.0) |
| actions/checkout | v7.0.1 | [Upstream latest release](https://github.com/actions/checkout/releases/tag/v7.0.1) |
| actions/upload-artifact | v7.0.2 | [Upstream latest release](https://github.com/actions/upload-artifact/releases/tag/v7.0.2) |
| actions/attest | v4.2.2 | [Upstream latest release](https://github.com/actions/attest/releases/tag/v4.2.2) |
| gitleaks/gitleaks-action | v3.0.0 | [Upstream latest release](https://github.com/gitleaks/gitleaks-action/releases/tag/v3.0.0) |

Both updated Action tags resolved to the pinned commits with `git ls-remote`.
The PyYAML wheel and both TypeScript archives matched the registries' recorded
digests before use in the isolated local toolchain.

On macOS arm64, `make release-check` passed all 220 static scenarios and 56
offline suites with Python 3.13.18, PyYAML 6.0.4, Node 24.23.0, and TypeScript
7.0.2. The CSP, Playwright template, and scanner fixtures also passed with
Python 3.11.18 and TypeScript 5.8.3. Claude Code again validated both 1.4.0
manifests, and Codex's read-only inspection resolved `engineer:engineer` at
1.4.0. See the [GitHub release](https://github.com/devsolux/engineer/releases/tag/v1.4.0)
for the published archive and checksum.

## Reference review cadence

The cadence report recorded 36 past-due modules out of 120 on 2026-12-07.
The following names are relative to `references/`. Their verification dates
remain the dates of their prior source reviews.

- `output-quality.md`
- `agent-incident-response.md`, `agent-memory.md`, `agentic-engineering.md`,
  `architecture.md`, `backend-auth.md`, `backend-security.md`, `billing-stripe.md`,
  `browser-agent-security.md`, `browser-qa.md`, `campaign-funnel-integration.md`,
  `coordination-transports.md`, `data-layer.md`, `deep-research.md`,
  `design-accessibility.md`, `design-patterns.md`, `design-system.md`,
  `enforcement-rules.md`, `frontend-i18n.md`, `multi-agent-orchestration.md`,
  `secure-package-html-preview.md`
- `conversion-ui.md`, `design-motion.md`, `frontend.md`, `project-detect.md`,
  `stack-rules.md`, `frontend-streaming.md`
- `coding-agent-capability-playbooks.md`, `coding-agent-hosts.md`,
  `hermes-agent-integration.md`, `composition.md`, `workflows.md`
- `cloud-aws.md`, `cloud-gcp.md`, `cloud-platforms-iac.md`, `cloud-vercel.md`

## Host evidence

Past install and registration results for Claude Code and Codex CLI are in the
[2026-10-11 ledger](verification-2026-10-11.md). This run used disposable host
profiles for read-only checks. No plugin installs or model calls ran.

| Host or surface | Evidence for this change |
|---|---|
| Claude Code 2.1.282 | `claude plugin validate --strict` passed on the marketplace root and plugin root. |
| Codex CLI 0.174.0-alpha.17 | Local app-server `plugin/read` parsed the catalog, read `engineer@devsolux-engineer` 1.3.1, and resolved `engineer:engineer` and both presentation icons. It reported no hooks or MCP servers. |
| Cursor | Manifest and catalog passed schema validation. The editor did not load the plugin. |
| GitHub Copilot CLI | Both portable manifests passed the fetched Agent Plugins schema. The CLI did not load the plugin. |
| VS Code and Windsurf | Offline checks covered workspace settings, rule, workflow, and shared paths. Neither host loaded the workspace. |
| Oh My Pi and other portable consumers | No host load. |
| Gemini Code Assist | Optional PR review configuration omitted because this repository has no verified Gemini Code Assist integration. |

The CLI executables for Cursor, Copilot, VS Code, Windsurf, Gemini Code Assist,
and Oh My Pi were unavailable on PATH.

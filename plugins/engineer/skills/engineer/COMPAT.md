# Compatibility and verification boundaries

## Repository toolchain

| Component | Requirement / target | Verified 2026-10-11 |
|---|---|---|
| Python | 3.10+ for maintainer targets; no hosted lane since 2026-12-15 | 3.11.17 locally (macOS); installers also import under the stock macOS 3.9.6 |
| PyYAML | Exactly 6.0.4 (`requirements-dev.txt`) | 6.0.3 |
| Shell / Make | Bash and GNU Make | Bash 3.2.57 and GNU Make 3.81 (macOS system tools); Linux runs in CI |
| JavaScript fixtures | Node 24 LTS target | Node 24.21.0 |
| TypeScript fixtures | 5.8.3 baseline; 7.0.2 current target | 5.8.3 locally; 7.0.2 is CI-only |
| Claude Code | Plugin marketplace support | 2.1.282: strict manifest validation and isolated local-marketplace install |
| Codex CLI | `codex plugin` marketplace support | 0.162.0-alpha.17.2: isolated local-marketplace install and skill registration |

Re-checked 2026-10-22: Node 24 moved to Maintenance LTS on 2026-10-20 and Node 26 becomes
Active LTS on 2026-10-28 (both run in CI); Claude Code 2.1.307 and Codex 0.164.0-alpha.10 are
current upstream, while the strict host validation below was last executed on the versions
listed. See the 2026-10-22 ledger for sources. Python 3.10 reached end-of-life on 2026-10-01
(devguide.python.org); the 3.10 floor and CI lane stay until a maintainer raises them.

Changed 2026-12-15: hosted CI was removed and `make ci` runs only on the maintainer's
macOS host (see the [local CI ledger](docs/verification-2026-12-15-local-ci.md)). The
Linux, Python 3.10 and 3.13, TypeScript 7.0.2, and Node 26 lanes that the removed
`validate.yml` matrix covered are no longer exercised automatically. Treat those
combinations as unverified until a local run (for example in a Linux container)
records them in a dated ledger.

GNU Make 3.81 ignores `.SHELLFLAGS`; recipes still fail on any nonzero command, but
3.82+ additionally applies `set -euo pipefail` inside each recipe line.

The upstream TypeScript compiler has advanced beyond 5.x. Preserve a consumer's
lockfile and compiler API dependencies; do not force an untested major upgrade.
This repository distributes templates, not an installed Next.js/React application.
No `node_modules`, secrets, or native runtime are shipped in the plugin.

## Packaging

Claude discovers `.claude-plugin/plugin.json` in the generated plugin and loads
`skills/engineer/SKILL.md`. Its plugin-namespaced commands (`/engineer:<workflow>`)
are thin wrappers; Claude Code substitutes `${CLAUDE_PLUGIN_ROOT}` in their bodies.
Claude Code does not read the portable root manifest.

The portable root `plugin.json` follows Agent Plugins 1.0.0, the only published
release, and is checked offline against the pinned official schema in
`packaging/schemas/`. Codex CLI, Antigravity CLI, GitHub Copilot CLI, and VS Code
read it. Codex takes its presentation settings from the inline
`extensions.com.openai` object and registers the skill as `engineer:engineer`.
The plugin ships no `.codex-plugin/`, `.antigravity-plugin/`, or `.plugin/`
manifest, because each would override, shadow, or duplicate the portable root on
some host. The Claude and Cursor manifests use the same identity from
`packaging/plugin.json` and the single `SKILL.md` version.

The local DeepSeek Harness bundle targets Desktop `0.3.0-rc.1` and `0.3.0-rc.2`,
uses the built-in filesystem skill provider, and has no published registry
package. See the [current host ledger](docs/verification-2026-12-15-multi-host.md)
for what was checked and which hosts have loaded the result.

Git marketplace catalogs resolve `./plugins/engineer` from the repository root.
A ZIP containing only the installable plugin is not a marketplace repository and
is not an MCPB. Do not pass it to an incompatible desktop extension installer.
Local marketplace support in CLI does not establish support in every desktop,
web, mobile, account tier, or execution mode. See the verification source ledger.

## Consumer guidance, not bundled runtime dependencies

Next.js 16.x is Active LTS; 15.x reached end-of-life on 2026-10-21 (checked 2026-10-22), the end of
the support policy's two-year Maintenance LTS window; the policy page still listed 15.x that day.
Detected Next 15 apps keep their conventions and get an upgrade item; their request
boundaries should not be renamed blindly to Next 16's `proxy.ts`. React, Tailwind, Supabase, Zod, Stripe, and Playwright examples must be
adapted to the target application's installed and patched versions.

The current MCP specification is 2026-07-28. Engineer contains security guidance
and evidence validators; it does not implement a transport/server. The transcript
compiler and the session/content validators check both the 2025-11-25 handshake
shape and the 2026-07-28 stateless shape, each against its own synthetic fixture set
(`templates/agentic/mcp-evidence/` and `templates/agentic/mcp-evidence-2026-07-28/`).
Fixtures are scenario inputs, not a ceiling on what a capture may contain. Tasks,
multi-round-trip `input_required` results, and `subscriptions/listen` streams are
not admitted by the compiler. Reject unsupported or mixed modes rather than
silently downgrading.

`codex mcp-server` is no longer a current CLI entrypoint. `codex app-server` is a
different, experimental application protocol, not a drop-in MCP transport.

## Evidence terminology

The security-audit validators (`scripts/validate-security-findings.py`,
`scripts/validate-security-coverage.py`) prove record consistency, identifier derivation,
independence rules and evidence binding. They never prove exploitability, the absence of
vulnerabilities, or that a sandbox was actually enforced.

Static checks establish repository consistency. Offline fixture tests exercise
code against synthetic cases. Template tests use TypeScript/Node and controlled
stubs, not an installed browser or production application. Model quality,
marketplace review, host permissions, and live workflow success need separate
captured evidence. `research/` dates are not refreshed by a release bump.

Sources and exact review scope: [2026-10-11 ledger](docs/verification-2026-10-11.md),
[2026-10-22 ledger](docs/verification-2026-10-22.md),
[2026-10-22 module ledger](docs/verification-2026-10-22-modules.md),
[2026-10-26 Rust module ledger](docs/verification-2026-10-26-rust.md) and
[2026-11-05 MCP tool ledger](docs/verification-2026-11-05-mcp-tools.md), and
[2026-12-07 packaging and toolchain ledger](docs/verification-2026-12-07-multi-host.md).

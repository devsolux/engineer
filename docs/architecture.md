# Architecture and responsibility boundaries

```text
User task + repository instructions
                 |
                 v
Host model -> SKILL.md router -> focused command/reference workflow
                 |                              |
                 +------------------------------+
                 v
Existing host tools + deterministic repository scripts
                 |
                 v
Measured results, evidence validation, and honest completion report
```

The host owns intent interpretation, tool choice, and presentation within its
permissions. The router chooses the workflow; references supply specialist
instructions without introducing another agent. Scripts validate inputs, artifacts,
state, and bounded execution. Authorization and hard limits cannot be delegated
to prose or model output.

The build copies canonical source into one `skills/engineer` directory under
`plugins/engineer`. The generator combines identity from `packaging/plugin.json`
with the version from the root `SKILL.md`. It writes three manifests: the
portable Agent Plugins 1.0.0 root `plugin.json` with Codex's presentation
settings inline under `extensions.com.openai`, and the native Claude and Cursor
manifests. Codex, Antigravity, Copilot CLI, and VS Code read the portable root
and discover the shared skill at `skills/engineer/SKILL.md`. The build checks
the root manifest against the pinned official schema, rejects duplicate JSON
keys, and refuses any manifest that would override or duplicate the portable
root. It enforces Antigravity's 24,000-byte skill-body limit. The root skill
keeps its workflow gates and points to one shared reference for routing details.

The three marketplace catalogs select `plugins/engineer`. Claude command
wrappers and the Windsurf rule and workflow point into the same skill
directory. The Windsurf files apply when the repository root is open. The
plugin declares no MCP servers, hooks, agents, or rules: the build accepts only
an allowlisted set of plugin-root entries, so new activation surface fails until
it is reviewed. Lint checks the catalogs and workspace pointers. Build
verification compares the committed bundle with the generator output.

The DeepSeek Harness tarball takes its identity and full `skills/` payload from
that build. Its npm metadata maps `engineer` to `devsolux-engineer`. Its bundle
patch inserts one uniquely named instance of DSH's built-in filesystem
provider. The provider scans only the package's skill directory, found through
Node's package resolution from the composed profile. Existing providers retain
their configuration and DSH resolves duplicate skill names through its normal
catalog precedence. The archive has no lifecycle scripts or package dependencies.

The source archive contains research and eval expectations; the installable plugin
omits those directories. Sealed model-evaluation bundles use the existing narrower
capture allowlist so the model cannot see grading expectations. Illustrative
fixtures are never sufficient evidence for a completed real operation.

Build inputs are allowlisted; symlinks are rejected. An ownership/hash manifest
prevents overwriting modified generated files. This is local accidental-change
protection, **not a signature or an authenticity trust root**. Review and pin the
Git revision when distributing through a marketplace.

Installation, execution, verification, and publication are distinct operations.
Offline gates do not install a plugin, and successful installation does not prove
activation, authorization, security, or workflow quality in a host.

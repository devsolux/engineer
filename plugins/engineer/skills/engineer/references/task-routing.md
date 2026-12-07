# Engineer task routing and examples

**Last verified**: 2026-12-07 · **Review cadence**: 3 months

Use these routes and examples with the binding requirements in the root `SKILL.md`. Read only the sections for the current task.

## Contents

- [Routing](#routing)
- [End-to-end flows](#end-to-end-flows)
- [Audit output](#audit-output)
- [Scripts](#scripts)
- [Partner skills](#partner-skills)

## Routing

Load **1 router + 2-4 leaf modules** max per task. Full table: **`references/MANIFEST.md`**.

| Request | Start here |
|---|---|
| Session / stack detect | `project-detect.md` |
| Public/OSS repository setup, contribution, workflow, security, release or ship | `oss-maintainer.md` + signing/enforcement as needed |
| Codex / Claude Code / Hermes / CLI capability adaptation | `coding-agent-hosts.md` → capability playbooks or host-specific module as needed |
| Hermes profiles / memory / curator / cron / gateway / tools | `hermes-agent-integration.md` + coding-agent-hosts |
| Autonomous measured code/config experiment loop | `autonomous-experimentation.md` + prompt-optimization or domain module |
| SDK / API / CLI / plugin / contributor developer experience | `developer-experience.md` + API/OSS/browser modules as needed |
| UI / components / forms | `frontend.md` → design-patterns, design-system, design-taste |
| Tokens / a11y / dashboards | `design-system.md`, `design-accessibility.md`, `design-patterns.md` |
| Motion / density | `design-motion.md` |
| Infographic, diagram, editorial image, thumbnail, logo, watermark, or social/banner asset | `visual-communication.md` → design-system + platform owner |
| Landing / CTAs | `conversion-ui.md` + `design-taste.md` (+ unmachined) |
| SEO / SEA / AI answers / robots / llms.txt | `web-discovery-engineering.md` → seo-metadata + analytics/privacy as needed |
| Auth / sessions | `backend-auth.md` |
| Schema / RLS | `backend-database.md` |
| Server Actions / handlers | `backend-api.md` |
| Queues / workers / async jobs | `background-jobs.md` (+ `python.md` for Python workers) |
| Multi-tenant orgs / invites / seats | `backend-multitenant.md` → database + auth + billing |
| Audit trail / compliance events | `audit-log.md` |
| Cloud/VPS/container/IAM/network hardening; AWS / GCP / Vercel / Cloudflare / Fly / Railway / Render / Netlify / IaC choice, limits, pricing | `infra-security.md` (+ backend-security); provider depth `cloud-aws.md`, `cloud-gcp.md`, `cloud-vercel.md`, `cloud-platforms-iac.md` |
| SOC 2 / ISO 27001 / compliance controls / audit readiness | `compliance-controls.md` + audit-log |
| Seat / quantity billing | `billing-seats.md` + `billing-stripe.md` |
| Metered / usage billing | `billing-metered.md` + webhooks + jobs |
| Stripe / billing | `billing-stripe.md`, `backend-webhooks.md` |
| Feature flags / kill switch | `feature-flags.md` |
| Rust code / crate API / errors / clippy / borrow checker; review a crate or diff; port C / C++ / Python / Go / JS / TS to Rust; Axum service | `rust-idioms.md` (+ `rust-systems.md` for async, `unsafe`, crates, docs, tests, perf) → `rust-review.md` (existing code), `rust-port.md` (ports), `rust.md` (services) |
| Python / FastAPI / workers / AI service | `python.md` |
| Refactor / tech-debt structure | `refactoring.md` |
| Skill package authoring | `skill-authoring.md` |
| CI / scanners / rate-limit gates | `enforcement.md` → `enforcement-rules.md` + `scripts/engineer-scan.sh` |
| E2E Playwright setup | `frontend-testing.md` + `templates/playwright/` |
| Browser QA / dogfood / screenshots | `browser-qa.md` → frontend-testing (+ gstack browse/qa if installed) |
| Untrusted package-backed HTML preview | `secure-package-html-preview.md` + browser-qa |
| Repeated identical terminal/tool failures | `agentic-engineering.md` (loop-avoidance) |
| Browser agent / authenticated browsing / downloads / page-derived URLs | `browser-agent-security.md` + browser-qa |
| Behavioral UX / ethical persuasion | `behavioral-design.md` + design-patterns + accessibility |
| Product launch / marketing surfaces | `product-marketing.md` → conversion-ui + analytics + browser-qa |
| GTM product plumbing / PQL / attribution | `gtm-engineering.md` + product-analytics |
| Campaign, trial cohort, waitlist, partner push, giveaway, or social CTA entering an existing funnel | `campaign-funnel-integration.md` + gtm-engineering + product-analytics |
| KPI tree / event taxonomy / experiments | `product-analytics.md` |
| Pricing/revenue goal → product architecture | `product-business-engineering.md` + billing modules |
| Company management system, executive workflow, people operations, finance/legal ops, or cross-functional controls | `company-operating-system.md` → product-business-engineering + affected control modules |
| Cross-repo change / venture ownership / workspace policy or health impact | `portfolio-context.md` (facts only; strategy → the private strategy skill) |
| OTel / Sentry | `observability.md` + `templates/lib/instrumentation.ts` |
| Partner skill boundaries | `composition.md` (portage handoff, gstack loop catalog) |
| Plan artifacts (PVE) | `templates/plan-artifact.schema.json` + `plan.sample.json` + `scripts/validate-plan.sh` |
| Sidequest detour / plan branches / fleet of active plans | `workflows.md` (branch-per-plan + sidequest + hygiene) + `scripts/plan-fleet-status.sh` |
| Outer loop / risk gates / verify loops | `workflows.md` + `/engineer-loop-agent` |
| Codebase vulnerability hunt / "find vulnerabilities" / pen-test-style source review / security findings with evidence | `security-audit.md` → `security-attack-classes.md` + `security-audit-domains.md` per wave (+ backend-security / ai-security as the target dictates) |
| AI tools / MCP / skill install risk | `ai-security.md` (+ backend-security for HTTP) |
| MCP OAuth / tools / roots / sampling / elicitation | `mcp-security.md` + `ai-security.md` |
| Third-party skill/plugin/dependency provenance; candidate skill trust decision | `skill-supply-chain.md` + documentation scanner + `skill-admission.sample.json` (+ `agent-security` vet-incoming before any install/scaffold, binding when installed) |
| Malware / dropper / obfuscated payload / supply-chain implant | `malware-detection.md` (+ `agent-security` scan-repo/vet-incoming when installed, else `check-oss-leaks.sh` Tier-1) |
| Destructive GitHub repo-lifecycle op (delete/rename/transfer/archive/privatize), agent-held GitHub credentials, or acting on untrusted fetched content (web/search/tool/MCP output, pasted docs) | `ai-security.md` + `agent-security` when installed (repo-guard + harden-check for repo ops; scan-content tripwire + its untrusted-content behavioral contract for fetched content); exact-repo confirmation always |
| Product AI feature shape | `ai-boundary.md` (+ `python.md` if FastAPI) |
| RAG / semantic search / pgvector | `backend-pgvector.md` (+ multitenant RLS) |
| Keyword / product search (FTS) | `backend-fts.md` |
| Support admin / impersonation | `backend-admin.md` + `audit-log.md` |
| Eval / harness choice | `ai-evals.md` |
| Prove real skill behavior | `skill-behavior-evals.md` + captured run artifact |
| Measure engineer quality / telemetry / regression trends | `engineer-telemetry.md` + skill-behavior-evals |
| Agent loop / orchestration / checkpoints | `agentic-engineering.md` + `prompt-optimization.md` |
| Long session / context compaction / memory loss over time / degrading output / ongoing-cron agents | `long-horizon-agents.md` + `agentic-engineering.md` |
| Durable memory / preferences / summaries / checkpoint retrieval | `agent-memory.md` + `agentic-engineering.md` |
| Multi-agent delegation / parallel workers / joins | `multi-agent-orchestration.md` + `agentic-engineering.md` |
| Cross-CLI mailbox / ring bus / coordination transport | `coordination-transports.md` + `multi-agent-orchestration.md` |
| Switch coding providers with grounded job state | `coding-agent-hosts.md` + `composition.md` (Portage remains separate) |
| Prompt injection / social engineering / agent exploit defense | `agent-red-teaming.md` + `ai-security.md` |
| Suspected agent compromise / poisoned memory / unauthorized action | `agent-incident-response.md` + `ai-security.md` |
| High-impact ambiguous engineering decision | `decision-engineering.md` (+ Council when explicitly requested) |
| Published or durable prose, UX copy, UI review, and artifact plans/audits/docs | `output-quality.md` + unmachined |
| Sycophancy / confident error / correction-flip / calibrated abstention / verify-before-asserting | `epistemic-honesty.md` (+ output-quality) |
| PRD / goal / acceptance traceability | `prd-to-evidence.md` + `templates/agentic/` |
| Whole-product business logic, full-stack test/debug, or confidence audit | `system-assurance.md` → prd-to-evidence + affected domain modules |
| Completion proof / false-done prevention | `prd-to-evidence.md` + `completion-receipt.sample.json` |
| Placeholder, mock, TODO, scaffold, "for now", lazy partial implementation, or false-done risk | `implementation-completeness.md` → prd-to-evidence + code-quality |
| Bug fix / hotfix / workaround / "quick fix" / recurring incident | `root-cause-engineering.md` → system-assurance debug loop (browser-qa when a UI surface is touched) |
| Greenfield SaaS | `workflows.md` + system-architecture |
| Stack / library / competitor research | `deep-research.md` (outline → deep → report) |

**Disambiguation**: "design a schema" → backend-database (not design-system). "design the dashboard" → design-patterns + frontend. "make it look good" / "too generic" → design-taste. "research X libraries" → deep-research (not growth). "audit the security of X" (rubric score) → audit; "find vulnerabilities in X" → security-audit; "attack our agent" → red-team. "review this crate" / "make it idiomatic" → rust-review (not security-audit); "port X to Rust" → rust-port (not deep-research).

## End-to-end flows

| Request | Pipeline (see MANIFEST / workflows for depth) |
|---|---|
| New UI feature | design-taste → design-system → design-patterns → frontend (streaming / a11y at need) |
| New form / auth | design-patterns → frontend → backend-auth → backend-database |
| Mutation / API | backend-api → backend-auth → backend-database → data-layer |
| Async / email / export / webhook side effects | background-jobs → webhooks/api → observability |
| Multi-tenant feature | backend-multitenant → database → auth → billing |
| Python service / worker / AI API | python → **ai-boundary** → ai-security → api-data-flows → auth/supabase as needed → enforcement |
| Stripe | billing-stripe → webhooks → background-jobs → database → cso |
| Ship | deploy-ops → backend-security → infra-security → enforcement → gstack /ship |
| Landing launch | seo-metadata → conversion-ui → growth-funnels → frontend-performance |
| Refactor module / skill | refactoring → domain modules → verify baseline |
| Recurring capability | capability-promotion → reuse/extend/create decision → behavioral evidence → governed install |
| Deep research decision | deep-research outline → deep → report → **plan** (no code until pick) |
| Browser QA | coverage matrix → isolated lanes → evidence → fix → promote regression to Playwright |
| Product launch | product-marketing → conversion → analytics/GTM → perf/a11y → browser QA |
| Business-ready feature | product-business-engineering → domain build → analytics → verification |
| Company operating system | company truth → authority/policy → controls/workflows → integrations → evidence/appeals → assurance |
| Whole-system assurance | goals/rules → journeys/state transitions → boundary contracts → layered tests → runtime signals → residual risk |
| Codebase security audit | reconnaissance → coverage ledger → hunting waves → coverage critic → refutation by a fresh verifier → record verification → target-neutral report (a clean run reports zero findings and says so) |
| Autonomous experiment | freeze oracle/budget → baseline → one change → evaluate → ledger → keep/discard → independent promotion |
| Developer journey | persona/job → clean quickstart → first result → recovery → live audit → regression |

## Audit output

```markdown
## engineer audit: [target]
**Modules**: [list]
**Score**: [0-100 or pass/fail per rubric]

### Critical
- [file:line] (observed|inferred) issue → fix (module)

### Warning
- ...

### Enforcement gaps
- [rule]: recommend script/CI

### Passed
- [brief]
```

## Scripts

Run these from the target app repository.

```bash
# In target app
bash scripts/engineer-scan.sh --strict
bash scripts/engineer-scan.sh --backend --json
bash scripts/check-rls-migration.sh supabase/migrations/*.sql
bash /path/to/engineer/scripts/engineer-health.sh
supabase test db
```

Maintainer/CI validator and evidence-tool invocations: **`references/MANIFEST.md`** (Maintainer / CI catalog). Deep-research validator invocations: **`references/deep-research.md`**.

Copy from `templates/github/`, `templates/playwright/`, `templates/agentic/`, `templates/product-metrics/`, `templates/lib/`, `templates/supabase/tests/`, `templates/rust/`, `templates/research/`.

## Partner skills

| Skill | When |
|---|---|
| `unmachined` | Published/durable prose, UX copy, and UI anti-slop gate; skip routine technical chat, status, and debug handoffs unless explicit or project-enabled |
| `agent-security` (any variant) | **Default supply-chain gate when installed** — scan-repo, vet-incoming, repo-guard/harden-check, scan-content. A more specific locally installed variant supersedes the public one. If none installed, fall back to `check-oss-leaks.sh` + skill-supply-chain + malware-detection + ai-security and disclose the downgrade. Depth: `composition.md` |
| `skill-creator` | Skill creation or modification; load its current authoring and validation contract |
| `superpowers` | Optional separate methodology when its mandatory TDD/subagent workflow has a distinct advantage; Engineer gates remain binding |
| `council` | Optional deep deliberation for consequential ambiguous decisions; never routine coding |
| a business-knowledge reference skill (private, if installed) | Business-depth knowledge inside engineering work (pricing/unit economics, fundraising/legal context, negotiation, GTM depth); reference only - decisions stay with the user or the strategy owner |
| vercel `react-best-practices` | React/Next performance |
| `cro` | Funnel experiments |
| gstack `cso` / `qa` / `ship` / `investigate` / `plan-eng-review` | Security archaeology, browser QA, deploy ritual, debug, eng plan lock |
| gstack `plan-devex-review` / `devex-review` / `retro` | Optional planned/live developer-experience and retrospective specialist passes |
| `research` / `research-deep` / `research-report` | Standalone deep-research pack (same phases as `engineer research*`) |
| a cross-CLI handoff skill (private, if installed) | Cross-CLI job handoff mid-session (recipe in composition.md) |
| a quota-visibility / notification-ring skill (if installed) | Optional quota visibility and cross-CLI notification transport; never orchestration authority |
| a config-isolation skill (private, if installed) | Claude multi-account isolation |

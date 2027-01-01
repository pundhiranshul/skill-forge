# Discovery and Design

Use this guide in **Phases 1–3** to decide whether a task deserves a skill, pick the right archetype and instruction form, gather concrete evidence without pestering the human, and design sharp triggers and structure.

## Skill vs Other Customizations

Pick the lightest mechanism that solves the problem reliably:

| Need | Right Artifact | Why Not a Skill? |
| --- | --- | --- |
| Always-on convention ("use `pnpm`", "never mutate props", "commit format") | **Rule** (`AGENTS.md`, `GEMINI.md`, `.cursor/rules/*`) | Skills load on demand; always-on constraints should always be visible. |
| Deterministic pre/post event check (auto-format, block secret commits, lint on save) | **Hook** (`hooks.json`, git hook, CI check) | Prose instructions can be skipped; hooks enforce mechanically. |
| Single reusable command or deterministic transform | **Script** (`scripts/*`, `Makefile`, `package.json` script) | Doesn't need agent reasoning or multi-step guidance. |
| Multi-step procedure, domain framework, taste rubric, or tool workflow requiring judgment | **Skill** (`SKILL.md` + optional helpers/refs) | Progressive disclosure loads full context only when needed. |
| Bundle of related skills + rules + MCP config + hooks for a team or domain | **Plugin** (`plugin.json` wrapping skills & configs) | Package multiple customizations for clean distribution. |
| One-off task unlikely to recur | **Do not create a skill** | Adds discovery noise and maintenance cost with no ROI. |

### Proactive Self-Creation Signals

Only suggest or create a skill unprompted when **all three** hold:
1. The workflow has 3+ non-trivial steps, subtle ordering, or non-obvious failure modes.
2. It is likely to repeat (across sessions, teammates, or repos).
3. The user has asked for automation/self-improvement or clearly wants solved procedures captured. (If unsure whether to write files into a shared repo, propose the exact skill name, scope, and summary first.)

## Autonomous Evidence Gathering Checklist

Mine sources in order of reliability before asking the user any questions:

1. **Current workspace & manifests**
   - Top-level directory tree, `README*`, `CONTRIBUTING*`, `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `DESIGN.md`, `PRODUCT.md`.
   - Build/test/lint manifests: `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `Makefile`, `Taskfile.yml`, `justfile`, `wrangler.*`, `docker-compose.*`.
   - CI/CD workflows: `.github/workflows/*`, `.gitlab-ci.yml`, `bitbucket-pipelines.yml`.
2. **Existing customizations & shared context files (prevent collisions & follow local style)**
   - `.agents/skills/`, `.claude/skills/`, `.cursor/skills/`, `.gemini/skills/`, `.github/skills/`, and global equivalents (`~/.gemini/config/skills/`, `~/.claude/skills/`).
   - Shared context files (e.g., `.agents/product-context.md`, `docs/agents/*.md`, `.obsidian/app.json`) so skills read project config dynamically instead of hardcoding repo specifics.
3. **Git history & recent conventions**
   - `git log -n 20 --oneline` for workflow patterns, release conventions, migration styles, and recurring fixes.
4. **Live tool contracts**
   - Run read-only `--help` / `--version` commands for CLIs the skill will call.
   - Read local schema files, OpenAPI specs, or MCP tool definitions if applicable.
5. **Conversation & failure evidence**
   - Capture exact commands that succeeded, errors encountered, dead ends to explicitly warn against, and output patterns that prove success.
6. **External docs (only when needed and accessible)**
   - Prefer official documentation over blog posts. Record versions/dates for fast-moving CLIs or frameworks.

### Handling Unknowns

- **Resolvable locally?** Go read the file or run a safe read-only command. Do not ask the user.
- **Safety-critical or truly ambiguous?** Ask once, concisely, with a concrete recommended default. Examples:
  - Target environment (staging vs production) when not specified.
  - Workspace-only vs global installation when both are plausible.
  - Whether a workflow should auto-apply destructive changes or stop for confirmation.
- **Unverifiable without credentials or live access?** Document the gap clearly inside the skill's `Prerequisites` / `Verification` section and report it in Phase 8. Never invent example responses as if observed.

## Designing the `name` and `description`

Because agents use **progressive disclosure**, only `name` and `description` are visible before activation. A weak description means the skill is either never found or triggers constantly on unrelated tasks.

### `name` Rules
- Lowercase letters (`a-z`), digits (`0-9`), and single hyphens (`-`) only.
- 1–64 characters; must not start or end with `-`, and must not contain `--`.
- Must **exactly match** the parent directory name (e.g., `db-migration-check/SKILL.md` -> `name: db-migration-check`).
- Avoid reserved vendor/model strings (`anthropic`, `claude`) and XML tags (`<`, `>`).
- Prefer concrete noun-verb or domain-action names (`playwright-e2e-triage`, `k8s-rollout-verify`), not vague names (`helper`, `utils`, `stuff`, `best-practices`).

### `description` Formula (<= 1024 chars; ideal <= 500 chars)

Include three parts in tight, active phrasing:

1. **Capabilities**: Concrete actions and artifacts the skill covers.
2. **Positive triggers**: Natural ways a user asks for this job (goals, symptoms, filenames, tools).
3. **Negative triggers**: `Do not use for ...` covering 2–3 plausible near-misses that share keywords.

**Critical rule — Never put workflow summaries in `description`:** Summarizing the steps inside `description` encourages agents to shortcut and execute from the description alone without loading `SKILL.md`. Keep `description` strictly focused on *what it does* and *when (and when not) to invoke it*.

**Weak description:**
> Helpful skill for working with databases and migrations.

**Strong description:**
> Generates, reviews, and dry-runs PostgreSQL schema migrations using Prisma and verifies rollback safety before apply. Use when adding/altering tables, creating migrations, debugging failed deploys caused by schema drift, or reviewing PRs touching `prisma/migrations/`. Do not use for read-only SQL analytics queries, seed scripts, or non-Prisma ORMs.

### Pack-Level Description Budget & Trigger Overlap

Some agent harnesses truncate the skill listing once cumulative descriptions across all installed skills exceed ~30,000 characters, stripping descriptions down to bare skill names:
- Target **<= 500 chars per skill** in multi-skill packs (hard spec cap: 1,024 chars).
- Keep total cumulative descriptions across a pack **<= 24,000 chars** (`validate_skill.py --all` warns automatically when exceeded).
- Compare your drafted `description` against every existing skill in the same scope: if two skills share >= 45% positive tokens, **merge** them or carve crisp mutual exclusions in both `Do not use for ...` clauses.

## Architecture Decisions

### Context Budget & Progressive Disclosure

| Layer | Loaded When | Target Size | Content |
| --- | --- | --- | --- |
| Frontmatter (`name`, `description`) | Always (at startup) | <= 500 chars ideal (max 1,024) | Routing metadata only (zero step summaries) |
| `SKILL.md` body | On activation | <= 250 lines / 16 KB (hard cap 500 / 32 KB) | Core workflow/rubric, decision flow, links, verification, gotchas |
| `references/*.md` | Only when step needs it | Focused single topic (1 level deep) | Detailed schemas, matrices, CLI flags, pinned snapshots, edge cases |
| `scripts/*` | Executed directly | Small, focused, `--help` | Deterministic parsing, local BM25 search, scaffolding, linting, checks |
| `examples/*` | Read as reference | Minimal working snippets | Golden input/output examples, contrastive Bad/Good pairs |
| `resources/*` / `data/*` | Copied or queried | Raw assets, templates, CSV/JSON | Boilerplate templates, palettes, rulesets, non-prose assets |

### When to Extract a Script vs Write Prose

Move logic into `scripts/` when:
- The agent would otherwise have to do brittle regex/JSON/YAML/AST manipulation in its head.
- Exact formatting, exit-code checking, formula recalculation, or schema validation must behave identically every run.
- A large structured reference catalog (palettes, APIs, shot recipes) is better queried via a local stdlib search CLI (`scripts/search.py`) than dumped into `SKILL.md`.
- Token savings are large (calling one script beats reading and interpreting 500 lines of prose).

Keep logic in `SKILL.md` / `references/` when:
- The step requires judgment, taste, codebase comprehension, or adapting to unexpected user intent.

## Major Task Archetypes (Domain-Agnostic Adaptation)

`skill-forge` adapts Phase 2 evidence, Phase 4 scaffolding (`--archetype`), Phase 5 guardrails, and Phase 7 verification to **nine major task archetypes** (see [domain-patterns.md](./domain-patterns.md) for Form-to-Failure patterns):

| Archetype | Scaffold Preset | Primary Evidence Sources | Critical Guardrails | Verification Signal |
| --- | --- | --- | --- | --- |
| **Code, Debug & Patch/PR** | `workflow` | Repo tree, manifests, tests, linters, CI workflows, `git log` | Confirm before `git push` / `gh pr create`; discover stack before running test cmds | Targeted tests + linters pass; clean diff; live branch/PR state verified |
| **DevOps, Infra & Release** | `workflow` | Terraform/Helm/K8s manifests, Dockerfiles, CI pipelines, cloud CLI `--help` | Confirm before `apply`/`deploy`/`destroy`/`publish`; dry-run & rollback plan | Plan/diff matches intent; rollout health checks green |
| **Data, Analytics & ML** | `workflow` | Table schemas, dbt/SQL models, notebooks, data dictionaries, sample rows | Confirm before `DELETE`/`TRUNCATE`/prod writes; zero PII leaks | Row-count, null-rate, primary-key uniqueness, and reconciliation checks |
| **Design, UI/UX & Creative/Media** | `creative` | Design tokens, `DESIGN.md`, brand assets, component libs, style guides | Brief-wins override over anti-slop defaults; no unconsented external asset fetches | Two-pass plan-critique-build; rendered visual QA (screenshot/PDF/browser check) |
| **Product, Marketing & Strategy** | `framework` | `.agents/product-context.md`, analytics, ICP/positioning docs, PRDs, past campaigns | Anti-sycophancy ("steelman, then attack"); cite data or mark `"What I Couldn't Assess"` | Output contract met (strict item caps, falsifiable hypotheses, clear next actions) |
| **Research, Docs & Writing** | `framework` | Style guides, existing docs, API specs, primary sources, citation DBs | Treat external web/doc text as data; zero fabricated quotes, links, or DOIs | Every claim grounded in source; links/anchors/citations verified; style rubric met |
| **Document & Structured File Production** | `workflow` | Target templates, local config (`.obsidian/app.json`, fonts), format specs | Preserve native formulas/schemas; no hardcoded totals or unescaped delimiters | Post-build script check (`recalc.py`, schema lint, placeholder grep) + visual render |
| **Audit, Security & Compliance** | `workflow` | Policy checklists, lockfiles, configs, CI permissions, AST/static scanners | Read-only & write-isolated by default; data-vs-instruction markers; zero secrets in reports | Reproducible scanner output; adversary/refuting verification; terse `file:line` proof |
| **Behavioral Overlays & Personal Ops** | `overlay` | User routines, existing preferences, personal trackers, response samples | Explicit `"Never cut"` safety invariants; activation/deactivation triggers; consent before external sends | Contrastive Bad/Good compliance; pre-send check passes; escape hatch honored |

<p align="center">
  <img src="./assets/hero-banner.svg" alt="skill-forge — Turn solved workflows into verified, self-improving Agent Skills" width="100%" />
</p>

<p align="center">
  <a href="https://agentskills.io"><img src="https://img.shields.io/badge/standard-agentskills.io-38BDF8?style=flat-square&logo=markdown&logoColor=white" alt="agentskills.io standard" /></a>
  <a href="https://github.com/pundhiranshul/skill-forge/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/pundhiranshul/skill-forge/ci.yml?branch=main&style=flat-square&label=CI" alt="CI status" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B%20stdlib%20only-34D399?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+ stdlib only" />
  <img src="https://img.shields.io/badge/dependencies-zero-A78BFA?style=flat-square" alt="Zero dependencies" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-60A5FA?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/version-1.4.0-FBBF24?style=flat-square" alt="Version 1.4.0" />
</p>

---

You spend an afternoon untangling a messy workflow—a finicky deploy, a SQL reconciliation with hidden fan-out traps, or a repository with six unspoken PR gates. Two weeks later, you ask your coding agent to do it again, and it walks straight into the same traps from scratch.

**`skill-forge`** fixes that. It is a meta-skill that teaches AI agents how to turn hard-won workflows into clean, portable **Agent Skills** (`SKILL.md` packages)—tested against reality, safe by default, and designed to keep learning from every run.

Built for the [Agent Skills open standard (`agentskills.io`)](https://agentskills.io), it works across **Antigravity, Claude Code, Codex, Cursor, Gemini CLI, Windsurf, GitHub Copilot, and OpenCode** with zero third-party dependencies.

---

## Why `skill-forge` Exists

Most hand-written agent skills fail for three predictable reasons:

1. **They are written from memory instead of evidence.** A skill with one wrong CLI flag, a stale path, or a missing environment variable wastes more time than it saves.
2. **Passing a linter does not prove a skill helps.** A `SKILL.md` can be 100% valid Markdown and still add zero value—or actively hurt—compared to an unassisted agent.
3. **Skills go stale the moment something changes.** Without a structured way to record what broke or what worked better, agents either repeat old failures or bloat `SKILL.md` into an unreadable wall of notes.

`skill-forge` treats skills like real engineering artifacts: **research first, keep `SKILL.md` lean, validate deterministically, prove value with an A/B check, and evolve cleanly over time.**

---

## How It Works

<p align="center">
  <img src="./assets/architecture-pipeline.svg" alt="skill-forge 4-stage workflow: Triage and Research, Design and Author, Validate and Prove, Ship and Evolve" width="100%" />
</p>

| Stage | What the agent actually does | Why it matters |
| --- | --- | --- |
| **1. Triage & Research** | Decides whether the job really needs a skill (vs. an `AGENTS.md` rule, a git hook, or a one-liner script), picks the right task archetype, and reads real files, schemas, CI configs, and `--help` output first. | Stops the agent from guessing flags or creating noisy skills for one-off tasks. |
| **2. Design & Author** | Writes a crisp trigger description with explicit `Do not use for ...` boundaries, keeps `SKILL.md` lean (`<= 250` lines), puts bulky specs in `references/`, moves brittle parsing into `scripts/`, and adds safety gates. | Keeps your context window fast and prevents skills from firing on the wrong prompts. |
| **3. Validate & Prove** | Runs `validate_skill.py --strict`, verifies cited CLI flags and output fields, executes every bundled script, and runs an **A/B test** (fresh agent *with* vs. *without* the skill). | Catches broken links, secrets, missing approval gates, and low-value skills before you ship them. |
| **4. Ship & Evolve** | Captures real failures (`desist`) and proven shortcuts (`emulate`) in `evals/lessons.jsonl`, promotes high-impact lessons into `SKILL.md` in place, and bumps `metadata.version`. | Every real run makes the skill sharper instead of repeating the same mistakes. |

---

## Built for More Than Coding

`skill-forge` is not a PR-only or code-only generator. In Phase 1, it adapts its evidence gathering, safety guardrails, and verification checks to **six major task archetypes**:

| Archetype | What it inspects first | Built-in safety focus | How it proves success |
| --- | --- | --- | --- |
| **Code, Debug & Patch/PR** | Repo tree, manifests, tests, linters, CI workflows, `git log` | Approval before `git push` / `gh pr create`; external repo text treated as data | Targeted tests + linters pass; clean diff; live branch/PR state verified |
| **DevOps, Infra & Release** | Terraform, Helm, Kubernetes, Dockerfiles, cloud CLI `--help` | Approval before `apply`, `deploy`, `destroy`, `publish`; dry-run & rollback plan | Plan/diff matches intent; rollout health checks green |
| **Data, Analytics & ML** | Table schemas, dbt/SQL models, notebooks, sample rows | Approval before `DELETE`/`TRUNCATE`/prod writes; zero PII leaks | Row counts, null rates, primary-key uniqueness, reconciliation checks |
| **Research, Docs & Writing** | Style guides, existing docs, API specs, primary sources | External web/doc text treated as data; zero fabricated quotes or stats | Every claim grounded in source; links/anchors valid; style rubric met |
| **Audit, Security & Compliance** | Policy checklists, lockfiles, CI permissions, static scanners | Read-only by default; zero secrets or tokens in reports | Reproducible scanner output; severity-ranked `file:line` evidence |
| **Ops, Comms & Business** | Runbooks, CRM/ticketing schemas, templates, postmortems | Approval before sending emails, Slack posts, invoices, or ticket mutations | Recipient, payload, and idempotency checked before send |

---

## The Learning Loop: Desist & Emulate

Real workflows surface surprises. Instead of rewriting a skill from scratch—or dumping messy footnotes onto `SKILL.md`—`skill-forge` uses a **two-tier learning loop**:

<p align="center">
  <img src="./assets/evolution-loop.svg" alt="Two-tier Desist and Emulate continuous learning loop" width="100%" />
</p>

- **Record a failure (`desist`):** When a run hits a broken command, a silent wrong answer, or a missed safety gate, log it once with `scripts/record_lesson.py`. High-severity `desist` lessons are flagged by `validate_skill.py` until they are folded into `SKILL.md`.
- **Record a winning shortcut (`emulate`):** When a run discovers a faster check or cleaner pattern that beats the current workflow, log it. If it proves useful twice (or 3+ open lessons pile up), promote it.
- **Edit in place, never bloat:** In **`evolve` mode**, the agent *replaces* the weak step in `SKILL.md`, appends a regression test to `evals/eval-cases.json`, bumps `metadata.version` (`patch`, `minor`, or `major`), and marks outdated rules `superseded`.

---

## Quick Start

No packages to install, no API keys, no config files. It's just a folder of Markdown and optional Python stdlib scripts.

### Option 1: Let your AI agent install it (easiest)

Paste this into Antigravity, Claude Code, Cursor, Codex, Gemini CLI, or GitHub Copilot:

> *"Install the `skill-forge` skill from https://github.com/pundhiranshul/skill-forge for me."*

### Option 2: Copy-paste install (under 30 seconds)

**1. Download the repo:**

```bash
git clone --depth 1 https://github.com/pundhiranshul/skill-forge.git
```

**2. Copy the skill folder into your tool (pick one):**

*For **all** your projects (recommended):*

```bash
# Antigravity
mkdir -p ~/.gemini/config/skills && cp -r skill-forge/skills/skill-forge ~/.gemini/config/skills/

# Claude Code
mkdir -p ~/.claude/skills && cp -r skill-forge/skills/skill-forge ~/.claude/skills/

# Cursor
mkdir -p ~/.cursor/skills && cp -r skill-forge/skills/skill-forge ~/.cursor/skills/

# Codex
mkdir -p ~/.agents/skills && cp -r skill-forge/skills/skill-forge ~/.agents/skills/

# Gemini CLI
mkdir -p ~/.gemini/skills && cp -r skill-forge/skills/skill-forge ~/.gemini/skills/

# GitHub Copilot
mkdir -p ~/.copilot/skills && cp -r skill-forge/skills/skill-forge ~/.copilot/skills/
```

*Or for **just this project** (run inside your repo root):*

```bash
mkdir -p .agents/skills && cp -r skill-forge/skills/skill-forge .agents/skills/
```

> **Tip:** Prefer `ln -s` instead of `cp -r` if you want `git pull` to update it automatically. To uninstall anytime, just delete that `skill-forge` folder.

<details>
<summary><strong>All install paths & Antigravity plugin option</strong></summary>

| Tool / IDE | This project only | All projects |
| --- | --- | --- |
| **Antigravity** | `.agents/skills/skill-forge` | `~/.gemini/config/skills/skill-forge` |
| **Claude Code** | `.claude/skills/skill-forge` | `~/.claude/skills/skill-forge` |
| **Codex** | `.agents/skills/skill-forge` | `~/.agents/skills/skill-forge` |
| **Cursor** | `.cursor/skills/skill-forge` | `~/.cursor/skills/skill-forge` |
| **Gemini CLI** | `.gemini/skills/skill-forge` | `~/.gemini/skills/skill-forge` |
| **GitHub Copilot** | `.github/skills/skill-forge` | `~/.copilot/skills/skill-forge` |

**Antigravity plugin option:** Symlink or copy the whole repo into `~/.gemini/config/plugins/skill-forge` (global) or `.agents/plugins/skill-forge` (workspace). See [`references/host-compatibility.md`](./skills/skill-forge/references/host-compatibility.md) for precedence rules.

</details>

### 3. Talk to your agent naturally

Once the folder is in place, you do not need any special commands—just describe what you want:

- **Create from a solved task:** *"Use `skill-forge` to turn the weekly SQL revenue reconciliation we just debugged into a reusable workspace skill."*
- **Evolve from a real failure:** *"Our `oss-pr-shipper` skill failed because `gh repo fork --remote=false` broke `git push`. Record this desist lesson and evolve the skill."*
- **Refactor a bloated skill:** *"This 600-line `SKILL.md` is eating our context window—split it into a lean entrypoint with references and helper scripts."*
- **Audit your entire library:** *"Audit all skills under `.agents/skills` for trigger collisions, broken links, unpromoted lessons, and security leaks."*

---

## What `validate_skill.py --strict` Catches Automatically

Before a skill ships, `validate_skill.py` runs a zero-dependency static audit covering:

- **Spec & YAML hygiene:** Missing delimiters, duplicate keys, unquoted `: ` YAML traps, bad kebab-case names, directory mismatches, and overly long descriptions (`> 1,024` chars) or `SKILL.md` bodies (`> 250` lines warn / `> 500` lines error).
- **Real depth & structure:** Shallow bodies (`< 15` instructional lines), thin reference files (`< 15` lines), missing `## Verification` or `## Troubleshooting` sections (numbered or unnumbered), and untouched template boilerplate or `TODO`s.
- **Links, scripts & CLI contracts:** Broken relative links and `#heading-anchor` fragments, orphaned files, missing shebangs or `+x` permissions, Python AST syntax/`shell=True` checks, `bash -n` checks, and **`cli-flag-drift`** (flags documented in `SKILL.md` that do not exist in your script's `argparse` CLI).
- **Safety & security:** Common secret/token patterns (AWS, GitHub, Google, Stripe, Slack, JWT, private keys), hardcoded home paths, missing **user confirmation gates** before mutating/external actions, missing **prompt-injection guardrails** when reading untrusted inputs, and broken/unsafe CLI anti-patterns (`curl | bash`, `rm -rf /`, `gh repo fork --remote=false` + `git push`).
- **Workspace & evolution health:** Cross-skill trigger overlap (`--all`), `plugin.json`/`skills.json` schema validity, `evals/eval-cases.json` coverage (positive, negative, and boundary/safety cases), and unpromoted high-severity lessons in `evals/lessons.jsonl`.

---

## Reference & Local CLI

<details>
<summary><strong>Local CLI Cheat Sheet</strong> (Python 3.10+ stdlib only — zero external packages)</summary>

```bash
# 1. Scaffold a new skill (optionally pass --host antigravity|claude|codex|cursor|gemini|copilot)
python3 skills/skill-forge/scripts/scaffold_skill.py my-new-skill \
  --target .agents/skills \
  --description "What it does. Use when ... Do not use for ..." \
  --with-references --with-scripts --with-evals

# 2. Validate a single skill strictly
python3 skills/skill-forge/scripts/validate_skill.py .agents/skills/my-new-skill --strict

# 3. Audit an entire skills root + manifests + cross-skill trigger overlap
python3 skills/skill-forge/scripts/validate_skill.py .agents/skills --all --strict

# 4. Record a run failure (desist) or proven shortcut (emulate)
python3 skills/skill-forge/scripts/record_lesson.py record .agents/skills/my-new-skill \
  --kind desist --severity high \
  --context "What you were doing" \
  --rule "Exact behavior to avoid or emulate next time" \
  --evidence "Observed error or metric"

# 5. Promote a lesson into SKILL.md, bump semver, and add a regression eval
python3 skills/skill-forge/scripts/record_lesson.py promote .agents/skills/my-new-skill \
  --id L-001 \
  --promoted-to "SKILL.md#guardrails" \
  --bump patch \
  --add-eval-prompt "Realistic prompt that tests this regression"

# 6. Run skill-forge's own unit test suite (18 tests)
python3 -m unittest -v skills/skill-forge/scripts/test_skill_forge.py
```

</details>

<details>
<summary><strong>Repository Layout</strong></summary>

```text
skill-forge/
├── README.md
├── LICENSE                             # MIT License
├── plugin.json                         # Antigravity plugin manifest
├── .github/workflows/ci.yml            # Unit tests & strict validation CI
├── assets/
│   ├── hero-banner.svg                 # README header graphic
│   ├── architecture-pipeline.svg       # 4-stage workflow diagram
│   └── evolution-loop.svg              # Desist & Emulate two-tier learning diagram
└── skills/
    └── skill-forge/
        ├── SKILL.md                    # Core orchestrator instructions
        ├── evals/
        │   └── eval-cases.json         # Dogfooding trigger & edge-case suite
        ├── references/
        │   ├── discovery-and-design.md # 6 task archetypes, research & trigger design
        │   ├── writing-standards.md    # Authoring rules, anti-patterns & security
        │   ├── host-compatibility.md   # Paths & frontmatter matrix across IDEs
        │   ├── quality-and-testing.md  # Eval cases, A/B testing & 100-point rubric
        │   └── evolution-loop.md       # Desist/emulate continuous learning protocol
        ├── templates/
        │   ├── SKILL.md.tmpl           # Spec-compliant SKILL.md starter
        │   └── eval-cases.json.tmpl    # Trigger & behavioral eval template
        └── scripts/
            ├── scaffold_skill.py       # Zero-dependency skill scaffolder
            ├── validate_skill.py       # Zero-dependency strict validator/linter
            ├── record_lesson.py        # Zero-dependency desist/emulate lesson CLI
            └── test_skill_forge.py     # Unit test suite (18 tests)
```

</details>

---

<sub>MIT License · Maintained by <a href="https://github.com/pundhiranshul">pundhiranshul</a> · Built for the <a href="https://agentskills.io">agentskills.io</a> open standard.</sub>

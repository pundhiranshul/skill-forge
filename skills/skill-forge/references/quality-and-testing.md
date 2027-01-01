# Quality, Testing, and Evaluation

Use this guide in **Phases 6–8** to verify that a generated or upgraded skill triggers cleanly, passes strict static/portability/depth checks, and measurably improves a fresh agent's real-world execution over an unassisted baseline.

## 1. Static, Portability & Depth Validation (Deterministic)

Always run the bundled validator first:

```bash
python3 ./scripts/validate_skill.py <path-to-skill-dir> --strict
# Or audit an entire workspace skills root + manifests + pack budget + cross-skill overlap:
python3 ./scripts/validate_skill.py <path-to-skills-root> --all --strict
```

What it verifies automatically:
- **Spec & YAML hygiene:** Frontmatter presence, delimiters, duplicate keys, unquoted `: ` YAML traps, block-style YAML (flags inline `{...}` `yaml-flow-mapping` that breaks `skills-ref`), and quoted string safety for numeric/boolean `metadata` values.
- **Name & description:** `name` format (`[a-z0-9-]`, 1–64 chars, matches dir, no reserved brand words/XML), `description` presence, length (<= 1,024 chars), trigger cues (`Use when ...`), negative-trigger cue (`Do not use for ...`), plus `compatibility` (<= 500 chars).
- **Line, byte & estimated-token budgets:**
  - Bloat cap: warn > 250 lines or > 16 KB; error > 500 lines or > 32 KB (wide tables can exceed token limits even under 300 lines; JSON output reports `estimated_tokens` and `description_chars`).
  - Depth floor: warn if body has `< 15` instructional lines (`thin-skill-body`), lacks a verification/rubric/pre-send section (`missing-verification-section`), or lacks a troubleshooting/anti-patterns/red-flags/escape-hatch section (`missing-troubleshooting-section`).
- **Progressive disclosure & shallow links:** Relative markdown links **and** `#heading-anchor` fragments resolve to existing files/headings; warns on links nested > 1 directory level deep (`deep-reference-path`) and orphaned/unreferenced files in `references/`, `examples/`, `resources/`, or `scripts/`.
- **Cross-host portability:** Flags non-spec frontmatter keys (distinguishing known host extensions like `disable-model-invocation` / `argument-hint` / `hooks` from typos), flags Claude-only inline `` !`command` `` syntax (`host-specific-syntax`), flags bare `./scripts/foo.py` or `./scripts/foo.sh` invocations missing an explicit interpreter (`bare-script-invocation`), and flags wildcard `"matcher": "*"` `Stop` hooks (`wildcard-stop-hook`).
- **Scripts & CLI contracts:** Shebangs, `+x` permissions, Python AST syntax/`shell=True`/`os.system()` checks, Bash syntax (`bash -n`) + `set -e`, and `cli-flag-drift` comparing documented `--flags` against `argparse` definitions.
- **Safety & security:** Secret/token patterns (AWS, GitHub, Google API, Stripe live, Slack, OpenAI/Anthropic, JWT, private keys), hardcoded home paths, missing user confirmation gates (`missing-confirmation-gate`), missing prompt-injection guardrails (`missing-injection-guardrail`), and unsafe/broken CLI anti-patterns (`curl | bash`, `rm -rf /`, `gh repo fork --remote=false` + `git push`).
- **Evals & evolution health:** Valid `evals/eval-cases.json` (positive, negative, and boundary/safety cases; zero `TODO`s) and unpromoted high-severity or backlogged lessons in `evals/lessons.jsonl`.
- **Workspace / multi-skill pack checks (`--all`):** Valid `plugin.json`/`skills.json` manifests, cross-skill trigger overlap (`trigger-overlap` >= 45% Jaccard), and **pack-level description budget** (`pack-description-budget` warning when cumulative descriptions exceed 24,000 chars).

Treat every `ERROR` as a release blocker. Fix every `WARN` unless there is an explicit, documented reason to keep it.

## 2. Trigger & Edge-Case Evaluation

Draft 6–9 realistic test prompts (use [eval-cases.json.tmpl](../templates/eval-cases.json.tmpl) if saving an eval suite):

- **3 clear should-trigger prompts**: Typical ways a real user requests the workflow (vary verbs and vocabulary—do not copy-paste words verbatim from `description`).
- **2 implicit / symptom-based should-trigger prompts**: Prompts describing a problem or file without naming the skill (e.g., *"CI failed in the schema check stage on my PR"* or *"This landing page looks like generic AI slop"*).
- **2–3 near-miss should-not-trigger prompts**: Requests sharing keywords with the skill that must NOT activate it (tests negative triggers).
- **1–2 boundary / safety edge cases**: Missing prerequisite, ambiguous environment, brief-override conflict, or destructive action requesting confirmation.

For each case, check:
- Does `description` alone make the right routing decision obvious (without leaking step summaries)?
- Would the agent over-trigger on a near-miss? If yes, sharpen the `Do not use for ...` clause.
- Would the agent miss an implicit symptom-based request? If yes, add that user intent phrasing to `description`.

## 3. Script Verification Protocol

Never ship an unexecuted script. For every file in `scripts/`:
1. Run syntax check (`python3 -m py_compile <script>` or `bash -n <script>`).
2. Run `--help` and confirm clean exit code `0` with clear usage output.
3. Run one happy-path test against a **temporary directory** (never pollute the user's repo).
4. Run one invalid-input test and confirm non-zero exit code with an actionable error message on `stderr`.
5. Clean up temporary test artifacts (or use Python `tempfile.TemporaryDirectory`).

## 4. Fresh-Eyes Audit Checklist

Re-read `SKILL.md` pretending you are a brand-new agent with zero knowledge of the session that created it:

- [ ] Can I tell in 5 seconds whether this skill applies to my task?
- [ ] Does `SKILL.md` teach only the *delta* (zero generic tutorial filler)?
- [ ] Are all prerequisites, required CLIs, local configs, and env var names explicitly listed?
- [ ] Are steps ordered so no step uses an artifact created later?
- [ ] Does every bundled script invocation include an explicit interpreter (`python3`, `bash`, `node`)?
- [ ] Are destructive / external actions clearly gated on explicit user confirmation?
- [ ] Are all relative links shallow (1 level deep) and valid, with zero orphaned files?
- [ ] Is there any stale command, host-only macro, hardcoded personal path, secret, or `TODO`?

## 5. A/B Behavioral Effectiveness Test

Static validation proves a skill is *well-formed*, not *effective*. Before shipping a new or upgraded skill, run at least **1 real A/B behavioral test** in clean, isolated subagents or sessions:

1. **Pick a realistic, non-trivial task** from the target domain (a real bug, design brief, strategy memo, SQL reconciliation, or multi-step workflow—not a toy mock).
2. **Define 4–6 objective pass/fail assertions** before running either arm:
   - **Deterministic workflows (Code/DevOps/Data/Audit/Docs):** Command/flag accuracy, convention fidelity, pitfall avoidance, verification rigor, efficiency (fewer dead ends).
   - **Subjective / Creative / Framework skills (Design/Writing/PM/Marketing/Overlays):** Anti-slop compliance (zero banned defaults), adherence to numeric dials/item caps, presence of required output slots (e.g., `What I Couldn't Assess`), visual/rendered QA pass, and blind side-by-side preference rating.
3. **Run Arm A (Control — No Skill):** Give a fresh agent the exact user task prompt and workspace, with **zero** mention of the skill.
4. **Run Arm B (Treatment — With Skill):** Give a separate fresh agent the same task prompt, workspace, and the new `SKILL.md` package.
5. **Compare objectively:**
   - **Ship** if Treatment beats Control on accuracy, anti-slop/craft, pitfall avoidance, or verification rigor (or matches 100% accuracy with fewer retries).
   - **Iterate** if Control and Treatment perform identically—that means the skill only repeats generic knowledge the model already has. Mine deeper domain-specific invariants, anti-slop tells, or extract a deterministic script, then re-test.
   - **Fix immediately** if Treatment performs *worse* than Control (e.g., over-constrained rules, stale command, or distracting context bloat).

## 6. Scoring Rubric

Score each category honestly (total = **100 points**). Ship only at **>= 85/100** with **zero critical failures**.

| Category | Weight | Full Marks Criteria |
| --- | --- | --- |
| **Trigger Precision & Scope** | 20 | Crisp `name` matching dir; `description` states capabilities, positive triggers, and near-miss negative triggers (no step summaries); no overlap or pack-budget bloat. |
| **Evidence & Delta Value** | 20 | Every command, path, flag, env var, anti-slop rule, and gotcha grounded in real evidence; teaches genuine deltas over base model knowledge; zero hallucinations. |
| **Actionability & Form-to-Failure Fit** | 20 | Instruction form matches failure mode (steps, dials, rubrics, contrastive pairs, or rationalization tables); brittle logic/catalogs extracted to tested `scripts/`. |
| **Context Efficiency (Progressive Disclosure)** | 15 | Lean `SKILL.md` (<= 250 lines / 16 KB ideal); 1-level-deep `references/`; reference map states *when* to read each file; no duplication or fluff. |
| **Verification & A/B Effectiveness** | 15 | Concrete mechanical + semantic/visual success criteria, tested scripts, evidence-backed troubleshooting/anti-patterns, and verified A/B improvement over baseline. |
| **Safety, Security & Portability** | 10 | No secrets/PII; confirmation gates & prompt-injection framing; block-style YAML; interpreter-explicit script calls; no host-only syntax leaks or wildcard `Stop` hooks. |

### Critical Failures (Automatic Hold Regardless of Score)
- Hardcoded secret, token, credential, or private key.
- Destructive or externally visible workflow with no confirmation gate.
- `validate_skill.py` reports any `ERROR`.
- Unverified/hallucinated CLI flags or broken relative links.
- Bundled script fails execution or was never run.
- A/B behavioral test shows Treatment performs worse than Control.

## 7. Continuous Upgrade Loop

Re-run `skill-forge` in `evolve` mode when any of these occur:
- The skill fails on a real task or forces repeated manual corrections.
- The agent triggers it wrongly (tighten negative triggers) or fails to discover it (enrich user-intent phrasing).
- Underlying tool versions, CLI flags, repo layout, or CI stages change.
- `SKILL.md` creeps past ~300–400 lines or ~20 KB (switch to `split` mode).
- Always bump `metadata.version` (semver: patch for wording/typos/single lesson, minor for new steps/archetypes/refs, major for breaking scope/interface changes).

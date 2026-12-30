# Quality, Testing, and Evaluation

Use this guide in **Phases 6–8** to verify that a generated or upgraded skill actually triggers correctly, passes strict static/depth checks, and measurably improves a fresh agent's real-world execution over an unassisted baseline.

## 1. Static & Depth Validation (Deterministic)

Always run the bundled validator first:

```bash
python3 ./scripts/validate_skill.py <path-to-skill-dir> --strict
# Or audit an entire workspace skills root + manifests + cross-skill overlap:
python3 ./scripts/validate_skill.py <path-to-skills-root> --all --strict
```

What it verifies automatically:
- Frontmatter presence, delimiters, duplicate keys, unquoted `: ` YAML traps, and valid safe-subset YAML.
- `name` format (lowercase `[a-z0-9-]`, 1–64 chars, no `--`, no leading/trailing `-`, matches directory name, no reserved brand words or XML tags).
- `description` presence, length (<= 1,024 chars), no XML tags, presence of trigger cues (`when` / `use`) and negative-trigger cue (`do not` / `don't` / `not for`).
- Optional `compatibility` length (<= 500 chars) and quoted string safety for numeric/boolean `metadata` values.
- `SKILL.md` line, character, and **depth** budgets:
  - Bloat cap: warn > 250 lines or > 16 KB; error > 500 lines or > 32 KB.
  - Depth floor: warn if body has `< 15` instructional lines (`thin-skill-body`), lacks `## Verification` (`missing-verification-section`), or lacks `## Troubleshooting` / `## Gotchas` (`missing-troubleshooting-section`).
- Relative markdown links **and** `#heading-anchor` fragments resolve to existing files and headings inside the skill package.
- No orphaned/unreferenced files in `references/`, `examples/`, `resources/`, or non-test `scripts/`.
- Scripts under `scripts/` have shebangs, executable permissions, valid Python AST (no `shell=True` / `os.system()`), and valid Bash syntax (`bash -n`) with `set -e`.
- `evals/eval-cases.json` (when present) parses as valid JSON, matches the skill name, includes positive and negative trigger cases, and has no leftover `TODO` placeholders.
- No untouched template boilerplate (`SKILL.md.tmpl`) or unresolved `TODO`/`TBD`/`FIXME`/`REPLACE_ME` markers.
- No hardcoded `/home/<user>/`, `/Users/<user>/`, or `C:\Users\<user>\` paths.
- No common secret/token patterns (AWS, GitHub, Google API, Stripe live, Slack, OpenAI/Anthropic, JWT, private keys) across markdown, resources, evals, and scripts.
- Safety & contract checks:
  - Confirmation gate check (`missing-confirmation-gate`) whenever `SKILL.md` runs mutating/external commands (`gh pr create`, `git push`, `kubectl apply`, `terraform apply`, `prisma migrate deploy`, `npm publish`, `rm -rf`, etc.).
  - Prompt-injection guardrail check (`missing-injection-guardrail`) whenever `SKILL.md` ingests untrusted external input (`gh search`, `CONTRIBUTING.md`, external repos, `curl`).
  - Thin reference check (`thin-reference-file`) if any `references/*.md` has `< 15` non-empty lines.
  - CLI flag drift check (`cli-flag-drift`) comparing `--flag` invocations in `SKILL.md` against `argparse` flags defined in bundled Python scripts.
  - Boundary/safety eval coverage check (`evals-missing-boundary`) in `evals/eval-cases.json`.
- In `--all` mode: valid `plugin.json`/`skills.json` manifests and cross-skill trigger overlap warnings.

Treat every `ERROR` as a release blocker. Fix every `WARN` unless there is an explicit, documented reason to keep it.

## 2. Trigger & Edge-Case Evaluation

Draft 6–9 realistic test prompts (use [eval-cases.json.tmpl](../templates/eval-cases.json.tmpl) if saving an eval suite):

- **3 clear should-trigger prompts**: Typical ways a real user requests the workflow (vary verbs and vocabulary—do not copy-paste words verbatim from `description`).
- **2 implicit / symptom-based should-trigger prompts**: Prompts describing a problem or file without naming the skill (e.g., *"CI failed in the schema check stage on my PR"*).
- **2–3 near-miss should-not-trigger prompts**: Requests sharing keywords with the skill that must NOT activate it (tests negative triggers).
- **1–2 boundary / safety edge cases**: Missing prerequisite, ambiguous environment, or destructive action requesting confirmation.

For each case, check:
- Does `description` alone make the right routing decision obvious?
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
- [ ] Are all prerequisites, required CLIs, and env var names explicitly listed?
- [ ] Are steps ordered so no step uses an artifact created later?
- [ ] Does every non-obvious command include exact flags and what success looks like?
- [ ] Are destructive / external actions clearly gated on explicit user confirmation?
- [ ] Are all relative links and anchors valid, with zero orphaned files?
- [ ] Is there any stale command, hardcoded personal path, secret, or `TODO`?
- [ ] Is every line earning its context cost (zero generic tutorial filler)?

## 5. A/B Behavioral Effectiveness Test

Static validation proves a skill is *well-formed*, not *effective*. Self-scoring a rubric in the same session that wrote the skill is prone to grade inflation. Before shipping a new or upgraded skill, run at least **1 real A/B behavioral test** in clean, isolated subagents or sessions:

1. **Pick a realistic, non-trivial task** from the target repository (a real bug, build/CI quirk, multi-step change, or onboarding question—not a toy 2-line mock).
2. **Define 4–6 objective pass/fail assertions** before running either arm:
   - Correctness / command accuracy (did it use the exact right flags/commands?).
   - Convention & architecture fidelity (did it follow repo-specific patterns without breaking unrelated files?).
   - Pitfall avoidance (did it avoid a known trap or anti-pattern?).
   - Verification rigor (did it actually verify the result with the right check?).
   - Efficiency (fewer dead-end attempts / wasted commands).
3. **Run Arm A (Control — No Skill):** Give a fresh agent the repo and the exact user task prompt, with **zero** mention of the skill.
4. **Run Arm B (Treatment — With Skill):** Give a separate fresh agent the same repo, the same user task prompt, and the new `SKILL.md` package.
5. **Compare objectively:**
   - **Ship** if Treatment beats Control on accuracy, pitfall avoidance, or verification rigor (or matches 100% accuracy with fewer errors/dead ends).
   - **Iterate** if Control and Treatment perform identically—that means the skill only repeats generic knowledge the model already has. Mine deeper repo-specific invariants, gotchas, or extract a deterministic script, then re-test.
   - **Fix immediately** if Treatment performs *worse* than Control (e.g., over-constrained instructions, stale command, or distracting context bloat).

## 6. Scoring Rubric

Score each category honestly (total = **100 points**). Ship only at **>= 85/100** with **zero critical failures**.

| Category | Weight | Full Marks Criteria |
| --- | --- | --- |
| **Trigger Precision & Scope** | 20 | Crisp `name` matching dir; `description` states capabilities, positive triggers, and near-miss negative triggers; no overlap with existing skills. |
| **Evidence & Accuracy** | 20 | Every command, path, flag, env var, and gotcha verified against real files/tools; unknowns explicitly flagged; zero hallucinations. |
| **Actionability & Determinism** | 20 | Imperative ordered steps; exact inputs/outputs; brittle logic extracted to tested `scripts/`; clear branching for edge cases. |
| **Context Efficiency (Progressive Disclosure)** | 15 | Lean `SKILL.md` (<= 250 lines ideal); bulky specs in `references/`; reference map states *when* to read each file; no duplication or fluff. |
| **Verification & A/B Effectiveness** | 15 | Concrete success criteria, tested scripts, evidence-backed troubleshooting table, and verified A/B improvement over baseline. |
| **Safety, Security & Portability** | 10 | No secrets/PII; confirmation gates for risky actions; prompt-injection note if reading untrusted input; portable paths & standard frontmatter. |

### Critical Failures (Automatic Hold Regardless of Score)
- Hardcoded secret, token, credential, or private key.
- Destructive or externally visible workflow with no confirmation gate.
- `validate_skill.py` reports any `ERROR`.
- Unverified/hallucinated CLI flags or broken relative links.
- Bundled script fails execution or was never run.
- A/B behavioral test shows Treatment performs worse than Control.

## 7. Continuous Upgrade Loop

Re-run `skill-forge` in `upgrade` mode when any of these occur:
- The skill fails on a real task or forces repeated manual corrections.
- The agent triggers it wrongly (tighten negative triggers) or fails to discover it (enrich user-intent phrasing).
- Underlying tool versions, CLI flags, repo layout, or CI stages change.
- `SKILL.md` creeps past ~300–400 lines (switch to `split` mode).
- Always bump `metadata.version` (semver: patch for wording/typos, minor for new steps/refs, major for breaking scope/interface changes).

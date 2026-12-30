# Continuous Skill Evolution (Desist & Emulate Loop)

Skills should get sharper every time they are used—without rewriting `SKILL.md` from scratch or turning it into a bloated graveyard of one-off notes. Use this protocol in **`evolve` mode** (or after any real run that surfaced a failure, surprise, or winning shortcut).

## 1. Two-Tier Learning Model

Separate **raw run observations** from **active skill instructions**:

| Tier | File | Purpose | Lifecycle |
| --- | --- | --- | --- |
| **Tier 1: Lesson Ledger** | `evals/lessons.jsonl` | Structured, git-diffable log of real failures (`desist`) and proven fast paths (`emulate`) | Append via `record_lesson.py`; deduplicates repeats via `occurrences` |
| **Tier 2: Active Skill** | `SKILL.md` + `references/*` + `evals/eval-cases.json` | Promoted rules, updated steps, and regression evals loaded at runtime | Surgical in-place edits + semver bump; prune superseded advice |

## 2. What to Capture (`desist` vs `emulate`)

### `desist` — Avoid Repeated Failures
Capture whenever a real run hits a broken command, wrong assumption, safety close call, false-positive trigger, or silent error:
- **High severity** (promote immediately): broken CLI flag/remote flow, missing confirmation gate, unvetted external command, silent wrong output, data loss risk.
- **Medium severity** (promote on 2nd occurrence or backlog triage): slow dead-end, noisy false trigger, flaky check, missing environment prerequisite.
- **Low severity** (batch during next upgrade): minor wording ambiguity or edge-case formatting quirk.

### `emulate` — Lock In Proven Winning Patterns
Capture whenever a run discovers a faster, cleaner, or more reliable approach than what `SKILL.md` currently prescribes:
- A narrower, faster verification command that still catches the same class of bugs.
- A cleaner decision branch or deterministic script pattern that eliminated multi-turn retries.
- A domain-specific check (SQL row-count invariant, citation verification, rollback dry-run) that caught a real defect.

## 3. Recording Lessons Deterministically

Use the bundled `scripts/record_lesson.py` helper (zero dependencies, Python 3.10+):

```bash
# Record a failure to avoid (desist)
python3 ./scripts/record_lesson.py record <skill-dir> \
  --kind desist \
  --severity high \
  --context "Forking and pushing a PR branch with gh CLI" \
  --rule "Use 'gh repo fork --remote=true --remote-name=fork' and push to 'fork', never '--remote=false' followed by 'git push'" \
  --evidence "git push failed with 403 against upstream origin when no fork remote existed"

# Record a proven winning pattern (emulate)
python3 ./scripts/record_lesson.py record <skill-dir> \
  --kind emulate \
  --severity medium \
  --context "Validating SQL warehouse transformations before merge" \
  --rule "Run row-count and primary-key uniqueness assertions on a LIMIT-free staging view before promoting" \
  --evidence "Caught a 2.3x fan-out join bug that passed schema-only checks"

# Inspect open lessons awaiting promotion
python3 ./scripts/record_lesson.py list <skill-dir> --status open
```

If an identical `(kind, rule)` is recorded again, `record_lesson.py` increments `occurrences` instead of creating duplicate entries.

## 4. Promotion, Regression Capture & Pruning Rules

Run **`evolve` mode** whenever:
- Any `open` lesson has `kind: "desist"` and `severity: "high"` (flagged by `validate_skill.py` as `unpromoted-high-lesson`).
- `>= 3` `open` lessons have accumulated (flagged by `validate_skill.py` as `unpromoted-lesson-backlog`).
- Any lesson reaches `occurrences >= 2`.

### How to Promote Without Bloating `SKILL.md`
1. **Edit in place—do not just append.** Replace the weaker or broken step in `SKILL.md` (`## Workflow`, `## Guardrails`, or `## Troubleshooting`) rather than stacking contradictory rules at the bottom.
2. **Add a regression eval.** Lock the lesson into `evals/eval-cases.json` so future edits cannot reintroduce the mistake.
3. **Mark promoted and bump `metadata.version`:**
   ```bash
   python3 ./scripts/record_lesson.py promote <skill-dir> \
     --id L-001 \
     --promoted-to "SKILL.md#workflow" \
     --bump patch \
     --add-eval-prompt "Ship a bugfix patch to an external repo where I do not have upstream push rights" \
     --eval-category boundary_or_safety
   ```
   - Use `--bump patch` for bugfixes, broken-command fixes, and single promoted lessons.
   - Use `--bump minor` for new workflow branches, archetypes, or helper scripts.
   - Use `--bump major` for breaking scope or interface changes.
4. **Supersede obsolete lessons.** When a tool upgrade or workflow change makes an older lesson irrelevant, retire it cleanly so future agents do not resurrect stale rules:
   ```bash
   python3 ./scripts/record_lesson.py supersede <skill-dir> \
     --id L-002 \
     --reason "Replaced by v2 CLI flag --verify-signature"
   ```
5. **Re-validate and verify.** Run `validate_skill.py <skill-dir> --strict`, re-run any modified scripts, and confirm the promoted fix works on the exact failing scenario from `evidence`.

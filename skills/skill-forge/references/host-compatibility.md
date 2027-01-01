# Host Compatibility Guide

Use this guide in **Phase 1** and **Phase 8** to place skills in the right directory, keep frontmatter portable, and avoid host-specific packaging traps across AI agents and agentic IDEs.

## Discovery Directories

Always inspect the target repository first and follow the root already in use. When starting fresh in a multi-tool repo, `.agents/skills/` is the broadest cross-agent convention.

| Host / IDE | Workspace Scope (Project-Level) | Global Scope (User-Level) | Notes |
| --- | --- | --- | --- |
| **Antigravity** | `.agents/skills/<name>/` (also `.agent/`, `_agents/`, `_agent/`) | `~/.gemini/config/skills/<name>/` | Walks up from CWD to repo root; also supports `skills.json` and `plugins/<name>/plugin.json` bundles |
| **Claude Code** | `.claude/skills/<name>/` | `~/.claude/skills/<name>/` | Also supports plugins via `.claude-plugin/plugin.json`; truncates skill descriptions past ~30k cumulative chars |
| **OpenAI Codex** | `.agents/skills/<name>/` | `~/.agents/skills/<name>/` | Follows Agent Skills standard; optional `agents/openai.yaml` controls display metadata & implicit invocation policy |
| **Cursor** | `.cursor/skills/<name>/` (also reads `.agents/skills/` in newer versions) | `~/.cursor/skills/<name>/` | Keep `SKILL.md` frontmatter minimal and standard |
| **Gemini CLI** | `.gemini/skills/<name>/` (also `.agents/skills/`) | `~/.gemini/skills/<name>/` | Supports Agent Skills standard & extensions; GitHub releases must attach exactly one archive for Gemini extension installs |
| **GitHub Copilot** | `.github/skills/<name>/` (also `.claude/skills/`) | `~/.copilot/skills/<name>/` | Standard `SKILL.md` discovery |
| **Windsurf / OpenCode** | `.agents/skills/<name>/` (check host docs for tool-specific root) | Tool-specific config dir | Standard `SKILL.md` format |

> Paths occasionally evolve between IDE/CLI releases. Verify against the user's installed version when in doubt, and prefer symlinking from a single canonical directory (e.g., `.agents/skills/<name>`) on POSIX—with a copy fallback (`cp -rL`) on Windows or inside containers where symlinks break.

## Frontmatter Compatibility Matrix

Follow the [Agent Skills (`agentskills.io`)](https://agentskills.io) baseline so one `SKILL.md` works everywhere:

| Field | Standard | Max Length | Required | Compatibility Notes |
| --- | --- | --- | --- | --- |
| `name` | `agentskills.io` | 64 chars | Yes | Must match parent directory name; lowercase `[a-z0-9-]`; no `--`, no leading/trailing `-` |
| `description` | `agentskills.io` | 1,024 chars (ideal <= 500) | Yes | Plain or folded (`>-`) YAML string; no XML tags; single biggest factor in discovery |
| `license` | `agentskills.io` | — | No | SPDX ID (e.g., `MIT`) or relative license filename (`LICENSE.txt`); validate per-skill in mixed-license repos |
| `compatibility` | `agentskills.io` | 500 chars | No | Advisory environment requirements (runtimes, CLIs, OS, network, local-vs-cloud desktop needs) |
| `metadata` | `agentskills.io` | Map of strings | No | Keep values quoted strings (`version: "1.0.0"`, `author: team`); block-style YAML only (no `{...}` flow maps) |
| `allowed-tools` | Experimental | Space-delimited | No | Runtime-specific; inconsistently enforced across hosts—omit unless required |

### Known Host-Extension Fields (Use With Caution)

Some harnesses support extra frontmatter keys outside the `agentskills.io` core spec. `validate_skill.py` flags these as portability warnings so you know when a skill is no longer strictly host-agnostic:

| Extension Field | Supporting Hosts | Portability Impact & Safe Pattern |
| --- | --- | --- |
| `disable-model-invocation: true` | Claude Code | Marks a user-invoked orchestrator so the model never auto-fires it. Pair with `agents/openai.yaml` (`policy.allow_implicit_invocation: false`) for Codex, and avoid self-delegation loops. |
| `user-invocable: true` | Claude Code | Exposes skill as a user slash command. Non-Claude hosts ignore it; document plain-language invocation too. |
| `argument-hint: "<args>"` | Claude Code, Vercel skills | UI hint for slash-command arguments. Safe to place under `metadata.argument-hint` for strict spec compliance. |
| `hooks:` | Claude Code | Lifecycle hooks (e.g., `Stop` quality gate). **Never** use `"matcher": "*"` on a `Stop` hook—it fires on unrelated sessions and burns tokens. |

### YAML Formatting Tips (Maximum Parser Safety)

Different hosts use slightly different YAML parsers (and `skills-ref` rejects flow mappings). Stay strictly inside the safe subset:
- Start line 1 with `---` and close with `---` (no leading blank line or BOM).
- Use **block-style YAML only**—never inline JSON-style flow mappings (`metadata: {author: "x"}`) or flow sequences.
- Quote string values that contain colons (`:`), hashes (`#`), leading symbols (`@`, `*`, `!`), or look like numbers/booleans (`"1.0.0"`, `"true"`).
- Prefer `description: >-` with 2-space indented continuation lines for multi-line descriptions.
- Avoid YAML anchors (`&`/`*`), custom tags, or multi-document separators inside frontmatter.
- Save files as UTF-8 with LF (`\n`) line endings.

## Cross-Host Traps to Avoid

1. **Inline Claude-only shell macros (`` !`command` ``):** Non-Claude agents do not evaluate `` !`...` `` and render raw garbled syntax in context. Use explicit instruction steps or bundled `scripts/` instead.
2. **Host-specific `$ARGUMENTS` substitution:** Not expanded consistently across non-Claude harnesses. Pair any `$ARGUMENTS` reference with a plain-language fallback (*"or use the target specified in the user's request"*).
3. **Stripped executable bits (`+x`) on bundled scripts:** Marketplace ZIPs and plugin packagers frequently strip Unix execute permissions. Always invoke scripts in `SKILL.md` with an explicit interpreter (`python3 ./scripts/foo.py`, `bash ./scripts/foo.sh`, `node ./scripts/foo.mjs`).
4. **Slash-command-only workflows:** Codex and several CLI agents do not expose `/slash` commands identically. Keep core logic in atomic `SKILL.md` files that work via natural language, treating slash commands as optional wrappers.
5. **Pack-level description truncation:** Installing 40+ verbose skills can exceed Claude Code's ~30,000-char listing cap. Keep per-skill descriptions <= 500 chars and pack totals <= 24,000 chars.
6. **Opaque bundle names:** When publishing a multi-skill plugin, ensure the bundle description enumerates the contained skills so discovery search can find them.

## Antigravity-Specific Notes

- **Precedence** (highest to lowest):
  1. Workspace hierarchical discovery (CWD up to repo root)
  2. Declared workspace `skills.json` / `plugins.json`
  3. Global discovery (`~/.gemini/config/`)
  4. Built-in customizations
  5. Declared global JSON configs
- **Relative links**: Link scripts/references with shallow relative paths (`./scripts/foo.py`, `./references/bar.md`) so progressive disclosure resolves reliably regardless of install location.
- **Plugin packaging**: For distributable multi-skill or skill+rule+MCP repos, add a root `plugin.json` (`{"name": "..."}`) and place skills under `skills/<name>/SKILL.md`. Native plugins load `hooks.json` directly from the plugin root.

## Multi-Tool Repo Strategy

When a team uses multiple agents (e.g., Antigravity + Claude Code + Cursor + Codex):
1. Store the single source of truth under `.agents/skills/<name>/` (or `skills/<name>/` in a standalone skill repo).
2. Avoid maintaining duplicate copies—symlink where supported (or use `cp -rL` on Windows/containers) and document a one-line install command in `README.md`.
3. Keep `SKILL.md` tool-agnostic: name capabilities (*"search files"*, *"run command"*) rather than proprietary internal tool names unless the skill specifically wraps that host's API.

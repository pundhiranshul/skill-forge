# Host Compatibility Guide

Use this guide in **Phase 1** and **Phase 8** to place skills in the right directory and keep frontmatter compatible across AI agents and agent-based IDEs.

## Discovery Directories

Always inspect the target repository first and follow the root already in use. When starting fresh in a multi-tool repo, `.agents/skills/` is the broadest cross-agent convention.

| Host / IDE | Workspace Scope (Project-Level) | Global Scope (User-Level) | Notes |
| --- | --- | --- | --- |
| **Antigravity** | `.agents/skills/<name>/` (also `.agent/`, `_agents/`, `_agent/`) | `~/.gemini/config/skills/<name>/` | Walks up from CWD to repo root; also supports `skills.json` and `plugins/<name>/plugin.json` bundles |
| **Claude Code** | `.claude/skills/<name>/` | `~/.claude/skills/<name>/` | Also supports plugins via `.claude-plugin/plugin.json` |
| **OpenAI Codex** | `.agents/skills/<name>/` | `~/.agents/skills/<name>/` | Follows Agent Skills open standard |
| **Cursor** | `.cursor/skills/<name>/` (also reads `.agents/skills/` in newer versions) | `~/.cursor/skills/<name>/` | Keep `SKILL.md` frontmatter minimal and standard |
| **Gemini CLI** | `.gemini/skills/<name>/` (also `.agents/skills/`) | `~/.gemini/skills/<name>/` | Supports Agent Skills standard & extensions |
| **GitHub Copilot** | `.github/skills/<name>/` (also `.claude/skills/`) | `~/.copilot/skills/<name>/` | Standard `SKILL.md` discovery |
| **Windsurf / OpenCode** | `.agents/skills/<name>/` (check host docs for tool-specific root) | Tool-specific config dir | Standard `SKILL.md` format |

> Paths occasionally evolve between IDE/CLI releases. Verify against the user's installed version when in doubt, and prefer symlinking from a single canonical directory (e.g., `.agents/skills/<name>`) rather than maintaining duplicate copies.

## Frontmatter Compatibility Matrix

Follow the [Agent Skills (`agentskills.io`)](https://agentskills.io) baseline so one `SKILL.md` works everywhere:

| Field | Standard | Max Length | Required | Compatibility Notes |
| --- | --- | --- | --- | --- |
| `name` | `agentskills.io` | 64 chars | Yes | Must match parent directory name; lowercase `[a-z0-9-]`; no `--`, no leading/trailing `-` |
| `description` | `agentskills.io` | 1,024 chars | Yes | Plain or folded (`>-`) YAML string; no XML tags; single biggest factor in discovery |
| `license` | `agentskills.io` | — | No | SPDX ID (e.g., `MIT`) or relative license filename |
| `compatibility` | `agentskills.io` | 500 chars | No | Environment requirements (runtimes, CLIs, OS, network, target product) |
| `metadata` | `agentskills.io` | Map of strings | No | Keep values quoted strings (e.g., `version: "1.0.0"`, `author: team`) |
| `allowed-tools` | Experimental | Space-delimited | No | Runtime-specific; omit unless the target host explicitly documents it |

### YAML Formatting Tips (Maximum Parser Safety)

Different hosts use slightly different YAML parsers. Stay strictly inside the safe subset:
- Start line 1 with `---` and close with `---` (no leading blank line or BOM).
- Quote string values that contain colons (`:`), hashes (`#`), leading symbols (`@`, `*`, `!`), or look like numbers (`"1.0.0"`).
- Prefer `description: >-` with 2-space indented continuation lines for multi-line descriptions.
- Avoid YAML anchors (`&`/`*`), custom tags, flow maps, or multi-document separators inside frontmatter.
- Save files as UTF-8 with LF (`\n`) line endings.

## Antigravity-Specific Notes

- **Precedence** (highest to lowest):
  1. Workspace hierarchical discovery (CWD up to repo root)
  2. Declared workspace `skills.json` / `plugins.json`
  3. Global discovery (`~/.gemini/config/`)
  4. Built-in customizations
  5. Declared global JSON configs
- **Relative links**: Link scripts/references with relative paths (`./scripts/foo.py`, `./references/bar.md`) so progressive disclosure resolves them reliably regardless of install location.
- **Plugin packaging**: For distributable multi-skill or skill+rule+MCP repos, add a root `plugin.json` (`{"name": "..."}`) and place skills under `skills/<name>/SKILL.md`. Note: native plugins load `hooks.json` directly from the plugin root.

## Multi-Tool Repo Strategy

When a team uses multiple agents (e.g., Antigravity + Claude Code + Cursor):
1. Store the single source of truth under `.agents/skills/<name>/` (or `skills/<name>/` in a standalone skill repo).
2. Avoid copying files into `.claude/skills/` and `.cursor/skills/`—if a tool does not auto-discover `.agents/skills/`, use a symlink or document a one-line install command in `README.md`.
3. Keep `SKILL.md` tool-agnostic where possible: name capabilities (e.g., "search files", "run command") rather than proprietary internal tool names unless the skill specifically wraps that host's API.

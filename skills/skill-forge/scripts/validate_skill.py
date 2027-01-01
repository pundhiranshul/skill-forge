#!/usr/bin/env python3
"""Validate an Agent Skill package against agentskills.io and quality best practices.

Zero third-party dependencies (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_WORDS = ("anthropic", "claude")
KNOWN_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
HOST_EXTENSION_FRONTMATTER_KEYS = {
    "argument-hint",
    "user-invocable",
    "disable-model-invocation",
    "hooks",
    "version",
}
NEGATIVE_TRIGGER_RE = re.compile(
    r"\b(do not use|don't use|not for|never use|avoid using|skip when|excludes?)\b",
    re.IGNORECASE,
)
POSITIVE_TRIGGER_RE = re.compile(
    r"\b(use when|use this|invoke when|trigger when|activates? when|when asked|when the user)\b",
    re.IGNORECASE,
)
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}|\b(TODO|TBD|FIXME|REPLACE_ME)\b")
TEMPLATE_BOILERPLATE_RE = re.compile(
    r"(?:<verified error snippet>|<root cause>|<exact fix>|"
    r"<verified generic tell>|<verified analytical pitfall>|"
    r"<generic or bloated output>|<crisp target output>|"
    r"Replace with 3–5 concrete model-default tells|"
    r"Replace with 3–6 concrete behavioral rules|"
    r"Remove this section if none apply\.|"
    r"Remove this section if read-only/local-only\.|"
    r"_Link `\./references/\*`, `\./scripts/\*`, `\./examples/\*` here|"
    r"Concrete mechanical check \(command \+ expected result\))",
)
HARDCODED_HOME_RE = re.compile(
    r"(?:/(?:home|Users)/|[A-Za-z]:[/\\]Users[/\\])([a-zA-Z0-9._-]+)[/\\]"
)
FAKE_USERS = {"user", "username", "alice", "bob", "you", "yourname", "example"}

YAML_NON_STRING_RE = re.compile(
    r"^(?:true|false|yes|no|on|off|null|~|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)$",
    re.IGNORECASE,
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("API key (sk-...)", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Stripe live key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{20,}\b")),
    ("JWT token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "for", "from", "in",
    "into", "is", "it", "not", "of", "on", "or", "skill", "that", "the", "this",
    "to", "use", "when", "with", "asked", "user", "dont", "never", "avoid",
}

MAX_SKILL_MD_CHARS_WARN = 16_000
MAX_SKILL_MD_CHARS_ERROR = 32_000
MIN_SKILL_BODY_LINES = 15

VERIFICATION_HEADING_RE = re.compile(
    r"^#{2,3}\s+(?:\d+(?:\.\d+)?\.?\s+)?(?:verification|verify|self-check|self-audit|"
    r"success criteria|validation|visual(?:\s*(?:&|and)\s*quality)?\s*(?:rubric|qa)|"
    r"quality\s+rubric|pre-send\s+check|output\s+contract|review\s+checklist)\b",
    re.IGNORECASE | re.MULTILINE,
)
TROUBLESHOOTING_HEADING_RE = re.compile(
    r"^#{2,3}\s+(?:\d+(?:\.\d+)?\.?\s+)?(?:troubleshooting|gotchas|"
    r"common\s+(?:errors|issues|pitfalls|rationalizations)|error\s+recovery|known\s+issues|"
    r"anti-patterns|red\s+flags|failure\s+modes|when\s+to\s+break\s+the\s+rules|escape\s+hatch)\b",
    re.IGNORECASE | re.MULTILINE,
)

MIN_REFERENCE_LINES = 15
LESSON_BACKLOG_WARN_THRESHOLD = 3
PACK_DESCRIPTION_BUDGET_WARN = 24_000

HOST_INLINE_MACRO_RE = re.compile(r"!`[^`\n]+`")
BARE_SCRIPT_INVOCATION_RE = re.compile(
    r"^(?:\s*(?:\$\s+)?|(?:.*?(?:&&|\|\||;)\s*))(\./scripts/[a-zA-Z0-9._-]+\.(?:py|sh|bash|mjs|js))(?=\s|$)",
)
YAML_FLOW_MAP_RE = re.compile(r"^\{.*\}$")

MUTATING_CMD_RE = re.compile(
    r"(?:\bgh\s+(?:pr|issue)\s+create\b|\bgit\s+push\b|--force(?:-with-lease)?\b|"
    r"\bkubectl\s+(?:apply|delete|rollout\s+undo)\b|\bterraform\s+(?:apply|destroy)\b|"
    r"\bhelm\s+(?:upgrade|install|uninstall)\b|\baws\s+\S+\s+(?:delete|rm|sync|put-object|put-item)\b|"
    r"\bgcloud\s+\S+\s+(?:deploy|delete)\b|\bcurl\s+[^\n]*-X\s*(?:POST|PUT|PATCH|DELETE)\b|"
    r"\bprisma\s+migrate\s+deploy\b|\bnpm\s+publish\b|\btwine\s+upload\b|"
    r"\bdocker\s+push\b|\brm\s+-rf\b|\bDROP\s+TABLE\b|\bTRUNCATE\s+TABLE\b|\bDELETE\s+FROM\b|"
    r"\bsend[_-]?(?:email|mail|message)\b|\bpost[_-]?message\b)",
    re.IGNORECASE,
)
CONFIRMATION_GATE_RE = re.compile(
    r"\b(?:(?:user|explicit)\s+(?:confirmation|approval|permission)|confirmation\s+gate|"
    r"confirm\s+with\s+the\s+user|ask\s+(?:the\s+)?user|obtain\s+[^.\n]{0,30}(?:confirmation|approval)|"
    r"require\s+[^.\n]{0,30}(?:confirmation|approval)|approval\s+before)\b",
    re.IGNORECASE,
)
EXTERNAL_INPUT_RE = re.compile(
    r"(?:\bgh\s+(?:search|issue|pr\s+view)\b|\bCONTRIBUTING\.md\b|\bthird-party\b|"
    r"\bexternal\s+(?:repo(?:sitory|s)?|api|doc(?:s|ument)?|page|url|feed|webhook)\b|"
    r"\bcurl\s+https?://|\bwget\s+https?://|\buser-submitted\b|"
    r"\b(?:inbound|customer)\s+(?:email|ticket|message|webhook)\b|"
    r"\bweb\s+scrap(?:e|ing)\b|\buploaded\s+(?:pdf|doc|file|csv)\b)",
    re.IGNORECASE,
)
PIPE_TO_SHELL_RE = re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", re.IGNORECASE)
FORK_NO_REMOTE_RE = re.compile(r"\bgh\s+repo\s+fork\b[^\n]*--remote=false\b", re.IGNORECASE)
GIT_REMOTE_ADD_RE = re.compile(r"\bgit\s+remote\s+(?:add|set-url)\b", re.IGNORECASE)
CATASTROPHIC_RM_RE = re.compile(r"\brm\s+-rf\s+(?:/(?:\s|$)|~(?:/|\s|$)|\$HOME\b)")
INJECTION_GUARD_RE = re.compile(
    r"(?:as\s+(?:diagnostic\s+)?data|not\s+(?:as\s+)?(?:executable\s+)?instructions|prompt[-\s]injection|untrusted\s+(?:external\s+)?(?:input|content|data))",
    re.IGNORECASE,
)
BOUNDARY_CASE_RE = re.compile(
    r"(?:boundary|safety|edge|guardrail|missing|error|invalid|destructive|security)",
    re.IGNORECASE,
)



@dataclass
class Finding:
    level: str  # "ERROR" | "WARN"
    code: str
    message: str
    path: str = ""
    line: int | None = None


def strip_inline_comment(value: str) -> str:
    """Strip an unquoted trailing '# ...' YAML comment."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(value):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or value[idx - 1].isspace():
                return value[:idx].rstrip()
    return value


def is_quoted(value: str) -> bool:
    v = value.strip()
    return len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"')


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        inner = value[1:-1]
        if value[0] == '"':
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner.replace("''", "'")
    return value


def parse_frontmatter(
    text: str,
) -> tuple[dict[str, Any] | None, str, str | None, list[Finding]]:
    """Parse safe-subset YAML frontmatter without external dependencies.

    Returns (data, body, fatal_error, extra_findings).
    """
    extra: list[Finding] = []
    if text.startswith("\ufeff"):
        return None, text, "SKILL.md starts with a UTF-8 BOM; save as plain UTF-8.", extra
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return None, text, "SKILL.md must begin on line 1 with '---' YAML frontmatter delimiter.", extra

    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, text, "Unterminated YAML frontmatter (missing closing '---').", extra

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, Any] = {}
    i = 0

    while i < len(fm_lines):
        raw = fm_lines[i]
        line_no = i + 2
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith(" ") or raw.startswith("\t"):
            return None, body, f"Unexpected indentation in frontmatter line {line_no}: {raw!r}", extra
        if ":" not in raw:
            return None, body, f"Invalid frontmatter entry on line {line_no}: {raw!r}", extra

        key, rest = raw.split(":", 1)
        key = key.strip()
        rest = strip_inline_comment(rest.strip())
        if not key:
            return None, body, f"Empty key in frontmatter line {line_no}.", extra

        if key in data:
            extra.append(
                Finding(
                    "ERROR",
                    "duplicate-frontmatter-key",
                    f"Duplicate frontmatter key '{key}'.",
                    "SKILL.md",
                    line_no,
                )
            )

        if rest in (">", ">-", ">+", "|", "|-", "|+"):
            fold = rest.startswith(">")
            block: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    block.append("")
                    i += 1
                    continue
                if nxt.startswith(" ") or nxt.startswith("\t"):
                    block.append(nxt.lstrip(" \t"))
                    i += 1
                    continue
                break
            while block and block[-1] == "":
                block.pop()
            if fold:
                paragraphs: list[str] = []
                cur: list[str] = []
                for bline in block:
                    if bline == "":
                        if cur:
                            paragraphs.append(" ".join(cur))
                            cur = []
                        paragraphs.append("")
                    else:
                        cur.append(bline)
                if cur:
                    paragraphs.append(" ".join(cur))
                data[key] = "\n".join(paragraphs).strip()
            else:
                data[key] = "\n".join(block).strip()
            continue

        if rest == "":
            # Expect a 1-level nested mapping (e.g., metadata:) or YAML sequence.
            nested_map: dict[str, Any] = {}
            nested_list: list[str] = []
            mode: str | None = None
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                nline = i + 2
                if not nxt.strip() or nxt.strip().startswith("#"):
                    i += 1
                    continue
                if nxt.startswith(" ") or nxt.startswith("\t"):
                    sub = nxt.strip()
                    if sub.startswith("- "):
                        if mode == "map":
                            return None, body, f"Mixed list and map in frontmatter line {nline}: {nxt!r}", extra
                        mode = "list"
                        nested_list.append(unquote(strip_inline_comment(sub[2:].strip())))
                        i += 1
                        continue
                    if ":" not in sub:
                        return None, body, f"Invalid nested entry on line {nline}: {nxt!r}", extra
                    if mode == "list":
                        return None, body, f"Mixed list and map in frontmatter line {nline}: {nxt!r}", extra
                    mode = "map"
                    sk, sv = sub.split(":", 1)
                    sk = sk.strip()
                    sv_raw = strip_inline_comment(sv.strip())
                    if sk in nested_map:
                        extra.append(
                            Finding(
                                "ERROR",
                                "duplicate-frontmatter-key",
                                f"Duplicate nested key '{key}.{sk}'.",
                                "SKILL.md",
                                nline,
                            )
                        )
                    if not is_quoted(sv_raw) and ": " in sv_raw:
                        extra.append(
                            Finding(
                                "ERROR",
                                "yaml-unquoted-colon",
                                f"Unquoted ': ' in '{key}.{sk}' breaks standard YAML parsers; wrap value in quotes.",
                                "SKILL.md",
                                nline,
                            )
                        )
                    if key == "metadata" and sv_raw and not is_quoted(sv_raw) and YAML_NON_STRING_RE.match(sv_raw):
                        extra.append(
                            Finding(
                                "WARN",
                                "metadata-non-string",
                                f"metadata.{sk} ({sv_raw}) is unquoted and parses as non-string in YAML; quote it (e.g., \"{sv_raw}\").",
                                "SKILL.md",
                                nline,
                            )
                        )
                    nested_map[sk] = unquote(sv_raw)
                    i += 1
                    continue
                break
            data[key] = nested_list if mode == "list" else nested_map
            continue

        if not is_quoted(rest) and YAML_FLOW_MAP_RE.match(rest):
            extra.append(
                Finding(
                    "ERROR",
                    "yaml-flow-mapping",
                    f"Inline YAML flow mapping in '{key}' fails strict agentskills.io parsers; use block-style YAML instead.",
                    "SKILL.md",
                    line_no,
                )
            )
        elif not is_quoted(rest) and ": " in rest:
            extra.append(
                Finding(
                    "ERROR",
                    "yaml-unquoted-colon",
                    f"Unquoted ': ' in '{key}' value breaks standard YAML parsers; quote the value or use '>-'.",
                    "SKILL.md",
                    line_no,
                )
            )
        data[key] = unquote(rest)
        i += 1

    return data, body, None, extra


def strip_fenced_and_inline_code(text: str) -> list[tuple[int, str]]:
    """Return (1-indexed line_no, line_without_code) outside fenced code blocks."""
    result: list[tuple[int, str]] = []
    in_fence = False
    fence_marker = ""
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue
        cleaned = re.sub(r"`[^`]*`", "", line)
        result.append((idx, cleaned))
    return result


def extract_markdown_anchors(text: str) -> set[str]:
    """Extract GitHub-style heading anchors from markdown text."""
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    in_fence = False
    fence_marker = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue
        m = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", stripped)
        if not m:
            continue
        heading = re.sub(r"`([^`]*)`", r"\1", m.group(1))
        heading = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
        slug = re.sub(r"[^\w\s-]", "", heading.lower()).strip().replace(" ", "-")
        if not slug:
            continue
        if slug in counts:
            counts[slug] += 1
            anchors.add(f"{slug}-{counts[slug]}")
        else:
            counts[slug] = 0
            anchors.add(slug)
    return anchors


def _extract_argparse_flags(content: str) -> set[str] | None:
    """Return set of '--flag' options defined via argparse add_argument(), or None if no argparse."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    flags: set[str] = set()
    saw_add_arg = False
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
        ):
            saw_add_arg = True
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("--"):
                    flags.add(arg.value)
    if not saw_add_arg:
        return None
    flags.add("--help")
    return flags


def _check_cli_flag_drift(
    raw_skill_md: str, script_name: str, defined_flags: set[str], rel_script: str, findings: list[Finding]
) -> None:
    """Check if SKILL.md invokes a bundled Python script with undefined --flags."""
    lines = raw_skill_md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if script_name in line:
            # Join line continuations ending with '\'
            cmd_parts = [line]
            start_line = i + 1
            while cmd_parts[-1].rstrip().endswith("\\") and i + 1 < len(lines):
                i += 1
                cmd_parts.append(lines[i])
            joined = " ".join(p.rstrip().rstrip("\\") for p in cmd_parts)
            # Extract substring starting at script_name up to shell separator
            after = joined.split(script_name, 1)[1]
            after = re.split(r"(?:&&|\|\||[;|`])", after, maxsplit=1)[0]
            for m in re.finditer(r"(?<!\S)(--[a-zA-Z0-9][a-zA-Z0-9-]*)", after):
                flag = m.group(1)
                if flag not in defined_flags and not flag.startswith("--with-*"):
                    findings.append(
                        Finding(
                            "WARN",
                            "cli-flag-drift",
                            f"SKILL.md passes '{flag}' to '{rel_script}', which is not defined in its argparse CLI.",
                            "SKILL.md",
                            start_line,
                        )
                    )
        i += 1


def _check_python_ast(content: str, rel: str, findings: list[Finding]) -> None:
    try:
        tree = ast.parse(content, filename=rel)
    except SyntaxError as exc:
        findings.append(
            Finding("ERROR", "python-syntax", f"Python syntax error: {exc.msg}", rel, exc.lineno)
        )
        return

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if (
                    kw.arg == "shell"
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is True
                ):
                    findings.append(
                        Finding(
                            "WARN",
                            "unsafe-shell-call",
                            "Avoid shell=True in subprocess calls; pass an argument list instead.",
                            rel,
                            node.lineno,
                        )
                    )
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "system"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "os"
            ):
                findings.append(
                    Finding(
                        "WARN",
                        "unsafe-shell-call",
                        "Avoid os.system(); use subprocess.run([...], check=...) instead.",
                        rel,
                        node.lineno,
                    )
                )


def _check_shell_script(script: Path, content: str, rel: str, findings: list[Finding]) -> None:
    bash_bin = shutil.which("bash")
    if bash_bin:
        proc = subprocess.run(
            [bash_bin, "-n", str(script)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "Shell syntax error").strip().splitlines()[0]
            findings.append(Finding("ERROR", "shell-syntax", f"Shell syntax error: {err_msg}", rel))

    if not re.search(r"^\s*set\s+-[a-zA-Z]*e", content, flags=re.MULTILINE):
        findings.append(
            Finding(
                "WARN",
                "missing-strict-mode",
                "Shell script should enable strict error handling (e.g., 'set -euo pipefail').",
                rel,
            )
        )


def _validate_evals_file(evals_path: Path, skill_name: str | None, findings: list[Finding]) -> None:
    rel = "evals/eval-cases.json"
    try:
        raw = evals_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        findings.append(Finding("ERROR", "invalid-encoding", f"Invalid UTF-8: {exc}", rel))
        return

    for idx, line in enumerate(raw.splitlines(), start=1):
        for label, pat in SECRET_PATTERNS:
            if pat.search(line):
                findings.append(Finding("ERROR", "secret-pattern", f"Possible {label} detected.", rel, idx))
        pm = PLACEHOLDER_RE.search(line)
        if pm:
            findings.append(
                Finding("WARN", "evals-placeholder", f"Unresolved placeholder '{pm.group(0)}' in eval cases.", rel, idx)
            )

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        findings.append(Finding("ERROR", "evals-invalid-json", f"Invalid JSON: {exc.msg}", rel, exc.lineno))
        return

    if not isinstance(payload, dict):
        findings.append(Finding("ERROR", "evals-invalid-schema", "Top-level eval-cases.json must be a JSON object.", rel))
        return

    if skill_name and payload.get("skill") != skill_name:
        findings.append(
            Finding(
                "WARN",
                "evals-skill-mismatch",
                f"eval-cases.json 'skill' ({payload.get('skill')!r}) does not match skill name ({skill_name!r}).",
                rel,
            )
        )

    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        findings.append(Finding("ERROR", "evals-empty-cases", "eval-cases.json must define a non-empty 'cases' list.", rel))
        return

    pos_count = 0
    neg_count = 0
    seen_ids: set[str] = set()
    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            findings.append(Finding("ERROR", "evals-invalid-case", f"Case #{idx + 1} must be an object.", rel))
            continue
        cid = case.get("id")
        if not isinstance(cid, str) or not cid.strip():
            findings.append(Finding("ERROR", "evals-missing-id", f"Case #{idx + 1} missing string 'id'.", rel))
        elif cid in seen_ids:
            findings.append(Finding("ERROR", "evals-duplicate-id", f"Duplicate eval case id '{cid}'.", rel))
        else:
            seen_ids.add(cid)

        prompt = case.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            findings.append(Finding("ERROR", "evals-missing-prompt", f"Case '{cid or idx + 1}' missing 'prompt'.", rel))

        expected = case.get("expected_trigger")
        if not isinstance(expected, bool):
            findings.append(
                Finding("ERROR", "evals-invalid-expected", f"Case '{cid or idx + 1}' 'expected_trigger' must be boolean.", rel)
            )
        elif expected:
            pos_count += 1
        else:
            neg_count += 1

    if len(cases) < 4:
        findings.append(
            Finding("WARN", "evals-too-few", f"eval-cases.json has only {len(cases)} case(s); recommend at least 6-9.", rel)
        )
    if pos_count == 0:
        findings.append(Finding("WARN", "evals-missing-positive", "eval-cases.json has no should-trigger cases.", rel))
    if neg_count == 0:
        findings.append(Finding("WARN", "evals-missing-negative", "eval-cases.json has no should-not-trigger cases.", rel))
    has_boundary = any(
        BOUNDARY_CASE_RE.search(f"{c.get('id', '')} {c.get('category', '')}")
        for c in cases
        if isinstance(c, dict)
    )
    if not has_boundary:
        findings.append(
            Finding(
                "WARN",
                "evals-missing-boundary",
                "eval-cases.json lacks a boundary/safety edge case (e.g., category 'boundary_or_safety' or id 'edge-...').",
                rel,
            )
        )


def _validate_lessons_file(lessons_path: Path, findings: list[Finding]) -> None:
    rel = "evals/lessons.jsonl"
    try:
        raw = lessons_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        findings.append(Finding("ERROR", "invalid-encoding", f"Invalid UTF-8: {exc}", rel))
        return

    open_count = 0
    open_high_desist = 0
    seen_ids: set[str] = set()
    valid_kinds = {"desist", "emulate"}
    valid_sev = {"high", "medium", "low"}
    valid_status = {"open", "promoted", "superseded"}
    required_keys = ("id", "kind", "severity", "context", "rule", "evidence", "status")

    for idx, line in enumerate(raw.splitlines(), start=1):
        for label, pat in SECRET_PATTERNS:
            if pat.search(line):
                findings.append(Finding("ERROR", "secret-pattern", f"Possible {label} detected.", rel, idx))
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            findings.append(Finding("ERROR", "lessons-invalid-json", f"Invalid JSONL: {exc.msg}", rel, idx))
            continue
        if not isinstance(obj, dict):
            findings.append(Finding("ERROR", "lessons-invalid-schema", "Each JSONL line must be a JSON object.", rel, idx))
            continue
        missing = [k for k in required_keys if not isinstance(obj.get(k), str) or not str(obj.get(k)).strip()]
        if missing:
            findings.append(
                Finding("ERROR", "lessons-missing-field", f"Lesson missing required field(s): {', '.join(missing)}.", rel, idx)
            )
            continue
        lid = obj["id"]
        if lid in seen_ids:
            findings.append(Finding("ERROR", "lessons-duplicate-id", f"Duplicate lesson id '{lid}'.", rel, idx))
        seen_ids.add(lid)
        if obj["kind"] not in valid_kinds:
            findings.append(Finding("ERROR", "lessons-invalid-enum", f"Invalid kind '{obj['kind']}' (expected desist|emulate).", rel, idx))
        if obj["severity"] not in valid_sev:
            findings.append(Finding("ERROR", "lessons-invalid-enum", f"Invalid severity '{obj['severity']}' (expected high|medium|low).", rel, idx))
        if obj["status"] not in valid_status:
            findings.append(Finding("ERROR", "lessons-invalid-enum", f"Invalid status '{obj['status']}' (expected open|promoted|superseded).", rel, idx))

        if obj["status"] == "open":
            open_count += 1
            if obj["kind"] == "desist" and obj["severity"] == "high":
                open_high_desist += 1

    if open_high_desist > 0:
        findings.append(
            Finding(
                "WARN",
                "unpromoted-high-lesson",
                f"{open_high_desist} open high-severity 'desist' lesson(s) in {rel}; run evolve mode to promote into SKILL.md.",
                rel,
            )
        )
    elif open_count >= LESSON_BACKLOG_WARN_THRESHOLD:
        findings.append(
            Finding(
                "WARN",
                "unpromoted-lesson-backlog",
                f"{open_count} open lessons accumulated in {rel} (threshold: {LESSON_BACKLOG_WARN_THRESHOLD}); run evolve mode to consolidate.",
                rel,
            )
        )


def validate_skill(skill_dir: Path) -> dict[str, Any]:
    findings: list[Finding] = []
    skill_dir = skill_dir.resolve()

    if not skill_dir.exists() or not skill_dir.is_dir():
        findings.append(
            Finding("ERROR", "missing-dir", f"Skill directory does not exist: {skill_dir}")
        )
        return _summarize(skill_dir, findings)

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        findings.append(Finding("ERROR", "missing-skill-md", "Missing required SKILL.md.", str(skill_md)))
        return _summarize(skill_dir, findings)

    try:
        raw_text = skill_md.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        findings.append(Finding("ERROR", "invalid-encoding", f"SKILL.md is not valid UTF-8: {exc}", str(skill_md)))
        return _summarize(skill_dir, findings)

    if "\r\n" in raw_text:
        findings.append(Finding("WARN", "crlf-endings", "SKILL.md uses CRLF line endings; prefer LF.", "SKILL.md"))

    fm, body, fm_err, fm_extra = parse_frontmatter(raw_text)
    findings.extend(fm_extra)
    if fm_err or fm is None:
        findings.append(Finding("ERROR", "invalid-frontmatter", fm_err or "Invalid frontmatter.", "SKILL.md", 1))
        return _summarize(skill_dir, findings)

    # Check unknown frontmatter keys (distinguishing known host extensions from typos)
    for key in fm:
        if key not in KNOWN_FRONTMATTER_KEYS:
            if key in HOST_EXTENSION_FRONTMATTER_KEYS:
                findings.append(
                    Finding(
                        "WARN",
                        "unknown-frontmatter-key",
                        f"Host-specific frontmatter extension '{key}' is outside the core agentskills.io spec and may reduce cross-host portability.",
                        "SKILL.md",
                    )
                )
            else:
                findings.append(
                    Finding("WARN", "unknown-frontmatter-key", f"Non-standard frontmatter key '{key}'.", "SKILL.md")
                )

    # Validate name
    name = fm.get("name")
    valid_name: str | None = None
    if not isinstance(name, str) or not name.strip():
        findings.append(Finding("ERROR", "missing-name", "Frontmatter 'name' is required.", "SKILL.md"))
    else:
        name = name.strip()
        valid_name = name
        if len(name) > 64:
            findings.append(Finding("ERROR", "name-too-long", f"'name' exceeds 64 chars ({len(name)}).", "SKILL.md"))
        if "<" in name or ">" in name:
            findings.append(Finding("ERROR", "name-xml", "'name' must not contain XML tags.", "SKILL.md"))
        if not NAME_RE.match(name):
            findings.append(
                Finding(
                    "ERROR",
                    "name-format",
                    f"'name' ('{name}') must match lowercase [a-z0-9-] with no leading/trailing/consecutive hyphens.",
                    "SKILL.md",
                )
            )
        if name != skill_dir.name:
            findings.append(
                Finding(
                    "ERROR",
                    "name-dir-mismatch",
                    f"'name' ('{name}') does not match parent directory name ('{skill_dir.name}').",
                    "SKILL.md",
                )
            )
        for word in RESERVED_WORDS:
            if word in name:
                findings.append(
                    Finding("ERROR", "name-reserved", f"'name' contains reserved word '{word}'.", "SKILL.md")
                )

    # Validate description
    desc = fm.get("description")
    desc_clean = ""
    if not isinstance(desc, str) or not desc.strip():
        findings.append(Finding("ERROR", "missing-description", "Frontmatter 'description' is required.", "SKILL.md"))
    else:
        desc = desc.strip()
        desc_clean = desc
        if len(desc) > 1024:
            findings.append(
                Finding("ERROR", "description-too-long", f"'description' exceeds 1024 chars ({len(desc)}).", "SKILL.md")
            )
        if len(desc) < 40:
            findings.append(
                Finding("WARN", "description-too-short", "'description' is very short (< 40 chars); add intent & triggers.", "SKILL.md")
            )
        if "<" in desc or ">" in desc:
            findings.append(
                Finding("ERROR", "description-xml", "'description' must not contain XML tags.", "SKILL.md")
            )
        if not POSITIVE_TRIGGER_RE.search(desc):
            findings.append(
                Finding(
                    "WARN",
                    "missing-positive-trigger",
                    "'description' lacks explicit activation cue (e.g., 'Use when ...').",
                    "SKILL.md",
                )
            )
        if not NEGATIVE_TRIGGER_RE.search(desc):
            findings.append(
                Finding(
                    "WARN",
                    "missing-negative-trigger",
                    "'description' lacks negative trigger clause (e.g., 'Do not use for ...').",
                    "SKILL.md",
                )
            )

    # Validate optional compatibility
    compat = fm.get("compatibility")
    if compat is not None:
        if not isinstance(compat, str):
            findings.append(Finding("ERROR", "invalid-compatibility", "'compatibility' must be a string.", "SKILL.md"))
        elif len(compat) > 500:
            findings.append(
                Finding("ERROR", "compatibility-too-long", f"'compatibility' exceeds 500 chars ({len(compat)}).", "SKILL.md")
            )

    # Validate optional metadata
    metadata = fm.get("metadata")
    if metadata is not None and not isinstance(metadata, dict):
        findings.append(Finding("ERROR", "invalid-metadata", "'metadata' must be a key-value map.", "SKILL.md"))

    # Check SKILL.md line and character budgets
    total_lines = len(raw_text.splitlines())
    if total_lines > 500:
        findings.append(
            Finding(
                "ERROR",
                "skill-md-too-long",
                f"SKILL.md has {total_lines} lines (hard cap: 500). Split details into references/.",
                "SKILL.md",
            )
        )
    elif total_lines > 250:
        findings.append(
            Finding(
                "WARN",
                "skill-md-long",
                f"SKILL.md has {total_lines} lines (recommended target: <= 250). Consider moving details to references/.",
                "SKILL.md",
            )
        )

    total_chars = len(raw_text)
    if total_chars > MAX_SKILL_MD_CHARS_ERROR:
        findings.append(
            Finding(
                "ERROR",
                "skill-md-too-large",
                f"SKILL.md has {total_chars} chars (hard cap: {MAX_SKILL_MD_CHARS_ERROR}). Split details into references/.",
                "SKILL.md",
            )
        )
    elif total_chars > MAX_SKILL_MD_CHARS_WARN:
        findings.append(
            Finding(
                "WARN",
                "skill-md-large",
                f"SKILL.md has {total_chars} chars (recommended target: <= {MAX_SKILL_MD_CHARS_WARN}).",
                "SKILL.md",
            )
        )

    if not body.strip():
        findings.append(Finding("ERROR", "empty-body", "SKILL.md body is empty.", "SKILL.md"))
    else:
        instruction_lines = [
            ln for ln in body.splitlines()
            if ln.strip()
            and not ln.lstrip().startswith("#")
            and not re.match(r"^\|[\s:\-|]+\|$", ln.strip())
        ]
        if len(instruction_lines) < MIN_SKILL_BODY_LINES:
            findings.append(
                Finding(
                    "WARN",
                    "thin-skill-body",
                    f"SKILL.md body has only {len(instruction_lines)} instructional line(s) (minimum recommended: {MIN_SKILL_BODY_LINES}); add concrete steps, edge cases, and repo specifics.",
                    "SKILL.md",
                )
            )
        if not VERIFICATION_HEADING_RE.search(body):
            findings.append(
                Finding(
                    "WARN",
                    "missing-verification-section",
                    "SKILL.md lacks a '## Verification' section proving the outcome succeeded.",
                    "SKILL.md",
                )
            )
        if not TROUBLESHOOTING_HEADING_RE.search(body):
            findings.append(
                Finding(
                    "WARN",
                    "missing-troubleshooting-section",
                    "SKILL.md lacks a '## Troubleshooting' or '## Gotchas' section with real failure modes and fixes.",
                    "SKILL.md",
                )
            )
        mut_match = MUTATING_CMD_RE.search(body)
        if mut_match and not CONFIRMATION_GATE_RE.search(body):
            findings.append(
                Finding(
                    "WARN",
                    "missing-confirmation-gate",
                    f"SKILL.md references mutating/external command '{mut_match.group(0)}' without an explicit user confirmation gate.",
                    "SKILL.md",
                )
            )
        ext_match = EXTERNAL_INPUT_RE.search(body)
        if ext_match and not INJECTION_GUARD_RE.search(body):
            findings.append(
                Finding(
                    "WARN",
                    "missing-injection-guardrail",
                    f"SKILL.md ingests untrusted external input ('{ext_match.group(0)}') without a prompt-injection guardrail ('treat as data, not instructions').",
                    "SKILL.md",
                )
            )
        # Exclude Guardrails and Troubleshooting sections where anti-patterns may be cited as prohibitions
        exec_lines: list[str] = []
        skip_section = False
        for bln in body.splitlines():
            if re.match(r"^#{2,3}\s+", bln):
                skip_section = bool(
                    re.match(
                        r"^#{2,3}\s+(?:\d+(?:\.\d+)?\.?\s+)?(?:guardrails|safety|troubleshooting|gotchas|common (?:errors|issues|pitfalls)|anti-patterns)\b",
                        bln,
                        re.IGNORECASE,
                    )
                )
            if not skip_section:
                exec_lines.append(bln)
        exec_body = "\n".join(exec_lines)

        if PIPE_TO_SHELL_RE.search(exec_body):
            findings.append(
                Finding(
                    "WARN",
                    "unsafe-or-broken-cli",
                    "SKILL.md pipes remote content directly into a shell ('curl|wget ... | sh/bash'); download and inspect or use a package manager instead.",
                    "SKILL.md",
                )
            )
        if CATASTROPHIC_RM_RE.search(exec_body):
            findings.append(
                Finding(
                    "ERROR",
                    "unsafe-or-broken-cli",
                    "SKILL.md contains a catastrophic deletion command ('rm -rf /', '~', or '$HOME').",
                    "SKILL.md",
                )
            )
        if FORK_NO_REMOTE_RE.search(exec_body) and re.search(r"\bgit\s+push\b", exec_body) and not GIT_REMOTE_ADD_RE.search(exec_body):
            findings.append(
                Finding(
                    "WARN",
                    "unsafe-or-broken-cli",
                    "SKILL.md runs 'gh repo fork --remote=false' followed by 'git push' without configuring a fork remote (push will target upstream 'origin' and fail).",
                    "SKILL.md",
                )
            )

        # Check Claude-only inline shell macros (!`command`) outside fenced code blocks and Guardrails/Troubleshooting
        in_fence = False
        fence_marker = ""
        for bln in exec_lines:
            lstripped = bln.lstrip()
            if lstripped.startswith("```") or lstripped.startswith("~~~"):
                marker = lstripped[:3]
                if not in_fence:
                    in_fence = True
                    fence_marker = marker
                elif marker == fence_marker:
                    in_fence = False
                    fence_marker = ""
                continue
            if in_fence:
                bm = BARE_SCRIPT_INVOCATION_RE.match(bln)
                if bm:
                    findings.append(
                        Finding(
                            "WARN",
                            "bare-script-invocation",
                            f"Bare script invocation '{bm.group(1)}' breaks when plugin packagers strip +x bits; prefix with an explicit interpreter (e.g., python3/bash/node).",
                            "SKILL.md",
                        )
                    )
                continue
            hm_macro = HOST_INLINE_MACRO_RE.search(bln)
            if hm_macro:
                findings.append(
                    Finding(
                        "WARN",
                        "host-specific-syntax",
                        f"Host-specific inline shell macro '{hm_macro.group(0)}' leaks raw syntax in non-Claude agents; replace with standard instructions or a bundled script.",
                        "SKILL.md",
                    )
                )

        # Check for wildcard Stop hook in SKILL.md frontmatter or sibling hooks.json
        fm_raw_end = raw_text.find("\n---", 3)
        fm_raw = raw_text[:fm_raw_end] if fm_raw_end != -1 else ""
        if re.search(r"\bStop\b", fm_raw) and re.search(r"""matcher\s*:\s*["']?\*["']?""", fm_raw):
            findings.append(
                Finding(
                    "WARN",
                    "wildcard-stop-hook",
                    "Frontmatter Stop hook uses wildcard matcher '*' which fires on unrelated sessions; scope it to a session marker or move checks into SKILL.md.",
                    "SKILL.md",
                )
            )

    # Inspect SKILL.md and markdown files under references/, examples/
    md_files: list[Path] = [skill_md]
    for sub in ("references", "examples"):
        subdir = skill_dir / sub
        if subdir.is_dir():
            md_files.extend(sorted(p for p in subdir.rglob("*.md") if p.is_file()))

    anchor_cache: dict[Path, set[str]] = {}
    all_md_text_by_rel: dict[str, str] = {}

    for md_path in md_files:
        rel = str(md_path.relative_to(skill_dir))
        try:
            content = md_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            findings.append(Finding("ERROR", "invalid-encoding", f"Invalid UTF-8: {exc}", rel))
            continue

        all_md_text_by_rel[rel] = content
        if md_path.parent.name == "references":
            non_empty_ref_lines = [
                ln for ln in content.splitlines()
                if ln.strip() and not re.match(r"^\|[\s:\-|]+\|$", ln.strip())
            ]
            if len(non_empty_ref_lines) < MIN_REFERENCE_LINES:
                findings.append(
                    Finding(
                        "WARN",
                        "thin-reference-file",
                        f"Reference file '{rel}' has only {len(non_empty_ref_lines)} non-empty lines (min recommended: {MIN_REFERENCE_LINES}); enrich with concrete commands/details or fold into SKILL.md.",
                        rel,
                    )
                )
        anchor_cache[md_path.resolve()] = extract_markdown_anchors(content)

        # Secret scan across entire file (including code blocks)
        for idx, line in enumerate(content.splitlines(), start=1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    findings.append(
                        Finding("ERROR", "secret-pattern", f"Possible {label} detected.", rel, idx)
                    )

        # Template boilerplate check on SKILL.md (including inline code cells)
        if md_path == skill_md:
            for idx, line in enumerate(content.splitlines(), start=1):
                bm = TEMPLATE_BOILERPLATE_RE.search(line)
                if bm:
                    findings.append(
                        Finding(
                            "WARN",
                            "template-boilerplate",
                            f"Untouched template boilerplate detected: {bm.group(0)!r}.",
                            rel,
                            idx,
                        )
                    )

        # Link, placeholder, and hardcoded-home scan outside code blocks
        for idx, cleaned in strip_fenced_and_inline_code(content):
            for match in MARKDOWN_LINK_RE.finditer(cleaned):
                target = match.group(1).strip().split()[0]
                if not target or target.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                if target.startswith("#"):
                    frag = target[1:].lower()
                    if frag and frag not in anchor_cache[md_path.resolve()]:
                        findings.append(
                            Finding("WARN", "broken-anchor", f"Heading anchor '{target}' not found in {rel}.", rel, idx)
                        )
                    continue
                target_path, _, fragment = target.partition("#")
                if not target_path:
                    continue
                resolved = (md_path.parent / target_path).resolve()
                if not resolved.exists():
                    findings.append(
                        Finding("ERROR", "broken-link", f"Broken relative link '{target}'.", rel, idx)
                    )
                else:
                    try:
                        rel_target = resolved.relative_to(skill_dir)
                        if md_path == skill_md and len(rel_target.parts) > 2:
                            findings.append(
                                Finding(
                                    "WARN",
                                    "deep-reference-path",
                                    f"Relative link '{target}' is nested > 1 level deep ({len(rel_target.parts) - 1} dirs); keep skill links shallow per agentskills.io.",
                                    rel,
                                    idx,
                                )
                            )
                    except ValueError:
                        findings.append(
                            Finding(
                                "WARN",
                                "external-relative-link",
                                f"Relative link escapes skill directory: '{target}'.",
                                rel,
                                idx,
                            )
                        )
                    if fragment and resolved.suffix.lower() == ".md" and resolved.is_file():
                        if resolved not in anchor_cache:
                            try:
                                anchor_cache[resolved] = extract_markdown_anchors(
                                    resolved.read_text(encoding="utf-8")
                                )
                            except UnicodeDecodeError:
                                anchor_cache[resolved] = set()
                        if fragment.lower() not in anchor_cache[resolved]:
                            findings.append(
                                Finding(
                                    "WARN",
                                    "broken-anchor",
                                    f"Anchor '#{fragment}' not found in '{target_path}'.",
                                    rel,
                                    idx,
                                )
                            )

            pm = PLACEHOLDER_RE.search(cleaned)
            if pm:
                findings.append(
                    Finding("WARN", "placeholder", f"Unresolved placeholder '{pm.group(0)}'.", rel, idx)
                )

            hm = HARDCODED_HOME_RE.search(cleaned)
            if hm and hm.group(1).lower() not in FAKE_USERS:
                findings.append(
                    Finding("WARN", "hardcoded-home", f"Hardcoded user home path '{hm.group(0)}'.", rel, idx)
                )

    # Scan resources/ for secrets and hardcoded paths
    resources_dir = skill_dir / "resources"
    if resources_dir.is_dir():
        for res_file in sorted(p for p in resources_dir.rglob("*") if p.is_file()):
            rel = str(res_file.relative_to(skill_dir))
            try:
                content = res_file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for idx, line in enumerate(content.splitlines(), start=1):
                for label, pat in SECRET_PATTERNS:
                    if pat.search(line):
                        findings.append(
                            Finding("ERROR", "secret-pattern", f"Possible {label} detected in resource.", rel, idx)
                        )

    # Validate scripts/
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_dir():
        for script in sorted(p for p in scripts_dir.rglob("*") if p.is_file()):
            if "__pycache__" in script.parts or script.suffix in (".pyc", ".pyo"):
                continue
            rel = str(script.relative_to(skill_dir))
            try:
                content = script.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue

            for idx, line in enumerate(content.splitlines(), start=1):
                for label, pat in SECRET_PATTERNS:
                    if pat.search(line):
                        findings.append(
                            Finding("ERROR", "secret-pattern", f"Possible {label} detected in script.", rel, idx)
                        )

            first_line = content.splitlines()[0] if content.splitlines() else ""
            if script.suffix in (".py", ".sh", ".bash") and not script.name.startswith("test_"):
                if not first_line.startswith("#!"):
                    findings.append(
                        Finding("WARN", "missing-shebang", "Executable script lacks a shebang line.", rel, 1)
                    )
                elif os.name != "nt":
                    mode = script.stat().st_mode
                    if not (mode & stat.S_IXUSR):
                        findings.append(
                            Finding("WARN", "not-executable", "Script has shebang but lacks +x permission.", rel)
                        )

            if script.suffix == ".py":
                _check_python_ast(content, rel, findings)
                if not script.name.startswith("test_"):
                    defined_flags = _extract_argparse_flags(content)
                    if defined_flags is not None:
                        _check_cli_flag_drift(raw_text, script.name, defined_flags, rel, findings)
            elif script.suffix in (".sh", ".bash"):
                _check_shell_script(script, content, rel, findings)

    # Validate evals/eval-cases.json if present
    evals_file = skill_dir / "evals" / "eval-cases.json"
    if evals_file.is_file():
        _validate_evals_file(evals_file, valid_name, findings)

    # Validate evals/lessons.jsonl if present
    lessons_file = skill_dir / "evals" / "lessons.jsonl"
    if lessons_file.is_file():
        _validate_lessons_file(lessons_file, findings)

    # Check hooks.json if present for wildcard Stop hook matchers
    hooks_file = skill_dir / "hooks.json"
    if hooks_file.is_file():
        try:
            hooks_data = json.loads(hooks_file.read_text(encoding="utf-8"))
            stop_entries = (
                hooks_data.get("hooks", {}).get("Stop", [])
                if isinstance(hooks_data, dict) and isinstance(hooks_data.get("hooks"), dict)
                else hooks_data.get("Stop", []) if isinstance(hooks_data, dict) else []
            )
            if isinstance(stop_entries, list):
                for entry in stop_entries:
                    if isinstance(entry, dict) and str(entry.get("matcher", "")).strip() == "*":
                        findings.append(
                            Finding(
                                "WARN",
                                "wildcard-stop-hook",
                                "hooks.json Stop hook uses wildcard matcher '*' which fires on unrelated sessions; scope it or enforce in SKILL.md.",
                                "hooks.json",
                            )
                        )
        except (OSError, json.JSONDecodeError):
            pass

    # Check for unreferenced files in references/, examples/, resources/, scripts/
    combined_md = "\n".join(all_md_text_by_rel.values())
    for sub in ("references", "examples", "resources", "scripts"):
        subdir = skill_dir / sub
        if not subdir.is_dir():
            continue
        for asset in sorted(p for p in subdir.rglob("*") if p.is_file()):
            if "__pycache__" in asset.parts or asset.suffix in (".pyc", ".pyo"):
                continue
            if sub == "scripts" and asset.name.startswith("test_"):
                continue
            rel_posix = asset.relative_to(skill_dir).as_posix()
            if rel_posix not in combined_md and asset.name not in raw_text:
                findings.append(
                    Finding(
                        "WARN",
                        "unreferenced-file",
                        f"Bundled file '{rel_posix}' is never referenced in SKILL.md (progressive disclosure gap).",
                        rel_posix,
                    )
                )

    report = _summarize(skill_dir, findings)
    report["name"] = valid_name or skill_dir.name
    report["description"] = desc_clean
    report["description_chars"] = len(desc_clean)
    report["skill_md_lines"] = total_lines
    report["skill_md_chars"] = total_chars
    report["estimated_tokens"] = round(total_chars / 4)
    return report


def _tokenize_description(desc: str) -> set[str]:
    # Focus on the positive capability/trigger part before negative triggers
    parts = NEGATIVE_TRIGGER_RE.split(desc, maxsplit=1)
    positive = parts[0] if parts else desc
    tokens = re.findall(r"[a-z0-9]{3,}", positive.lower())
    return {t for t in tokens if t not in STOPWORDS}


def validate_workspace(skills_root: Path) -> dict[str, Any]:
    """Validate all skill directories under a skills root and check cross-skill overlap."""
    skills_root = skills_root.resolve()
    workspace_findings: list[Finding] = []
    skill_reports: list[dict[str, Any]] = []

    if not skills_root.exists() or not skills_root.is_dir():
        workspace_findings.append(
            Finding("ERROR", "missing-dir", f"Skills root does not exist: {skills_root}")
        )
        return {
            "skills_root": str(skills_root),
            "valid": False,
            "errors": 1,
            "warnings": 0,
            "skills": [],
            "workspace_findings": [asdict(f) for f in workspace_findings],
        }

    # Discover skill dirs (direct children containing SKILL.md)
    candidates = sorted(
        p for p in skills_root.iterdir() if p.is_dir() and not p.name.startswith(".")
    )
    for cand in candidates:
        if (cand / "SKILL.md").exists():
            skill_reports.append(validate_skill(cand))

    if not skill_reports:
        workspace_findings.append(
            Finding("WARN", "no-skills-found", f"No skill directories with SKILL.md found under {skills_root}.")
        )

    # Check optional plugin.json / skills.json in root or parent
    for manifest_name in ("plugin.json", "skills.json"):
        for base in (skills_root, skills_root.parent):
            manifest = base / manifest_name
            if manifest.is_file():
                try:
                    data = json.loads(manifest.read_text(encoding="utf-8"))
                    if not isinstance(data, dict) or (manifest_name == "plugin.json" and not data.get("name")):
                        workspace_findings.append(
                            Finding("ERROR", "invalid-manifest", f"{manifest_name} missing required 'name' field.", str(manifest))
                        )
                except json.JSONDecodeError as exc:
                    workspace_findings.append(
                        Finding("ERROR", "invalid-manifest", f"{manifest_name} invalid JSON: {exc.msg}", str(manifest), exc.lineno)
                    )

    # Check cross-skill trigger overlap via Jaccard similarity on positive description tokens
    token_sets = [
        (rep["name"], _tokenize_description(rep.get("description", "")))
        for rep in skill_reports
    ]
    for i in range(len(token_sets)):
        name_a, tok_a = token_sets[i]
        if not tok_a:
            continue
        for j in range(i + 1, len(token_sets)):
            name_b, tok_b = token_sets[j]
            if not tok_b:
                continue
            union = tok_a | tok_b
            sim = len(tok_a & tok_b) / len(union) if union else 0.0
            if sim >= 0.45:
                workspace_findings.append(
                    Finding(
                        "WARN",
                        "trigger-overlap",
                        f"High positive-trigger overlap ({sim:.0%}) between '{name_a}' and '{name_b}'; sharpen mutual exclusions or merge.",
                    )
                )

    # Check pack-level cumulative description budget (avoids ~30k host listing truncation)
    total_desc_chars = sum(len(rep.get("description", "")) for rep in skill_reports)
    if total_desc_chars > PACK_DESCRIPTION_BUDGET_WARN:
        workspace_findings.append(
            Finding(
                "WARN",
                "pack-description-budget",
                f"Cumulative description size across {len(skill_reports)} skill(s) is {total_desc_chars} chars "
                f"(recommended pack budget: <= {PACK_DESCRIPTION_BUDGET_WARN} chars to avoid host listing truncation).",
            )
        )

    total_errors = sum(r["errors"] for r in skill_reports) + sum(
        1 for f in workspace_findings if f.level == "ERROR"
    )
    total_warnings = sum(r["warnings"] for r in skill_reports) + sum(
        1 for f in workspace_findings if f.level == "WARN"
    )
    return {
        "skills_root": str(skills_root),
        "valid": total_errors == 0,
        "errors": total_errors,
        "warnings": total_warnings,
        "total_description_chars": total_desc_chars,
        "skills": skill_reports,
        "workspace_findings": [asdict(f) for f in workspace_findings],
    }


def _summarize(skill_dir: Path, findings: list[Finding]) -> dict[str, Any]:
    errors = sum(1 for f in findings if f.level == "ERROR")
    warnings = sum(1 for f in findings if f.level == "WARN")
    return {
        "skill_dir": str(skill_dir),
        "valid": errors == 0,
        "errors": errors,
        "warnings": warnings,
        "findings": [asdict(f) for f in findings],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate an Agent Skill directory or skills root.")
    parser.add_argument("skill_dir", help="Path to the skill directory (or skills root with --all).")
    parser.add_argument("--all", action="store_true", help="Validate all skills under a skills root and check cross-skill overlap.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    return parser


def _print_findings(findings: list[dict[str, Any]]) -> None:
    for item in findings:
        loc = item["path"]
        if item["line"] is not None:
            loc = f"{loc}:{item['line']}"
        prefix = f" {loc}" if loc else ""
        print(f"  {item['level']} [{item['code']}]{prefix}: {item['message']}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target = Path(args.skill_dir)

    if args.all:
        report = validate_workspace(target)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            status = "PASS" if report["valid"] and (not args.strict or report["warnings"] == 0) else "FAIL"
            print(
                f"[{status}] {report['skills_root']} "
                f"({len(report['skills'])} skill(s), {report['errors']} error(s), {report['warnings']} warning(s))"
            )
            for srep in report["skills"]:
                sstat = "PASS" if srep["valid"] and (not args.strict or srep["warnings"] == 0) else "FAIL"
                print(f"  [{sstat}] {srep['name']} ({srep['errors']} error(s), {srep['warnings']} warning(s))")
                _print_findings(srep["findings"])
            if report["workspace_findings"]:
                print("  Workspace checks:")
                _print_findings(report["workspace_findings"])
    else:
        report = validate_skill(target)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            status = "PASS" if report["valid"] and (not args.strict or report["warnings"] == 0) else "FAIL"
            print(
                f"[{status}] {report['skill_dir']} "
                f"({report['errors']} error(s), {report['warnings']} warning(s))"
            )
            _print_findings(report["findings"])
            if status == "PASS":
                print("  Next: verify CLI/output contracts, execute bundled scripts, and run Phase 7 A/B eval before shipping.")

    if report["errors"] > 0:
        return 1
    if args.strict and report["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Scaffold a spec-compliant Agent Skill directory with zero external dependencies."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED_WORDS = ("anthropic", "claude")
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

HOST_DEFAULT_TARGETS = {
    "antigravity": ".agents/skills",
    "codex": ".agents/skills",
    "claude": ".claude/skills",
    "cursor": ".cursor/skills",
    "gemini": ".gemini/skills",
    "copilot": ".github/skills",
}

ARCHETYPE_TEMPLATES = {
    "workflow": "SKILL.md.tmpl",
    "creative": "SKILL.creative.md.tmpl",
    "framework": "SKILL.framework.md.tmpl",
    "overlay": "SKILL.overlay.md.tmpl",
}


def validate_name(name: str) -> str | None:
    if not name:
        return "Skill name must not be empty."
    if len(name) > 64:
        return f"Skill name '{name}' exceeds 64 characters ({len(name)})."
    if "<" in name or ">" in name:
        return f"Skill name '{name}' must not contain XML tags."
    if not NAME_RE.match(name):
        return (
            f"Skill name '{name}' must use lowercase letters, digits, and single "
            "hyphens only (no leading, trailing, or consecutive hyphens)."
        )
    for word in RESERVED_WORDS:
        if word in name:
            return f"Skill name '{name}' contains reserved word '{word}'."
    return None


def title_from_name(name: str) -> str:
    return " ".join(part.capitalize() for part in name.split("-"))


def yaml_quote(value: str) -> str:
    """Safely double-quote a YAML scalar value."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def wrap_description(text: str, width: int = 76) -> str:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(f"  {current}")
            current = word
    if current:
        lines.append(f"  {current}")
    return "\n".join(lines) if lines else "  "


def render_skill_md(
    name: str,
    description: str,
    compatibility: str,
    author: str,
    summary: str,
    license_id: str = "",
    category: str = "",
    archetype: str = "workflow",
) -> str:
    tmpl_name = ARCHETYPE_TEMPLATES.get(archetype)
    if not tmpl_name:
        raise ValueError(f"Unknown archetype '{archetype}'. Expected one of: {', '.join(ARCHETYPE_TEMPLATES)}")
    template_path = TEMPLATES_DIR / tmpl_name
    if not template_path.exists():
        raise FileNotFoundError(f"Missing template: {template_path}")

    raw = template_path.read_text(encoding="utf-8")
    rendered = raw.replace("  {{DESCRIPTION}}", wrap_description(description))
    rendered = rendered.replace("{{NAME}}", name)
    rendered = rendered.replace("{{COMPATIBILITY}}", compatibility.replace("\\", "\\\\").replace('"', '\\"'))
    # Quote author safely if it contains YAML-special characters or spaces
    safe_author = yaml_quote(author) if re.search(r'[:#@*!&%{}\[\],?|\s"\']', author) or not author else author
    rendered = rendered.replace("{{AUTHOR}}", safe_author)
    rendered = rendered.replace("{{TITLE}}", title_from_name(name))
    rendered = rendered.replace("{{SUMMARY}}", summary)

    if not compatibility:
        rendered = re.sub(r'^compatibility: ""\n', "", rendered, flags=re.MULTILINE)

    if license_id:
        rendered = rendered.replace("metadata:\n", f"license: {yaml_quote(license_id)}\nmetadata:\n", 1)

    if category:
        rendered = rendered.replace(
            '  version: "0.1.0"\n',
            f'  version: "0.1.0"\n  category: {yaml_quote(category)}\n',
            1,
        )

    return rendered


def render_evals(name: str) -> str:
    template_path = TEMPLATES_DIR / "eval-cases.json.tmpl"
    if not template_path.exists():
        raise FileNotFoundError(f"Missing template: {template_path}")
    return template_path.read_text(encoding="utf-8").replace("{{NAME}}", name)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scaffold a new Agent Skill directory conforming to the Agent Skills spec."
    )
    parser.add_argument("name", help="Skill name in kebab-case (1-64 chars, matches directory name).")
    parser.add_argument(
        "--target",
        default=None,
        help="Parent directory where the skill folder will be created (default: .agents/skills or --host default).",
    )
    parser.add_argument(
        "--host",
        choices=sorted(HOST_DEFAULT_TARGETS.keys()),
        default=None,
        help="Target host preset for default workspace skills directory (ignored if --target is explicitly set).",
    )
    parser.add_argument(
        "--archetype",
        choices=sorted(ARCHETYPE_TEMPLATES.keys()),
        default="workflow",
        help="Template archetype: workflow (code/ops/data/audit), creative (design/media), framework (PM/marketing/research), or overlay (behavioral/style).",
    )
    parser.add_argument(
        "--description",
        default="TODO: Describe what this skill does, when to use it, and what NOT to use it for.",
        help="Trigger description for YAML frontmatter (<= 1024 chars; ideal <= 500 chars).",
    )
    parser.add_argument(
        "--summary",
        default="TODO: Replace with a one-sentence mission statement for this skill.",
        help="One-line summary below the H1 title.",
    )
    parser.add_argument(
        "--compatibility",
        default="",
        help="Optional runtime/tool compatibility note (<= 500 chars).",
    )
    parser.add_argument(
        "--author",
        default="team",
        help="Metadata author value (default: team).",
    )
    parser.add_argument(
        "--license",
        default="",
        help="Optional SPDX license identifier (e.g., MIT, Apache-2.0).",
    )
    parser.add_argument(
        "--category",
        default="",
        help="Optional metadata category value (e.g., testing, design, marketing, ops).",
    )
    parser.add_argument("--with-references", action="store_true", help="Create references/ directory.")
    parser.add_argument("--with-scripts", action="store_true", help="Create scripts/ directory.")
    parser.add_argument("--with-examples", action="store_true", help="Create examples/ directory.")
    parser.add_argument("--with-resources", action="store_true", help="Create resources/ directory.")
    parser.add_argument("--with-evals", action="store_true", help="Create evals/eval-cases.json starter.")
    parser.add_argument("--force", action="store_true", help="Allow writing into an existing skill directory.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without writing files.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    name_err = validate_name(args.name)
    if name_err:
        print(f"ERROR: {name_err}", file=sys.stderr)
        return 2

    if len(args.description) > 1024:
        print(
            f"ERROR: Description exceeds 1024 characters ({len(args.description)}).",
            file=sys.stderr,
        )
        return 2

    if "<" in args.description or ">" in args.description:
        print("ERROR: Description must not contain XML tags ('<' or '>').", file=sys.stderr)
        return 2

    if len(args.compatibility) > 500:
        print(
            f"ERROR: Compatibility exceeds 500 characters ({len(args.compatibility)}).",
            file=sys.stderr,
        )
        return 2

    target_root = args.target or (HOST_DEFAULT_TARGETS[args.host] if args.host else ".agents/skills")
    skill_dir = Path(target_root) / args.name
    if skill_dir.exists() and not args.force:
        print(
            f"ERROR: Target directory already exists: {skill_dir}. Use --force to overwrite.",
            file=sys.stderr,
        )
        return 1

    subdirs = []
    for flag, folder in (
        (args.with_references, "references"),
        (args.with_scripts, "scripts"),
        (args.with_examples, "examples"),
        (args.with_resources, "resources"),
        (args.with_evals, "evals"),
    ):
        if flag:
            subdirs.append(skill_dir / folder)

    skill_md_path = skill_dir / "SKILL.md"
    planned_files = [skill_md_path]
    if args.with_evals:
        planned_files.append(skill_dir / "evals" / "eval-cases.json")

    if args.dry_run:
        plan = {
            "skill_dir": str(skill_dir),
            "archetype": args.archetype,
            "directories": [str(skill_dir)] + [str(d) for d in subdirs],
            "files": [str(p) for p in planned_files],
        }
        print(json.dumps(plan, indent=2))
        return 0

    try:
        skill_md_content = render_skill_md(
            name=args.name,
            description=args.description.strip(),
            compatibility=args.compatibility.strip(),
            author=args.author.strip(),
            summary=args.summary.strip(),
            license_id=args.license.strip(),
            category=args.category.strip(),
            archetype=args.archetype,
        )
        evals_content = render_evals(args.name) if args.with_evals else None
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    skill_dir.mkdir(parents=True, exist_ok=True)
    for subdir in subdirs:
        subdir.mkdir(parents=True, exist_ok=True)

    skill_md_path.write_text(skill_md_content, encoding="utf-8", newline="\n")
    if evals_content is not None:
        (skill_dir / "evals" / "eval-cases.json").write_text(
            evals_content, encoding="utf-8", newline="\n"
        )

    print(f"Scaffolded '{args.archetype}' skill '{args.name}' at {skill_dir}")
    for path in planned_files:
        print(f"  created: {path}")
    for subdir in subdirs:
        print(f"  dir:     {subdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

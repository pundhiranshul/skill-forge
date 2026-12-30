#!/usr/bin/env python3
"""Record, list, promote, and supersede skill lessons (desist/emulate ledger).

Zero third-party dependencies (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_KINDS = ("desist", "emulate")
VALID_SEVERITIES = ("high", "medium", "low")
VALID_STATUSES = ("open", "promoted", "superseded")
VALID_EVAL_CATEGORIES = (
    "should_trigger_explicit",
    "should_trigger_implicit",
    "should_not_trigger",
    "boundary_or_safety",
)

VERSION_LINE_RE = re.compile(
    r'^(\s*version:\s*)(["\']?)(\d+)\.(\d+)\.(\d+)(["\']?)(\s*(?:#.*)?)$',
    re.MULTILINE,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lessons_path(skill_dir: Path) -> Path:
    return skill_dir / "evals" / "lessons.jsonl"


def load_lessons(skill_dir: Path) -> list[dict[str, Any]]:
    path = _lessons_path(skill_dir)
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for idx, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{idx}: invalid JSON ({exc.msg})") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{idx}: expected JSON object")
        records.append(obj)
    return records


def save_lessons(skill_dir: Path, records: list[dict[str, Any]]) -> Path:
    path = _lessons_path(skill_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(rec, ensure_ascii=False) for rec in records]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return path


def _next_id(records: list[dict[str, Any]]) -> str:
    max_num = 0
    for rec in records:
        rid = str(rec.get("id", ""))
        m = re.match(r"^L-(\d+)$", rid)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"L-{max_num + 1:03d}"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def bump_skill_version(skill_dir: Path, part: str) -> tuple[str, str]:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise FileNotFoundError(f"Missing SKILL.md in {skill_dir}")
    text = skill_md.read_text(encoding="utf-8")
    # Restrict replacement to YAML frontmatter
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md is missing YAML frontmatter.")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("SKILL.md has unterminated YAML frontmatter.")

    fm = "".join(lines[: end_idx + 1])
    rest = "".join(lines[end_idx + 1 :])

    match = VERSION_LINE_RE.search(fm)
    if not match:
        raise ValueError("No semver metadata.version line found in SKILL.md frontmatter.")

    major, minor, patch = int(match.group(3)), int(match.group(4)), int(match.group(5))
    old_ver = f"{major}.{minor}.{patch}"
    if part == "major":
        major, minor, patch = major + 1, 0, 0
    elif part == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1
    new_ver = f"{major}.{minor}.{patch}"

    prefix, q1, _, _, _, q2, suffix = match.groups()
    quote = q1 or q2 or '"'
    replacement = f"{prefix}{quote}{new_ver}{quote}{suffix}"
    new_fm = fm[: match.start()] + replacement + fm[match.end() :]
    skill_md.write_text(new_fm + rest, encoding="utf-8")
    return old_ver, new_ver


def append_regression_eval(
    skill_dir: Path,
    lesson_id: str,
    prompt: str,
    category: str,
    expected_trigger: bool,
    rule: str,
) -> Path:
    evals_path = skill_dir / "evals" / "eval-cases.json"
    if evals_path.is_file():
        data = json.loads(evals_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
            raise ValueError(f"{evals_path} must be a JSON object with a 'cases' list.")
    else:
        evals_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "skill": skill_dir.name,
            "version": "1.0",
            "notes": "Trigger and regression evaluation cases.",
            "cases": [],
        }

    case_id = f"reg-{lesson_id.lower()}"
    existing_ids = {str(c.get("id", "")) for c in data["cases"] if isinstance(c, dict)}
    suffix = 2
    while case_id in existing_ids:
        case_id = f"reg-{lesson_id.lower()}-{suffix}"
        suffix += 1

    data["cases"].append(
        {
            "id": case_id,
            "category": category,
            "prompt": prompt.strip(),
            "expected_trigger": expected_trigger,
            "expected_checks": [rule.strip()],
        }
    )
    evals_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return evals_path


def cmd_record(args: argparse.Namespace) -> int:
    skill_dir = Path(args.skill_dir).resolve()
    if not (skill_dir / "SKILL.md").is_file():
        print(f"ERROR: Not a valid skill directory (missing SKILL.md): {skill_dir}", file=sys.stderr)
        return 1

    records = load_lessons(skill_dir)
    norm_rule = _normalize(args.rule)
    now = _utc_now()

    for rec in records:
        if rec.get("kind") == args.kind and _normalize(str(rec.get("rule", ""))) == norm_rule:
            rec["occurrences"] = int(rec.get("occurrences", 1)) + 1
            rec["last_seen"] = now
            if args.evidence.strip() and args.evidence.strip() not in str(rec.get("evidence", "")):
                rec["evidence"] = f"{rec.get('evidence', '')}; {args.evidence.strip()}".strip("; ")
            # Escalate severity if newly observed at higher severity
            rank = {"low": 0, "medium": 1, "high": 2}
            if rank[args.severity] > rank.get(str(rec.get("severity", "low")), 0):
                rec["severity"] = args.severity
            if rec.get("status") == "superseded":
                rec["status"] = "open"
            save_lessons(skill_dir, records)
            if args.json:
                print(json.dumps({"action": "updated", "lesson": rec}, indent=2))
            else:
                print(f"Updated existing lesson {rec['id']} (occurrences={rec['occurrences']}, status={rec['status']}).")
            return 0

    entry = {
        "id": _next_id(records),
        "timestamp": now,
        "last_seen": now,
        "kind": args.kind,
        "severity": args.severity,
        "context": args.context.strip(),
        "rule": args.rule.strip(),
        "evidence": args.evidence.strip(),
        "occurrences": 1,
        "status": "open",
        "promoted_to": "",
    }
    records.append(entry)
    path = save_lessons(skill_dir, records)
    if args.json:
        print(json.dumps({"action": "created", "path": str(path), "lesson": entry}, indent=2))
    else:
        print(f"Recorded {entry['kind']} lesson {entry['id']} ({entry['severity']}) in {path}")
        if entry["kind"] == "desist" and entry["severity"] == "high":
            print("Note: High-severity desist lesson should be promoted into SKILL.md immediately.")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    skill_dir = Path(args.skill_dir).resolve()
    if not (skill_dir / "SKILL.md").is_file():
        print(f"ERROR: Not a valid skill directory (missing SKILL.md): {skill_dir}", file=sys.stderr)
        return 1

    records = load_lessons(skill_dir)
    filtered = [
        rec
        for rec in records
        if (args.status == "all" or rec.get("status") == args.status)
        and (args.kind == "all" or rec.get("kind") == args.kind)
    ]

    if args.json:
        print(json.dumps({"skill": skill_dir.name, "count": len(filtered), "lessons": filtered}, indent=2))
        return 0

    if not filtered:
        print(f"No lessons matching status={args.status}, kind={args.kind} in {skill_dir.name}.")
        return 0

    for rec in filtered:
        occ = rec.get("occurrences", 1)
        promo = f" -> {rec['promoted_to']}" if rec.get("promoted_to") else ""
        print(
            f"[{rec.get('id')}] ({rec.get('kind')}/{rec.get('severity')}, status={rec.get('status')}, x{occ}{promo}) "
            f"{rec.get('rule')}"
        )
    return 0


def cmd_promote(args: argparse.Namespace) -> int:
    skill_dir = Path(args.skill_dir).resolve()
    if not (skill_dir / "SKILL.md").is_file():
        print(f"ERROR: Not a valid skill directory (missing SKILL.md): {skill_dir}", file=sys.stderr)
        return 1

    records = load_lessons(skill_dir)
    target = next((r for r in records if r.get("id") == args.id), None)
    if target is None:
        print(f"ERROR: Lesson '{args.id}' not found in {_lessons_path(skill_dir)}.", file=sys.stderr)
        return 1

    target["status"] = "promoted"
    target["promoted_to"] = args.promoted_to.strip()
    target["promoted_at"] = _utc_now()
    save_lessons(skill_dir, records)

    result: dict[str, Any] = {"lesson": target}
    if args.bump:
        old_ver, new_ver = bump_skill_version(skill_dir, args.bump)
        result["version_bump"] = {"from": old_ver, "to": new_ver}

    if args.add_eval_prompt:
        evals_path = append_regression_eval(
            skill_dir=skill_dir,
            lesson_id=args.id,
            prompt=args.add_eval_prompt,
            category=args.eval_category,
            expected_trigger=(args.expected_trigger == "true"),
            rule=str(target.get("rule", "")),
        )
        result["eval_updated"] = str(evals_path)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        msg = f"Promoted lesson {args.id} -> {target['promoted_to']}"
        if "version_bump" in result:
            vb = result["version_bump"]
            msg += f" (version {vb['from']} -> {vb['to']})"
        if "eval_updated" in result:
            msg += f" + added regression eval to {result['eval_updated']}"
        print(msg)
    return 0


def cmd_supersede(args: argparse.Namespace) -> int:
    skill_dir = Path(args.skill_dir).resolve()
    if not (skill_dir / "SKILL.md").is_file():
        print(f"ERROR: Not a valid skill directory (missing SKILL.md): {skill_dir}", file=sys.stderr)
        return 1

    records = load_lessons(skill_dir)
    target = next((r for r in records if r.get("id") == args.id), None)
    if target is None:
        print(f"ERROR: Lesson '{args.id}' not found in {_lessons_path(skill_dir)}.", file=sys.stderr)
        return 1

    target["status"] = "superseded"
    target["superseded_reason"] = args.reason.strip()
    target["superseded_at"] = _utc_now()
    save_lessons(skill_dir, records)
    if args.json:
        print(json.dumps({"lesson": target}, indent=2))
    else:
        print(f"Superseded lesson {args.id}: {target['superseded_reason']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage a skill's structured desist/emulate lesson ledger (evals/lessons.jsonl)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_rec = sub.add_parser("record", help="Record a desist (avoid failure) or emulate (repeat success) lesson.")
    p_rec.add_argument("skill_dir", help="Path to the target skill directory.")
    p_rec.add_argument("--kind", choices=VALID_KINDS, required=True, help="desist (avoid) or emulate (repeat).")
    p_rec.add_argument("--severity", choices=VALID_SEVERITIES, default="medium", help="Lesson impact severity.")
    p_rec.add_argument("--context", required=True, help="Task, command, or trigger context where this occurred.")
    p_rec.add_argument("--rule", required=True, help="Concrete rule to desist from or emulate in future runs.")
    p_rec.add_argument("--evidence", required=True, help="Observed error, output, or metric backing the lesson.")
    p_rec.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_rec.set_defaults(func=cmd_record)

    p_list = sub.add_parser("list", help="List recorded lessons for a skill.")
    p_list.add_argument("skill_dir", help="Path to the target skill directory.")
    p_list.add_argument("--status", choices=(*VALID_STATUSES, "all"), default="all", help="Filter by lesson status.")
    p_list.add_argument("--kind", choices=(*VALID_KINDS, "all"), default="all", help="Filter by lesson kind.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_list.set_defaults(func=cmd_list)

    p_pro = sub.add_parser("promote", help="Mark a lesson promoted into SKILL.md, optionally bump version & add eval.")
    p_pro.add_argument("skill_dir", help="Path to the target skill directory.")
    p_pro.add_argument("--id", required=True, help="Lesson ID to promote (e.g., L-001).")
    p_pro.add_argument("--promoted-to", required=True, help="Target location (e.g., SKILL.md#guardrails).")
    p_pro.add_argument("--bump", choices=("patch", "minor", "major"), default=None, help="Bump metadata.version in SKILL.md.")
    p_pro.add_argument("--add-eval-prompt", default=None, help="Append a regression test prompt to evals/eval-cases.json.")
    p_pro.add_argument("--eval-category", choices=VALID_EVAL_CATEGORIES, default="boundary_or_safety", help="Category for the added eval case.")
    p_pro.add_argument("--expected-trigger", choices=("true", "false"), default="true", help="Expected trigger boolean for the added eval case.")
    p_pro.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_pro.set_defaults(func=cmd_promote)

    p_sup = sub.add_parser("supersede", help="Mark an outdated lesson as superseded.")
    p_sup.add_argument("skill_dir", help="Path to the target skill directory.")
    p_sup.add_argument("--id", required=True, help="Lesson ID to supersede (e.g., L-002).")
    p_sup.add_argument("--reason", required=True, help="Why this lesson no longer applies.")
    p_sup.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_sup.set_defaults(func=cmd_supersede)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

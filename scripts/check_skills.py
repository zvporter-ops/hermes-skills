#!/usr/bin/env python3
"""Validate every skill directory in this repo.

Checks: a SKILL.md exists, it opens with frontmatter, the frontmatter declares a
name and a description, and the body is long enough to contain a procedure.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "skills"
MIN_BODY = 200


def check_skill(path):
    problems = []
    skill_file = path / "SKILL.md"
    if not skill_file.is_file():
        return [f"{path.name}: no SKILL.md"]
    text = skill_file.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return [f"{path.name}: no frontmatter"]
    end = text.find("\n---", 3)
    if end == -1:
        return [f"{path.name}: unterminated frontmatter"]
    header = text[3:end]
    if not re.search(r"^name:\s*\S+", header, re.MULTILINE):
        problems.append(f"{path.name}: frontmatter missing name")
    if not re.search(r"^description:\s*\S+", header, re.MULTILINE):
        problems.append(f"{path.name}: frontmatter missing description")
    body = text[end + 4:].strip()
    if len(body) < MIN_BODY:
        problems.append(f"{path.name}: body too short ({len(body)} chars, minimum {MIN_BODY})")
    return problems


def main():
    if not ROOT.is_dir():
        print(f"skills directory not found at {ROOT}")
        return 1
    directories = sorted(path for path in ROOT.iterdir() if path.is_dir())
    problems = []
    for directory in directories:
        problems.extend(check_skill(directory))
    print(f"checked {len(directories)} skills")
    for problem in problems:
        print("  " + problem)
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

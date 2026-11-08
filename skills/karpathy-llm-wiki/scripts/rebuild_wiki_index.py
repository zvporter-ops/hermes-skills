#!/usr/bin/env python3
"""
Maintenance helper: rebuild wiki/index.md from live file tree.
Safe to rerun. Overwrites index.md in place.
"""

from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime

VAULT = Path("$VAULT_ROOT")
WIKI = VAULT / "wiki"
TRANSCRIPTS = WIKI / "transcripts"
SOURCES = WIKI / "sources"
QUESTIONS = WIKI / "questions"
RESEARCH = WIKI / "research"
ENTITIES = WIKI / "entities"
CONCEPTS = WIKI / "concepts"
FOX = WIKI / "FOX"

SECTION_PATHS = {
    "## Entities": ENTITIES,
    "## Concepts": CONCEPTS,
    "## Comparisons": None,
    "## Sources": SOURCES,
    "## Recent Research": RESEARCH,
    "## Research Synthesis": RESEARCH,
    "## Questions": QUESTIONS,
    "## Transcripts": TRANSCRIPTS,
    "## FOX": FOX,
}

SKIP = {"README.md", "SCHEMA.md", "_master-index.md"}


def page_title(path: Path) -> str:
    for ln in path.read_text(errors="ignore").splitlines():
        if ln.startswith("# "):
            return ln[2:].strip()
    return path.stem.replace("-", " ").replace("_", " ").title()


def page_summary(path: Path) -> str:
    text = path.read_text(errors="ignore")
    m = re.search(r"^>\s*(.+)$", text, re.M)
    if m:
        return m.group(1).strip()
    for ln in text.splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            return ln[:120]
    return ""


def pages_for(dirpath: Path | None) -> list[tuple[str, str, str]]:
    if dirpath is None or not dirpath.exists():
        return []
    out = []
    for p in sorted(dirpath.rglob("*.md")):
        if p.name in SKIP:
            continue
        out.append((p.stem, page_title(p), page_summary(p)))
    return out


def build() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    entities = pages_for(ENTITIES)
    concepts = pages_for(CONCEPTS)
    sources = pages_for(SOURCES)
    research = pages_for(RESEARCH)
    questions = pages_for(QUESTIONS)
    transcripts = pages_for(TRANSCRIPTS)
    fox = pages_for(FOX)

    def table(rows):
        body = ["| Page | Summary | Updated |", "|------|---------|---------|"]
        for _, title, summary in rows:
            body.append(f"| [[{title}]] | {summary} | {today} |")
        body.append("")
        return body

    lines = [
        "# Vault_01 Wiki",
        "",
        "> Content catalog. Every wiki page listed under its type with a one-line summary.",
        "> Read this first to find relevant pages for any query.",
        f"> Last updated: {today} | Total pages: {sum(len(x) for x in [entities, concepts, sources, research, questions, transcripts, fox])}",
        "",
    ]

    sections = {
        "## Entities": entities,
        "## Concepts": concepts,
        "## Research Synthesis": research,
        "## Questions": questions,
        "## Sources": sources,
        "## FOX": fox,
        "## Transcripts": transcripts,
    }
    for heading, rows in sections.items():
        if rows:
            lines += [heading] + table(rows)
    return "\n".join(lines)


(WIKI / "index.md").write_text(build())
print("rebuilt", WIKI / "index.md")

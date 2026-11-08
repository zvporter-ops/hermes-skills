#!/usr/bin/env python3
"""
Consolidate all wiki mapping reports into a single prioritized action list.
Handles two known section-naming conventions across wiki mappers:
- "NEW_CONCEPTS" / "UPDATE_CONCEPTS" / "MISSING_CITATIONS" / "PRACTICE_SUMMARIES"
- "New Wiki Pages Needed" / "Existing Pages That Need Updates" / "Missing Citations" / "Practice Summaries"

Usage: python3 scripts/consolidate_wiki_mappings.py
Output: reports/wiki-action-list.md
"""
import os, re
from collections import defaultdict

def get_section_content(content, section_heading):
    m = re.search(r'(?:## \d+\.?\s*' + re.escape(section_heading) + r'|\n## ' + re.escape(section_heading) + r')', content)
    if not m:
        m = re.search(r'## ' + re.escape(section_heading), content)
    if not m:
        return ""
    rest = content[m.end():]
    next_h = re.search(r'\n## ', rest)
    return rest[:next_h.start()] if next_h else rest

def extract_concept_name(heading):
    return re.sub(r'^###\s*\d+\.?\s*', '', heading.strip()).strip()

def extract_sections(filepath):
    with open(filepath) as f:
        content = f.read()
    r = {"file": os.path.basename(filepath), "new_concepts": [], "update_concepts": [], "missing_citations": [], "practice_summaries": []}

    # NEW_CONCEPTS (try both naming conventions)
    for sn in ["NEW_CONCEPTS", "New Wiki Pages Needed"]:
        section = get_section_content(content, sn)
        if section:
            break
    if section:
        for m in re.finditer(r'(### \d+\.?\s*[\w/\s\-\'()]+)', section):
            name = extract_concept_name(m.group())
            pos = m.end()
            next_m = re.search(r'\n### ', section[pos:])
            block = section[pos:pos+next_m.start()] if next_m else section[pos:]
            paras = [p.strip() for p in block.split('\n\n') if p.strip() and not p.strip().startswith('###') and not p.strip().startswith('Content outline')]
            r["new_concepts"].append({"name": name, "desc": paras[0] if paras else block[:300]})

    # UPDATE_CONCEPTS
    for sn in ["UPDATE_CONCEPTS", "Existing Pages That Need Updates"]:
        section = get_section_content(content, sn)
        if section:
            break
    if section:
        for m in re.finditer(r'(### \d+\.?\s*[\w/\s\-\'()]+)', section):
            name = extract_concept_name(m.group())
            pos = m.end()
            next_m = re.search(r'\n### ', section[pos:])
            block = section[pos:pos+next_m.start()] if next_m else section[pos:]
            paras = [p.strip() for p in block.split('\n\n') if p.strip()]
            desc = re.sub(r'\n{2,}', ' ', paras[0]) if paras else ""
            r["update_concepts"].append({"name": name, "detail": desc})

    # MISSING_CITATIONS
    section = get_section_content(content, "Missing Citations") or get_section_content(content, "MISSING_CITATIONS")
    if section:
        table_rows = re.findall(r'\|\s*([^|]+?)\s*\|\s*([^|]*)', section)
        if table_rows:
            for page, detail in table_rows:
                if page.strip():
                    r["missing_citations"].append({"page": page.strip(), "detail": detail.strip()})
        else:
            for line in section.split('\n'):
                line = line.strip()
                if line.startswith('- ') or line.startswith('| '):
                    if line.startswith('| '):
                        parts = [p.strip() for p in line.split('|') if p.strip()]
                        if parts:
                            r["missing_citations"].append({"page": parts[0], "detail": ' '.join(parts[1:])})
                    else:
                        r["missing_citations"].append({"page": line.strip('- ').strip(), "detail": ""})

    # PRACTICE_SUMMARIES
    for sn in ["PRACTICE_SUMMARIES", "Practice Summaries"]:
        section = get_section_content(content, sn)
        if section:
            break
    if section:
        for m in re.finditer(r'(### \d+\.?\s*[\w/\s\-\'()]+)', section):
            name = extract_concept_name(m.group())
            pos = m.end()
            next_m = re.search(r'\n### ', section[pos:])
            block = section[pos:pos+next_m.start()] if next_m else section[pos:]
            paras = [p.strip() for p in block.split('\n\n') if p.strip()]
            desc = re.sub(r'\n{2,}', ' ', paras[0]) if paras else ""
            r["practice_summaries"].append({"name": name, "desc": desc})

    return r

# Main
BASE = "$VAULT_ROOT/reports/batch-analysis"
wiki_files = [os.path.join(BASE, f) for f in sorted(os.listdir(BASE)) if f.startswith('wiki-') and (f.endswith('.md') or f.endswith('.md.md'))]
all_results = [extract_sections(wf) for wf in wiki_files]

new_map = defaultdict(list)
update_map = defaultdict(list)
cite_map = defaultdict(list)
pract_map = defaultdict(list)

for r in all_results:
    for c in r["new_concepts"]: new_map[c["name"]].append((r["file"], c["desc"]))
    for c in r["update_concepts"]: update_map[c["name"]].append({"source": r["file"], "detail": c.get("detail", "")})
    for c in r["missing_citations"]: cite_map[c["page"]].append({"source": r["file"], "detail": c.get("detail", "")})
    for p in r["practice_summaries"]: pract_map[p["name"]].append({"source": r["file"], "desc": p.get("desc", "")})

out = []
out.append("# Master Wiki Action List\n")
out.append(f"**Generated:** 2026-08-13 | **Source files:** {len(wiki_files)} wiki mapping reports\n---\n")

out.append("\n## PART 1: NEW PAGES TO CREATE\n**Total: {} unique new concepts**\n".format(len(new_map)))
for name, sources in sorted(new_map.items(), key=lambda x: -len(x[1])):
    out.append("### {}\n*From: {}*\n{}\n".format(name, ", ".join([s[0] for s in sources]), sources[0][1]))

out.append("\n## PART 2: EXISTING PAGES TO EXPAND\n**Total: {} existing concepts needing updates**\n".format(len(update_map)))
for name, sources in sorted(update_map.items(), key=lambda x: -len(x[1])):
    out.append("### {}\n*Flagged by: {}*\n".format(name, ", ".join([s["source"] for s in sources])))
    for s in sources[:5]:
        if s["detail"]:
            out.append("- **{}**: {}\n".format(s["source"], s["detail"][:200]))

out.append("\n## PART 3: MISSING CITATIONS\n**Total: {} pages with missing citations**\n".format(len(cite_map)))
for page, sources in sorted(cite_map.items(), key=lambda x: -len(x[1])):
    out.append("### {}\n*Needs sources from: {}*\n".format(page, ", ".join([s["source"] for s in sources])))

out.append("\n## PART 4: PRACTICE INDEX\n**Total: {} unique practices cataloged**\n".format(len(pract_map)))
for name, sources in sorted(pract_map.items()):
    out.append("### {}\n*From: {}*\n".format(name, ", ".join([s["source"] for s in sources])))

out.append("\n## PART 5: PRIORITY MATRIX\n")
high = [(n, len(s)) for n, s in new_map.items() if len(s) >= 2]
top_upd = [(n, len(s)) for n, s in update_map.items() if len(s) >= 5]
top_cite = [(p, len(s)) for p, s in cite_map.items() if len(s) >= 3]

out.append("### High Priority: Multi-Call New Concepts\n")
for name, cnt in sorted(high, key=lambda x: -x[1]):
    out.append("- **{}** ({} calls)\n".format(name, cnt))
out.append("\n### Critical Updates: Most-Flagged Existing Pages\n")
for name, cnt in sorted(top_upd, key=lambda x: -x[1]):
    out.append("- **{}** ({} calls want updates)\n".format(name, cnt))
out.append("\n### Citation Backlog: Pages Needing Multiple Sources\n")
for page, cnt in sorted(top_cite, key=lambda x: -x[1]):
    out.append("- **{}** ({} missing)\n".format(page, cnt))
out.append("\n---\n*Consolidated from {} wiki mapping reports.*\n".format(len(wiki_files)))

master_path = "$VAULT_ROOT/reports/wiki-action-list.md"
with open(master_path, 'w') as f:
    f.write('\n'.join(out))

print(f"Master: {master_path} ({len(out)} lines)")
print(f"NEW: {len(new_map)} | UPDATE: {len(update_map)} | MISSING: {len(cite_map)} | PRACTICES: {len(pract_map)}")

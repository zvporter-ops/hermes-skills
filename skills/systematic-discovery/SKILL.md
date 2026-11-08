---
name: systematic-discovery
description: "Find files: probe fact store, then check attachments."
version: 1.0.0
author: Hermes Agent
license: MIT
---

# Systematic Discovery

## When to Use

- User asks you to find files, transcripts, wiki pages, analysis results, or any stored information
- User says they "gave" something or "saved" something and you need to locate it
- Audit or inventory tasks across a project or vault
- Any search where the user has already done some organization work

## Procedure

### Step 1: Fact store probe first

Always start with `fact_store(action='probe', entity='...')` or `fact_store(action='search', query='...')`. This returns structured metadata the user has already captured about where things live.

### Step 2: Immediately follow with targeted file queries

After getting fact store results, **do NOT launch slow recursive directory scans**. Instead:
- Extract the paths from fact store output
- Run `search_files` with specific patterns on those known directories
- For exists/wording questions ("does this exact phrase appear anywhere?"), run ONE vault-root-wide grep (`grep -rIn --include='*.md' '<phrase>' <vault-root> | grep -v .obsidian`) instead of narrowing to the obvious directory — transcripts live in `raw/transcripts/` AND `TZLA_Project/transcripts/`, with derived copies in `TZLA_Project/reports/`, `TZLA_Project/wiki/`, `.agent-state/*/plan.md`, `README.md`, and `raw/todo.md`
- Use `read_file` on exact paths if provided
- Use `ls`-style fast queries (`terminal(command='ls -la <path>')`) on known directories

### Step 3: Check all upload/attachment locations

When the user says they gave/uploaded something, check these locations in order:
1. `raw/` — project raw files
2. `wiki/` — project wiki/concepts/transcripts
3. `reports/` — analysis output
4. `~/.hermes/attachments/` — user-attached files delivered via this chat interface
5. `~/.hermes/cache/web/*.cache.md` + `cache/web/extract-index.json` — Hermes web_extract cache. Any web page fetched in a prior session (incl. YouTube watch pages, whose extracts carry title/channel/description/chapters/TRANSCRIPT) lives here. For "get me the transcript of that <creator> video" this is often the ONLY local copy: grep the cache for the video/channel/speaker, and if it matches, copy the `.cache.md` into the vault's `raw/transcripts/` rather than re-fetching from an API. Check it BEFORE any paid/API/yt-dlp retrieval path.
6. `~/.hermes/cache/videos/`, `cache/documents/`, `cache/audio/` — other content caches
7. Session logs via `session_search` — if the user references a specific session
8. Workspace root and all subdirectories

### Step 4: Batch independent searches

When multiple independent search locations need checking, batch them in one tool call:
```python
search_files(path='raw/', pattern='transcript')
search_files(path='wiki/', pattern='transcript')
search_files(path='~/.hermes/attachments/', pattern='transcript')
```

### Step 5: If nothing found, ask the user

If all locations return nothing, the file may be:
- Named differently than expected
- In a location not covered above
- Only in a session transcript (recover via session_search)

Ask the user for the filename or the session it was last in — do NOT continue blind searching.

## Pitfalls

1. **Slow scans after fast facts** — The fact store is fast (returns metadata instantly). Recursive directory walks take 30+ seconds each. After probing fact store, immediately do targeted queries on the paths it reveals. Slow scans are only useful when fact store returns nothing.

2. **Missing attachment directories** — User-attached files (delivered via chat) land in `~/.hermes/attachments/`, not in the project workspace. If the user says "here you go" or references an uploaded file, check this location first before searching the project tree.

3. **Single-location tunnel vision** — When searching for something the user says they uploaded or saved, don't assume it lives in the project directory. Check workspace, home, attachments, sessions, and anywhere else it might plausibly be. Batch the searches to save time.

4. **SessionSearch requires action parameter** — The `session_search` tool needs both `session_id` and `action` (e.g., `action='read'` or `action='search'`). Missing the action parameter causes silent failure.

5. **Don't assume file names match exactly** — Users may refer to files by topic rather than exact filename. Search by content patterns or partial matches when the exact name is unclear.

6. **Home-wide filename walks time out** — `find /Users/<user> ...` over the whole home hangs past the tool timeout (hit 180s/90s caps here) because it descends huge dirs. Target specific directories (`Downloads`, `Documents`, project roots, `~/.hermes/cache/...`) instead, and when you must grep broadly always prune noise with `-not -path '*/node_modules/*' -not -path '*/site-packages/*' -not -path '*/__pycache__/*'` (or `grep -rI` for binaries) — unpruned greps fill results with venv/protocol-file matches that bury the real hit.

7. **A substring match is not a hit** — Searching a rare/short token (a name, a codename) across a corpus matches unrelated words that merely contain it: "sero" matched "se**ro**tonin", "Exo" matched "**Exo**lution", "vim" matched "a**vim**id". Treat a raw grep hit as a CANDIDATE: read the matched file's head/metadata and confirm the topic actually matches before reporting it. Prefer a word-boundary grep (`grep -rw`) plus manual content verification over trusting the count.

8. **Ambiguous person/channel names: resolve externally first** — When the user refers to a creator/channel/person by an informal or single-token name ("the Sero video", "Ray's talk"), one web_search on `<name> <topic>` disambiguates (real name, channel, the exact video title). Use the resolved title/canonical handle as the key for the subsequent cache/file search — matching on the raw informal token alone is what turns up false positives.
9. **A one-directory 'zero hits' is a scope bug, not a corpus fact** — A no-match count from `raw/transcripts/` (or any single dir) does not license an "appears nowhere / never discussed" answer. The same call can have a verbatim copy in `TZLA_Project/transcripts/`, briefs in `TZLA_Project/raw/transcripts/fathom/brief*`, and analysis copies under `TZLA_Project/reports/analysis-*/` and `wiki/`. Grep the vault root first, then narrow; state the searched scope when reporting a negative.
11. **Discovery is not audit — packaging is not evidence of function.** A breadth-first inventory (`ls`/`du`/`find | wc -l`/`head -25`) tells you what exists, not whether it does what it claims. Before rating an artifact publishable/shippable/ready, read the implementation bodies and check that: advertised parameters are actually referenced, format/domain variants are actually passed through to the executor, and prompt/config dicts built inside a function are not discarded on the next line. Concrete case: a "domain-agnostic" wrapper advertised five domains, built five domain-specific prompt sets (lines 172-178), then called the one hardcoded orchestrator (line 181) and threw them away; its `context=` argument was never referenced anywhere. File counts and `head -25` showed none of this. Also: a README/requirements.txt is a *packaging* proxy, not a quality signal — a repo with a README can be a stub, and a repo without one can be the most complete artifact you own. Rate on behavior first, packaging second, and say which basis you used.

10. **A name mentioned is not a name present** — For "was X told about Y / did anyone walk X through Z", first establish WHO WAS IN THE ROOM: read each transcript's `participants:` frontmatter line, then search fee/price/policy content only within calls where X is a participant. Mid-text name hits in Avanti-internal calls are people being discussed, not attendees; conflating the two flips the answer.
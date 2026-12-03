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

### Step 1a: Spotlight sweep before any absence claim

Before concluding a file is not on disk, run one indexed home-wide filename search — it returns in under a second and cannot time out the way `find` does:

```bash
mdfind -onlyin /Users/<user> "kMDItemFSName == '*<title token>*'c"
```

Search the **title as the user said it**, not the author or subject. "Do you have a PDF for *In Search of the Miraculous*" is answered by `*miraculous*`; an author glob (`*ouspensky*`) returns nothing because the file is named after the book. Run both, but the title token is the one that finds it.

To map where the big collections live, aggregate by directory:

```bash
mdfind -onlyin /Users/<user> "kMDItemFSName == '*.pdf'c" | sed 's|/[^/]*$||' | sort | uniq -c | sort -rn | head -25
```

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

### Step 5: Source is not local — acquire it before reporting missing

If every local location comes back empty, the source may simply not be on disk. Before asking the
user, run the remote-acquisition path in `references/internet-archive-text-extraction.md`: a
logged-in archive.org **browse session** yields the item's own OCR text page by page, which is enough
for page-level citation. Clicking **Borrow** on an item whose flags read `printdisabled` /
`available_to_borrow: false` still starts that session — the flags describe lending policy, not
whether you can read it. Only after that fails do you ask.

### Step 6: Verify a remembered claim before answering it

When the user asserts a specific claim from a source ("he said he made $100,000 from that repo", "she said the study found X"), the claim is a HYPOTHESIS to be checked, not a premise to build on. Order of attack, all scoped to the corpus root:

1. **Numeric forms** — grep every surface form of the figure (`\$100,000`, `100,000`, `100k`, `hundred thousand`, `100 grand`). The remembered number and the recorded number rarely share a format.
2. **Topic nouns** — grep the distinctive nouns (`repo`, `github`, `optimiz`) and keep only hits whose ±350-char window also contains a figure.
3. **Direction check** — separate cost/savings figures from income/revenue figures; a remembered "made $100,000" is frequently a transcript's "$100 of hardware" or "$100,000 of GPUs".
4. **Catalogue check** — read `INDEX.md` (or the equivalent listing) titles. A transcript folder can hold 70+ files and still miss the video the user remembers, so absence in transcripts is NOT absence in the creator's catalogue; say which of the two you established.

Then report the closest real matches and the gap in magnitude/direction, rather than agreeing with the premise. Runnable scripts for steps 1-3: `references/claim-verification-in-corpora.md`.

### Step 7: If nothing found, ask the user

If all locations return nothing, the file may be:
- Named differently than expected
- In a location not covered above
- Only in a session transcript (recover via session_search)

Ask the user for the filename or the session it was last in — do NOT continue blind searching.

## Known library roots on this Mac

"Our library" means these, in this order — `Vault_01` is *not* the book library:

- `/Users/zacharyporter/Documents/TWR/` — personal library: `Books/` (19 PDFs + extractions), `The Library/The Bookshelves/{🍒,💪,💵}`, `G/` (esoteric/Gurdjieff shelf: Ouspensky's *In Search of the Miraculous*), `NLP/`
- `/Users/zacharyporter/Documents/Books/` — ~18 PDFs (Evola, Castaneda, Bruno, New Thought, Lisec)
- `/Users/zacharyporter/Documents/volq/Books/` — ~300 finance/quant PDFs
- `/Users/zacharyporter/Documents/AA/` — 46 PDFs (curriculum)
- `/Users/zacharyporter/Documents/AI_Dev/Vault_01/OSHO/books/` — 311 Osho book PDFs + markdown in `OSHO/books_md/`, indexed in `OSHO/osho_discourses.db` (FTS5 `book_fts`)
- `~/.hermes/attachments/`, `~/.hermes/cache/{web,documents,videos,audio}/`

When the user says "in our library" and a vault-only search came back empty, the miss is scope, not content.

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
10. **Discovery is not audit — packaging is not evidence of function.** A breadth-first inventory (`ls`/`du`/`find | wc -l`/`head -25`) tells you what exists, not whether it does what it claims. Before rating an artifact publishable/shippable/ready, read the implementation bodies and check that: advertised parameters are actually referenced, format/domain variants are actually passed through to the executor, and prompt/config dicts built inside a function are not discarded on the next line. Concrete case: a "domain-agnostic" wrapper advertised five domains, built five domain-specific prompt sets (lines 172-178), then called the one hardcoded orchestrator (line 181) and threw them away; its `context=` argument was never referenced anywhere. File counts and `head -25` showed none of this. Also: a README/requirements.txt is a *packaging* proxy, not a quality signal — a repo with a README can be a stub, and a repo without one can be the most complete artifact you own. Rate on behavior first, packaging second, and say which basis you used.

11. **Item metadata flags are not availability** — `available_to_borrow: false`,
    `max_borrowable_copies: 0` and `is_readable: false` describe the lending policy, not the read
    path. A print-disabled-restricted item still opens a one-hour browse session when you click
    Borrow, and the OCR text layer is served the whole time. Concluding "not available" from the
    flags and telling the user to scan their own copy is a wrong answer reached cheaply.

12. **Primary source outranks secondary summaries — and summaries drift on numbers.** Published
    write-ups of a book's framework reliably agree on the shape and disagree on the specifics:
    interview counts, price bands, question counts, stage names. Pull the page before repeating a
    number, and when a summary and the book conflict, the book wins and the summary gets corrected
    in place rather than footnoted as a variant. Cite by printed page and state the leaf→page offset.

13. **A name mentioned is not a name present** — For "was X told about Y / did anyone walk X through Z", first establish WHO WAS IN THE ROOM: read each transcript's `participants:` frontmatter line, then search fee/price/policy content only within calls where X is a participant. Mid-text name hits in Avanti-internal calls are people being discussed, not attendees; conflating the two flips the answer.

14. **A remembered claim is a hypothesis, not a premise** — never confirm an attribution by pattern-matching a plausible candidate or from model knowledge; a fabricated "yes, that was <repo>" is worse than "not in the corpus". Numbers drift in BOTH magnitude and direction (income vs cost), so quote the transcript's own wording and name the discrepancy explicitly before offering candidates.

15. **Do not route a corpus-recall question through clarify** — when grepping can settle it, decide, give the best determination plus the closest candidates, and invite a one-word correction. A clarify round-trip on a searchable corpus stalls the answer and returns nothing when the user does not pick.

16. **A timed-out search is not a negative result** — `exit_code 124` means the search stopped early, not that the corpus is empty. Never report "I don't have X" on top of a `find` that hit its timeout. The fix is ordering: `mdfind` (indexed, sub-second, whole-home) first, then targeted `find`/`search_files` inside the directories it names. If a broad walk is unavoidable, raise the timeout or prune (`-not -path '*/Library/*'`, `-not -path '*/site-packages/*'`, `-not -path '*/.git/*'`) so it actually finishes.

17. **Search the title, not only the author** — users ask for books by title; files are named after titles. `find -iname '*ouspensky*'` cannot find `In Search of the Miraculous.pdf`. Run the title token as a glob *and* a Spotlight query before claiming a book is absent, and if both come back empty say which scope was searched and that the search completed.
---
name: wiki-auto-ingest
description: "Auto-ingest new transcript files into the Vault_01 wiki: generate briefs, synthesize claims into concept pages, and run maintenance."
---

# Wiki Auto-Ingest

Use this skill whenever the user reports a new transcript or asks to re-run the vault ingest pipeline.

## Trigger phrases
- "new transcript"
- "run the vault pipeline"
- "ingest transcript"
- "add transcript to wiki"
- User drops a transcript path/filename into chat without further instruction

## Invariant rules
- NEVER edit anything in `raw/`; writes stay in `wiki/` or `raw/transcripts/`.
- NEVER edit `wiki/index.md` unless the user explicitly approves index changes.
- Orphan remediation must be link-based only: add inbound cross-links from core concept/index pages to the orphan page. Do not add rows to the index to fix orphans.
- Cap nightly synthesis to 3 transcripts and 6 claims per concept page.
- Idempotent: skip already-briefed and already-synthesized transcripts when possible.
- Log every run.
- ALWAYS run the query->save step after ingestion: query the wiki about the ingested content, render an answer, and offer to save it as a new page.
- Any new concept/question/source/entity pages must include outbound cross-links in a `## Links` section so they do not become orphans.

### Bugs fixed (2026-07-23)
- **synthesize_claims.py speaker regex**: The original regex `r'^[\d:]+ - ([A-Za-z][A-Za-z\s().]+?):'` required a trailing colon on the speaker name, but these transcripts have the format `0:00 - Speaker Name (Title)` with content on the next indented line. Fixed to `r'^(\d+:\d+) - (.+)$'` with proper colon-splitting.
- **Argument parsing**: `synthesize_claims.py` used raw `sys.argv[1]` as target, so `--limit 3` was parsed as the transcript stem. Replaced with `argparse` for `--target` and `--limit`.
- **Empty state state file**: `splitlines()` on empty string returns `[]`, causing `IndexError`. Added guard.

### Bugs fixed (2026-07-29)
- **State file at queue end**: When `.last-synthesized.txt` contains the alphabetically-last transcript in the queue, `queue[idx+1:]` returns empty list → `processed: 0`. Fix: clear state file before first run or set state to a value not in queue. Or better: fix `run()` to not skip past the last item — only skip if `state in queue and idx < len(queue)-1`.

### Bugs fixed (2026-08-03)
- **State as alphabetical cursor skipped new briefs**: A single-stem cursor meant any new brief that sorted *before* the last processed stem was never selected (`remaining` after cursor was empty even when new work existed). `synthesize_claims.py` now treats `wiki/.last-synthesized.txt` as a **full processed-set** (one stem per line). Default mode processes stems not in the set (capped by `--limit`). Explicit `--target` always runs that stem. After migration, seed the file with all currently synthesizable stems so prior work is not re-appended.

## Steps
Run these exact commands from `$VAULT_ROOT` and return a structured summary:

1. `python3 scripts/wiki_maintenance.py`
2. `python3 scripts/transcript_brief.py`
3. `python3 scripts/synthesize_claims.py --limit 3` or `--target <stem>`
4. `python3 scripts/wiki_query.py "<relevant query based on transcript themes>"`
   - Render the answer
   - Offer to save the answer as a new wiki page with `python3 scripts/wiki_query.py --save`

## Output format
After running, report:
- `orphan_count`, `duplicate_count`, `briefs_generated`
- transcripts synthesized and concept pages updated
- query result summary
- state file: `wiki/.last-synthesized.txt`
- append a `synthesis-log.md` line if not already present

## When user provides a specific transcript path
Use `python3 scripts/synthesize_claims.py --target <name>` with the appropriate stem value, then run wiki_query.py with a theme-based query.

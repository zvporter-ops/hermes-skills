---
name: wiki-maintenance-tools
description: "Debug and fix the Vault_01 wiki scripts (wiki_maintenance.py, transcript_brief.py, synthesize_claims.py, wiki_query.py) and capture known issues and workarounds."
---

# Wiki Maintenance Tools

Use this skill when troubleshooting the Vault_01 wiki pipeline scripts.

## Known Issues and Workarounds

### wiki_query.py --save flag broken (2026-07-30)
- **Symptom**: `python3 scripts/wiki_query.py --save "text"` fails to save.
- **Root cause**: Line 149 checks `if question == "--save"` (exact match), but all args are joined into one string so `"--save foo"` never equals `"--save"`.
- **Workaround**: Run query to render, then `write_file` the output manually.
- **Reference**: `references/wiki-query-save-bug.md`

### synthesize_claims.py bugs (2026-07-23)
- **Speaker regex**: Original regex required trailing colon on speaker names; transcripts use `0:00 - Speaker Name (Title)` format.
- **Argument parsing**: Raw `sys.argv[1]` as target — fixed with argparse.
- **Empty state file**: `splitlines()` on empty string returns `[]` → IndexError.

### synthesize_claims.py claims extraction is broken (2026-08-07)
- **Symptom**: `claims` field in synthesis results contains either (a) the entire raw transcript as one giant string, or (b) 3–5 trivial random quotes from the transcript.
- **Evidence from 2026-08-07**:
  - Call 9 run: `claims` = one entry of ~28K chars containing the FULL raw transcript text (not extracted claims/insights).
  - Somatic call run: `claims` = 3 trivial quotes ("I know how to do this inherently", "Beautiful. I'll take a break too.", "I'll be doing... Oh, there you go!").
- **Root cause**: The claim extraction logic in `synthesize_claims.py` does not parse transcript into actionable claims. It either dumps raw text or pulls random dialogue lines. The 2026-07-23 speaker regex fix resolved *parsing* but did not fix *extraction semantics*.
- **Impact**: ALL concept pages updated by `synthesize_claims.py` contain low-quality claim dumps. Future sessions that `skill_view wiki-maintenance-tools` should flag this before running the pipeline.
- **Workaround**: Use `--target` on specific transcripts and manually review the resulting concept page diffs. Prefer direct wiki_query-based extraction for insight capture.
- **Fix needed**: Rewrite the claim extraction function to (a) identify assertive/informative statements vs conversational filler, (b) filter by framework mentions and insight density, (c) de-duplicate claims across transcripts.
### synthesize_claims.py state file at queue end (2026-07-29)
- When last state item is alphabetically last in queue, `queue[idx+1:]` returns empty → `processed: 0`.
- Fix: only skip if `state in queue and idx < len(queue)-1`.

### processed: 0 with briefs in directory (2026-08-05)
- **Symptom**: `synthesize_claims.py` returns `processed: 0, remaining: 0` but `raw/transcripts/brief - *.md` has files not in `.last-synthesized.txt`.
- **Root cause**: Some briefs are auto-generated from `.md` source files (not `.txt` transcripts). The pipeline requires a `.txt` match — absent, the brief is silently skipped.
- **Diagnosis**: Check if every brief stem is already in `.last-synthesized.txt`. If yes, pipeline is caught up. If any stems are NOT in the state file, they are md-derivatives needing manual handling.

### Idle state: verifying pipeline is caught up (2026-08-05)
`processed: 0` is the **expected normal case** on runs with no new transcripts.
Diagnosis checklist:

1. `cat wiki/.last-synthesized.txt | wc -l` — count state lines (N)
2. `ls raw/transcripts/brief\ -\ *.md | wc -l` — count briefs (B)
3. `ls raw/transcripts/*.txt 2>/dev/null | wc -l` — count .txt transcripts (T)
4. If N ≥ min(B, T), pipeline is caught up. Extra briefs without .txt are md-derivatives.
5. If N < min(B, T), gap means either missing .txt files or naming mismatch (the script tries 3 variants: exact, `:`→`_`, ` `→`_`).

**Critical invariant**: `synthesize_claims.py` requires a matching `.txt` transcript in `raw/transcripts/`. Briefs generated from `.md` files have no `.txt` source and are silently skipped — they never enter the synthesis queue.

### False alarm: underscore variants in state file (2026-08-05)
- **Symptom**: `processed: 0` but `ls raw/transcripts/brief\ -\ *.md | wc -l` shows 35 briefs while state file has ~21 entries.
- **Root cause**: Briefs exist in multiple naming variants — colon-separated (`4:11:26`) and underscore (`4_11_26`). The colon variants have matching `.txt` sources; underscore variants are auto-generated from `.md` files with no `.txt`. Both get synthesized into the same concept pages.
- **Diagnosis**: Use the `references/stem-variant-queue-end.md` reference in `vault-maintenance-backfill` skill for the full diagnostic script. Quick check: if every brief stem that has a matching `.txt` file is already in `.last-synthesized.txt`, the pipeline IS caught up regardless of how many brief files sit on disk.
- **Resolution**: None needed. Do NOT run with `--limit` to "catch up" — there's nothing to catch up on.

### Queue diagnostic (2026-08-07)
When `processed: 0` needs deeper investigation, run `python3 scripts/debug_queue.py`.
This script lists each brief, whether it has a matching raw `.txt`, and whether it's in the state file.
See `references/queue-diagnostic.md` for the full diagnostic procedure.

### Duplicate log entries (2026-08-07)
`wiki/synthesis-log.md` can accumulate duplicate entries from the same cron run
(e.g., two identical "cron-run-auto-ingest" idle lines in one run).
This happens when `log_synthesis()` is called twice with identical content.
**Fix**: deduplicate log entries by checking if the last N lines already match before appending.

## External Research Integration Discipline

When external research is added to concept pages, **adding `external_sources:` frontmatter alone is NOT sufficient**.

### The 3-Step Pattern

1. **Create source page** in `wiki/sources/<slug>.md` with `[type: source]` frontmatter, date, tags, and summary
2. **Add frontmatter reference** — patch concept page with `external_sources:` key pointing to source page
3. **Write integration section** — add `## External Research Integration` to concept body with:
   - Specific claims from the source
   - How it validates, refines, or contradicts the concept
   - Clinical/operational implications
   - At least 3-5 bullet points of substantive content

### Pitfalls

- **Frontmatter-only syndrome:** Adding `external_sources:` in YAML but never writing the section text. This was the #1 failure mode in the 2026-08-06 external research sweep.
- **Citation stuffing:** One-liner "See [[Source]]" without synthesis.
- **Ignoring contradictions:** If external research contradicts the concept, note it explicitly.
- **Session death gap:** If a session dies mid-task, next agent should grep `wiki/concepts/` for files with `external_sources:` but no `External Research Integration` section and finish them.

### Verification Checklist

For each concept page with external research:
- [ ] Source page exists in `wiki/sources/`
- [ ] Concept frontmatter has `external_sources:` key
- [ ] Concept body has `## External Research Integration` section
- [ ] Section contains 3+ bullet points of substantive synthesis

## Script Inventory
| Script | Purpose | Known Issues |
|--------|---------|-------------|
| `wiki_maintenance.py` | Scan wiki, report orphans/duplicates/briefs | Orphan scan excludes `sources/`, `consumed/`, `_meta/` pages and `summary-of-what-shifted-*` auto-pages by directory/prefix, so a healthy live count is ~50 (was 560 with material files counted). Everything it still reports is a real index gap — the backfill pass should index those, not suppress them. When scripting checks that locate a page by stem, resolve to full paths first: stems collide across directories (e.g. a call page exists at wiki root AND in `sources/`), so substring matching misattributes. |
| `rebuild_index.py` | Regenerate `wiki/index.md` from disk; idempotent (rerun + diff proves it) | Manual index.md row-patching is the drift source — regenerate instead of hand-patching. Root-level files (index.md, log.md, log_clean.md, SCHEMA.md, _master-index.md, _vibe-regression.md) are emitted in an explicit "Control & system files" section so disk-count ↔ catalog-count reconcile exactly. |
| `synthesize_claims.py` | Process briefs into concept pages | Bugs fixed 7/23, 7/29 |
| `wiki_query.py` | Query wiki, render answers | --save broken |

## Consolidation & Archive Scripts
| Script | Purpose | Known Issues |
|--------|---------|-------------|
| `consolidate_wiki_mappings.py` | Merge all wiki mapping reports into a single prioritized action list. Handles section-naming inconsistencies between mapper variants. | None known |

## Vault Backfill Pass (7-Step Procedure)

Use this procedure for the scheduled hourly backfill pass. Run in order; skip steps where directories don't exist.

### Step 1: Read both wiki/index.md files
- `~/Documents/AI_Dev/Vault_01/wiki/index.md` (primary — 3× more pages)
- `~/Vault_01/wiki/index.md` (stale/partial mirror)
- Compare `Last updated` timestamps and `Total pages` counts to establish which copy is current.

### Step 2: Scan wiki/concepts/ for pages without `[[wiki/concepts]]` references
- Read first 5K chars of each .md in `wiki/concepts/`.
- Check for regex match `r'\[\[wiki/concepts'`.
- **Finding**: All concepts lack explicit `[[wiki/concepts]]` refs — this is the established convention, not a bug. No action needed.
- Also check for duplicate stems (case-insensitive) — duplicates would indicate the same page with different capitalization.

### Step 3: Scan wiki/sources/ for missing frontmatter
- For each .md file, check if first non-empty line is `---`.
- Report count missing frontmatter.

### Step 4: Scan wiki/entities/ for missing frontmatter
- Same check as Step 3 but for `wiki/entities/`.

### Step 5: Identify orphaned pages (no incoming wiki links)
- Parse index.md to get all `[[wiki links]]`.
- Find wiki root .md files not in index.
- For each candidate, scan ALL vault .md files for incoming `[[links]]` pointing to it.

### Step 6: If any pages are orphaned, add back-links
- Only add links for genuine content pages that should be discoverable.
- Do NOT add links to ephemeral summaries or auto-generated reports.

### Step 7: Report changes
- Only report if actual files were modified.
- If no changes needed, report findings as "all checks pass."

## Pitfalls

### Single-vault environment (single source of truth)
There is ONE vault: `~/Documents/AI_Dev/Vault_01/wiki` — case-sensitive path (`AI_Dev`). The old second copy at `~/Vault_01/` was DELETED after strays were merged into the canonical root: a missing `~/Vault_01` is proof the path is WRONG, never a reason to recreate or "compare copies". Skip any older procedure step that says to read/index both index.md files — that dual-copy check predates the deletion and always wastes a call now.

### Transcript naming mismatch
wiki/transcripts/ uses date-formatted filenames (`4:11:26.md`, `5:2:2026.md`) while wiki/index.md references use human-readable titles (`[[4-11-26]]`, `[[May 2, 2026 — Practice Session]]`). This causes false-positive "orphaned transcript" results — the content exists and is indexed, just under different naming. When reporting orphans, filter out transcript files that are linked from index under a different name.

### Summary files are ephemeral
22 of 23 orphaned root pages are nightly ingest summaries (`summary-of-what-shifted-during-this-nightly-ingest-run-*.md`). These are traceability artifacts, not content. They are intentionally not linked from index. Do not attempt to "fix" them.

## Vault Health Audit (read-only pass before moving or rewriting anything)

Run measurements FIRST and quote counts — "looks messy" is not an audit, and per-file patching without a census rebuilds drift as fast as it fixes it.
1. **Layer census:** `find wiki -name '*.md' -not -path '*log*' -not -path '*_meta*' | awk -F/ '{print $2}' | sort | uniq -c` — files per layer; watch for strays piling up at wiki ROOT (digests, one-shot reports, orphan concept pages mixed in with system files like index.md/SCHEMA.md that DO belong there).
2. **Schema conformance:** count pages missing frontmatter (`head -1` check for `---`) and missing `sources:` (`grep -L 'sources:' *.md`). A page with no `sources:` field cannot be spot-checked — treat as a drift risk, not just untidiness (invented-content incidents come from exactly this class).
3. **Catalog health:** compare `index.md` row count to on-disk page count. A mostly-stale index makes the "Read index first" rule FAIL SILENTLY — an agent that obeys it perfectly still misses the unindexed majority. Regenerate the index before any manual moves.
4. **Verify path-contracts:** grep the cron/pipeline scripts (`~/.hermes/scripts/**`, `cron/jobs.json`) for the wiki paths they READ/WRITE before proposing any file moves — script write-targets are load-bearing contracts. Fix the PRODUCER before cleaning a layer (script writing digests to root, journaling run-summaries into log.md, emitting pages without frontmatter), otherwise manual cleanup re-dirties within a nightly cycle.
5. **One backlog:** fold new fix-candidates (duplicates, thin pages, orphans) into the existing candidate list rather than starting a parallel list; stale candidate files must be regenerated, not trusted.

## Ad-hoc verification pass (after bulk reorg/repair runs)

After any reorg pass (file moves, index rebuild, script fix), run one verification pass BEFORE calling the job done, and report its status as "ad-hoc verification PASS", never "suite green" — no canonical test suite exists for this vault.

1. **Debug the checker before trusting its failures.** A fresh verifier's own matching logic (path delimiters, backtick wrapping, `find -not -path` exclusions) fails more often than the data does. Spot-check 2-3 of its "missing/FAIL" entries against ground truth on disk; fix the checker before fixing data. Real failure mode: a coverage checker reported 388/1054 "uncatalogued" pages when only 6 were truly missing — the pattern locating paths in index.md was wrong.
2. **Count control-plane files explicitly**, never fuzz the coverage number. Either give root-level system files their own index section (self-listing `index.md` included so counts reconcile to zero) or exclude them identically from BOTH sides of any disk↔catalog comparison with the same `find -not -path` terms. Demand an exact 100% match.
3. **Producer fixes need two checks:** (a) sandboxed behavior — copy the script into the scratch dir, feed synthetic input, assert output shape (never test rotation/truncation on the real `wiki/log.md`); (b) wiring — grep the module body for a call site of the fixed function. A correct function that nothing calls fixed nothing.
4. **Idempotency test:** run any generator twice and diff outputs; byte-drift means it cannot be trusted as a rebuild tool.
5. Write throwaway verifier scripts into the temp/scratch dir and delete them after the run; the findings file is the durable artifact, the checker script is not.

## Diagram deliverable format (Mermaid)
- Node labels: plain words only. `<br/>` tags and characters like `%`, `→`, `@`, `/` inside labels crash the renderer and arrive to the user as a broken-image placeholder — the user SEES the failure and has to ask for a re-emit.
- One arrow per statement; chained-arrow label syntax (`A -.->|x| B <--> C`) is invalid, not just ugly.
- Diagrams that double as knowledge context: dotted edges for inferred/unverified seams + a legend marking verified vs inferred. Never draw an inference as a solid verified edge — mark it and say "confirm with the domain owner before the engine treats it as doctrine."
- If a diagram must be re-emitted after a truncation, re-emit the WHOLE valid diagram (continuation prose without the picture is useless to the user).

## Wiki Mapping Analysis (Transcript → Wiki Cross-Reference)

Use this procedure when asked to produce a wiki mapping report for a transcript.
**Format note:** a mapping report has four sections — new concepts, page updates, practice summaries, and
unresolved seams. Keep it to that; a fifth section is usually a summary of the summary.

### Inputs
- Transcript file path (may be in `raw/transcripts/`, `reports/batch-analysis/`, or elsewhere)
- Output file path for the mapping report
- Optional: pre-existing extraction JSON (`reports/extraction-<stem>.json`)

### Procedure

1. **Locate transcript and extraction**
   - Search for the transcript by stem variants: exact name, `:` → `_`, spaces → underscores.
   - **Fallback:** If `search_files` times out or returns empty on a broad search, use `terminal` with `find <path> -name "<pattern>"` instead. `search_files` can hang on large vaults or colon-heavy patterns; `find` is deterministic and immediate.
   - **Tool tip:** When using `search_files` to find files by glob pattern (e.g., `*.txt`, `*mbl*.md`), pass `target='files'`. Without `target='files'`, the tool parses the pattern as regex and fails on bare globs like `*.txt` with a regex parse error.
   - Read the raw transcript first. If an extraction JSON exists, read it for topic clusters, practices, and speaker dynamics.
   - If the transcript is very long, read it in full before cross-referencing.

2. **Inspect existing wiki structure**
   - Read `wiki/index.md` to see all existing pages by category.
   - Read relevant concept pages that the transcript references or that cover the same topics.
   - Note which pages already cite similar sources and which are stubs.

3. **Produce the mapping report**
   Write the report to the specified output path with these sections:
   - **Executive Summary** — 1-2 sentences on what this call represents in the corpus.
   - **New Wiki Pages Needed** — each entry needs:
     - Type, tags, sources, frontmatter draft
     - Content outline with 4-8 specific items
   - **Existing Pages That Need Updates** — for each page:
     - Existing content summary
     - Specific updates needed (bullet list)
   - **Missing Citations** — table of existing pages that discuss this call's content but don't yet list the transcript as a source.
   - **Practice Summaries** — for each distinct practice discussed:
     - Summary of the practice
     - Wiki integration path (new page vs. add to existing)
   - **Source Page Update** — instructions for updating the transcript's wiki page.
   - **Cross-Reference Map** — table: Extraction Concept → Wiki Status → Action.

4. **Quality checks**
   - Ensure every new-concept name matches the transcript's actual wording.
   - Verify existing page names against `wiki/index.md` before claiming something is "NOT IN WIKI".
   - Do not invent content that isn't grounded in the transcript; mark speculative expansions as such.
   - Keep the report concise but complete — this is a working document for the next wiki-ingest pass, not a transcript summary.

### Output format
- Markdown file with the sections above.
- Frontmatter-style headers for new pages should use Obsidian-friendly YAML.
- Tables for Missing Citations and Cross-Reference Map.

### Truncation handling
Wiki mapping reports can exceed the model's single-pass output limit. If the report is long:
- **Prefer `write_file` directly** rather than emitting the full body inline. This avoids truncation entirely.
- **Default to `write_file` first** for any wiki mapping report longer than ~100 lines. Do not emit the full report inline as a "preview" and then write it — that doubles the output cost and risks truncation before the file is saved.
- If you must emit inline and get truncated, **continue from the exact truncation point** on the next turn; do not restart, repeat prior text, or re-emit completed sections. The user wants the unfinished remainder only.
- Keep each major section tight. Bullets over paragraphs. Omit redundancy.

### Section naming convention
Use these exact section headers for consistency across wiki mapping reports:
- `## 1. Executive Summary`
- `## 2. NEW_CONCEPTS` (subsections: `### 2.N <Concept Name>`)
- `## 3. UPDATE_CONCEPTS` (subsections: `### 3.N <Page Name>`)
- `## 4. MISSING_CITATIONS` (table format)
- `## 5. PRACTICE_SUMMARIES` (subsections: `### 5.N <Practice Name>`)
- `## 6. CROSS_REFERENCES` (source files, wiki pages, related entities)
- `## 7. ACTION ITEMS FROM TRANSCRIPT` (if any explicit action items exist)

Each NEW_CONCEPT and UPDATE_CONCEPT entry should include:
- Type, tags, sources, frontmatter draft in YAML code block
- Content outline with 4-8 specific bullet items

Each PRACTICE_SUMMARY entry should include:
- **Practice:** one-line label
- **Summary:** 2-4 sentence description with direct quote if available
- **Wiki integration note:** specific page path and action

### Section naming inconsistency (historical)
Earlier wiki mappers used slightly different heading names for the same sections:
- `NEW_CONCEPTS` vs `New Wiki Pages Needed`
- `UPDATE_CONCEPTS` vs `Existing Pages That Need Updates`
- `PRACTICE_SUMMARIES` vs `Practice Summaries`
When consolidating reports or writing scripts to parse wiki mapping files, check BOTH naming variants. The consolidation script (`scripts/consolidate_wiki_mappings.py`) handles this automatically.

### Section name adaptation
If the user explicitly requests a custom section list (e.g., "1. NEW_CONCEPTS, 2. UPDATE_CONCEPTS, 3. MISSING_CITATIONS, 4. PRACTICE_SUMMARIES"), follow the user's list verbatim. The default 1-7 scheme is the canonical structure, but user-specified names and order take precedence. Preserve exact names and numbering the user requests.

### Archive pattern for batch pipeline outputs
When completing a multi-transcript analysis pipeline (Stage 1 extraction → Stage 2 latent/wiki mapping → Stage 3 synthesis), archive the batch outputs before cleaning the working directory:

1. Create `reports/archive/<YYYY-MM-DD>/` directory
2. Copy `batch-analysis/`, `stage3/`, `wiki-action-list.md`, and all `extraction-*.json` files into it
3. Verify archive integrity (file counts match, sizes match)
4. Working directory stays clean for the next run

This pattern was used on an 18-transcript corpus that produced 39 artifacts.
After PRACTICE_SUMMARIES, consider adding a short `## CITATION_PRIORITY` section listing the highest-impact existing pages to update first, ordered by content density and existing wiki structure. This gives the next ingest pass a clear action order and reduces redundant decision-making.

### Missing-citation sweep
When producing a wiki mapping report, grep the existing concept pages for the transcript stem (e.g., `2026-08-05-call-9`) before finalizing MISSING_CITATIONS. Concept pages often contain relevant content without listing the transcript as a source. Target high-traffic concept pages first.

### Truncation recovery pattern
If an inline wiki mapping report gets truncated mid-output:
1. Do NOT restart or re-emit completed sections.
2. Switch to `write_file` with the full final content.
3. If the user asks for a continuation, provide only the unfinished remainder.
This pattern avoids doubled output cost and ensures the file is saved exactly once.

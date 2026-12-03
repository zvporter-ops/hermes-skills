---
name: source-synthesis
description: >
  Build outlines from accumulated sources. Analyze first.
allowed-tools: Read Write Edit Glob Grep Terminal
---

# Source Synthesis: Outline from Accumulated Materials

You take accumulated raw source materials (transcripts, wiki pages, briefs, existing
outlines, analysis files) and synthesize them into a comprehensive, evidence-mapped
structural plan — usually a book outline, but applicable to any project requiring
structural planning from accumulated source material.

## Standing Preference (User Directive)

**Analyze everything first, then ask questions.** The user has explicitly requested:
"do a lot of analysis then ask me questions." Never ask clarifying questions before
completing the analysis phase. Deliver the full outline/draft first, then present
targeted questions at the end for user decisions.

## Detail Level — User-Driven

**Default = moderate detail.** When the user says "extreme detail," "way more detail,"
"massive expansion," or any equivalent — expand every chapter/section from 1-line bullets
to deep tactical breakdown:

- **Each framework** gets: what it is, how it works, example, when to use, when NOT to use, risk
- **Each archetype/hunter/style** gets: strengths, weaknesses, how it developed, signature tactics
- **Each stage** gets: healed form, shadow form, what heals it, who's stuck here, developmental mapping
- **Each tactic** gets: mechanism, concrete example, decision criteria, ethical test

The ghostwriter should be able to write each chapter from the outline alone.

## Acquiring the Source Text (before any synthesis)

Synthesis is only as good as the text underneath it. When a source is a book the user does not
own, work the acquisition ladder before writing a word of the outline: Internet Archive (browse
session vs print-disabled-only — a search hit is not access), the user's library ebook via
Libby/OverDrive, purchase or the user's own scan, and only then a Google Books snippet harvest.
Full mechanics, the lending-config fields to check, the reader text-channel extraction pattern,
and the labeling rules for a partial read are in
`references/book-text-acquisition.md`.

**Rule:** the sourcing note must name what was attempted and the specific reason it failed, what
the document is actually built from (primary vs secondary, graded), the confidence ceiling of that
layer, and the concrete step that would upgrade it to a full read. A document that reads as
authoritative while resting on snippets or reviews is the failure this rule exists to prevent.

## Scope Filtering (BEFORE synthesis)

**User-directed scope overrides "include everything."** Before building any outline:

1. Check for explicit user exclusions. If the user names frameworks, concepts, or
   models to exclude (e.g., "POLAR and 12 Approaches are not in this book"), remove
   them from the outline regardless of wiki coverage.
2. Check for user clarifications about model hierarchy (what is nested in what, what
   is excluded entirely, what is supplementary). Apply these hierarchy decisions before
   structuring — they change which sections exist and how they relate.
3. Scope decisions are final for that outline unless the user revisits them.

**Pitfall:** The skill's default is to include all verified material. This is WRONG when
the user has a scoped deliverable. User exclusions always override completeness.

**Pitfall — Never assume fixed counts for archetypes, styles, or types.** When the user
says "there might be infinite" or corrects a numbered list (e.g., "there are more than 7
kinds"), update the outline to reflect open-ended categorization. The "N items" are just
the ones encountered so far. The system may have infinite variants. Never box the model
into a fixed taxonomy unless the user explicitly says the count is final.

## Dual-Outline Pattern

When the user asks for outline work on a knowledge-base book (especially Shadow Hunter
material), produce TWO outlines:

1. **Comprehensive textbook** — includes everything. Systematic, rigorous, framework-deep.
   The practitioner's field manual. Organized by learning progression.
2. **Conversion-focused book** — structured around the Lisec formula (method only,
   never his name or framework trade names). Tight, fast, teaches enough to prove the
   system works, then converts to the brand ecosystem. Every chapter drives toward
   a clear next step (Academy, certification, coaching, seminars).

Both outlines use the same source material but serve different reader journeys.
The conversion outline is a lead generator; the comprehensive outline is a reference.

## Workflow

### Phase 1: Find the Baseline

1. Search for existing outlines, plans, or structural documents:
   ```bash
   find <base_path> -name "*outline*" -o -name "*plan*" -o -name "*book*" | grep -v node_modules
   find <base_path> -iname "*shadow*" -type f
   ```
2. Read each candidate file. Confirm it targets the right project — the user's
   first project name may be internal code; verify against context clues.
3. Note the **date range** the existing work covers. This is critical: it tells you
   what's been added since the baseline was written.
4. If no baseline exists or it targets the wrong project, note that explicitly and
   proceed to inventory.

### Phase 2: Full Source Inventory

**Never skip this step.** The user has said "be very thorough" and "we may need to
start from scratch" — partial inventory produces partial outlines.

1. Inventory across ALL vault layers:
   - `raw/transcripts/` — raw call transcripts
   - `raw/shadow-hunting/` or group-specific subdirectories — briefs, analyses
   - `wiki/concepts/` — structured wiki pages
   - `wiki/notes/`, `wiki/entities/` — supporting content
   - Any group-specific raw paths (use `SCHEMA.md` or persona configs to locate)

2. Build a **chronological catalog** with dates:
   ```python
   import os, glob
   # Scan all relevant directories
   # Extract dates from filenames or frontmatter
   # Sort chronologically
   # Note gaps in coverage
   ```

3. Report the material base: total documents, character count, date range, coverage gaps.

### Phase 3: Read and Analyze by Source Class

Read materials in this order (lowest signal first to highest signal):

1. **Briefs** — distilled call summaries, fastest to read, gives overview
2. **Wiki concept pages** — structured knowledge, captures developed concepts
3. **Raw transcripts** — deep material, read selectively (first 100 lines per file
   for context, then key sections)
4. **Analysis/comparison files** — user-created synthesis documents

For each source, extract:
- New concepts/frameworks introduced since the baseline
- Revised terminology or model updates
- Practical examples/case studies
- Teaching/insight depth (which sessions have the richest material)

### Phase 4: Synthesize into Outline

1. **Apply scope filters first** (Phase 0): remove any frameworks/models the user
   has excluded, regardless of wiki coverage.
2. Map the remaining material into the existing structure OR build a new structure if
   the material warrants it. Re-number chapters after exclusions.
3. **Every chapter/section must be evidence-mapped** — note which source documents
   support each section. Quote sources by filename.
4. Include a **sourcing note** at the top listing every document used, with paths, and grading
   each source: **primary** (read from disk or page-level, with page/line references) or
   **secondary** (public material only — author articles, decks, interviews, reviews). Name every
   source that could not be obtained, why, and the concrete upgrade path (scan the user's own
   copy, buy the ebook, enrol in an access programme). A note implying access the run did not
   have is worse than no note — the next session builds on it and repeats the same dead end.
5. Structure should have clear moves/phases (e.g., Feel → Reveal → Demonstrate → Plant the Flag).
6. Total material volume should be stated transparently.
7. **Detail expansion:** If user wants extreme detail, parallel-patch each major chapter
   that needs depth. Batch 4–6 chapter patches in a single call — each chapter is
   independent, so they expand concurrently rather than sequentially.

### Phase 5: Ask Targeted Questions

Present questions organized by category:
- Title & positioning
- Scope (esotericism ceiling, real cases, theoretical depth)
- Structure (chapter count, compression vs. expansion)
- Authorship and tone

Questions should be specific and decision-ready, not vague. Include 4-7 high-leverage
questions, not a laundry list.

## Files

- `references/book-text-acquisition.md` — how to obtain full text of a book the user doesn't own:
  Internet Archive lending-config checks, browse-session text extraction, Libby/OverDrive, purchase,
  and the Google Books snippet-harvest fallback with its labeling rules.

## Pitfalls

- **Don't start from scratch without checking**: Always search for existing outlines
  first, even if the user says "start from scratch." You may find a baseline you can
  extend.
- **Date range matters**: The critical question is "what has the material base grown
  into since the baseline was written?" Always note this explicitly.
- **Don't ask questions before analyzing**: The user wants analysis first. Present the
  outline, then ask questions. Questions come at the END.
- **Don't rely on file names alone**: Users may name files differently across projects.
  Read the actual content to confirm what a file covers.
- **Report material volume**: Always state how much material you analyzed (documents,
  characters, transcripts). The user values transparency about scope.
- **Map evidence to every claim**: The outline is not a creative exercise — it's
  evidence-based. Every section should cite which source(s) support it.
- **Never call a source "read" without the access check**: a library item that advertises lending
  can still have zero borrowable copies (print-disabled collections), and a detail page is not
  text. Confirm the item's access fields first; if it can't be obtained, say so in the sourcing
  note rather than paraphrasing reviews as if they were the book.
- **Cross-check a derived process against the source's canonical sequence**: when the outline
  proposes stages, line them up one-to-one against the framework's own sequence. The stage with no
  artifact behind it is the finding — that gap is where the process silently fails, and it is
  worth more than the stages that already match.
- **Don't assume fixed counts for archetypes/styles/types**: When the user corrects a
  numbered list (e.g., "more than 7 kinds"), reflect open-ended categorization. The
  "N items" are just encountered so far; the system may have infinite variants.
- **Don't expand chapters sequentially**: On large files (300+ lines), batch-patch 4–6
  chapters in parallel. Each chapter is independent — sequential patching is the
  bottleneck that wastes turns.
- **Don't produce shallow bullets when user wants detail**: If the user says "way more
detail" or "extreme detail," expand every framework to tactical depth: mechanism,
  example, when to use, when not to use, risk, ethics.

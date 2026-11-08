---
name: knowledge-to-book
description: Turn a personal library into an application-oriented book.
---

# Knowledge to Book

Transform accumulated reading into a structured, application-oriented book.
Not a reading list — a guide to using what you already know.

## When to Load

- User wants to plan, structure, outline, or write a book
- User references a personal library (PDFs, physical books, transcripts)
- User mentions ghostwriter/author methodology material (Lisec-style vaults, transcript collections, writing guides)
- User asks about book arc, spine, or chapter structure
- User mentions "reading list" but the goal is actually application/navigation

## Core Stance

Default book shape is **application over accumulation**:
- Bad spine: "50 books you should read"
- Good spine: "how to use what you've read to navigate [domain]"

**Form mirrors the teaching.** If the user's profile/strategy is 2/4 Projector, the book should respond, not compile. If the user is a Generator, accumulation might be the honest spine — ask first.

## Extraction Protocol

### Step 1: Library Scan

Scan the user's PDF/library inventory. Identify:
- Physical books (hand-picked, higher-signal than PDFs)
- Digital library (categorized PDFs)
- Any ghostwriter/author methodology material in the vault

### Step 2: Method Extraction (if author methodology material exists)

If the user has ghostwriter/author methodology material (vaults, transcripts, writing guides):
1. Read the persona/methodology document first
2. Extract the production pipeline (e.g., Brain Dump → Restructure → Refine)
3. Extract anti-traps (e.g., "transcript janitorial services")
4. Extract golden-question tests (e.g., "how would I explain this to someone else without talking to the author?")
5. Extract launch/market-fit principles if present (Offer-Market-Copy-Fit, Plan Zero, etc.)
6. Adapt the pipeline to the user's actual constraints (recording setup, transcription tool, energy type)

### Step 3: IP/Caveat Assessment

**Default stance on extracted third-party material:**
- Use the **method**, not the prose
- Do not lift verbatim examples or framework trade names
- Describe principles in the book's own voice

**User override:** if the user explicitly says the material may be used directly (quotes, examples, frameworks), record their discretion in the book plan and proceed. Their call supersedes the default.

### Step 4: Arc Design

Draft the book arc. Default structure:
- **Part 1 — Foundations**: strategy, profiles, authorities, foundational practices
- **Part 2 — The Navigation**: one chapter per real-world challenge the author/reader faces; each = how to use the reading to handle it; cites master-lens physical books + digital evidence; closes with practice + authority-sidebar
- **Part 3 — Integration**: rest as OS, reprogramming, passing the torch

**The 50-book list demotes to a reference appendix** unless the user explicitly wants a list spine.

### Step 5: Physical Book Selection

Physical books are higher-signal than PDFs. Select master lenses first:
- Each physical book = one navigation chapter in Part 2
- Remainder = 50-book reference appendix
- Verify each entry via web search before logging (title, author, year, core relevance)

## Anti-Traps

### Transcript Janitorial Services

When the user records audio and transcribes it:
- **Trap:** cleaning up the um's and ah's, calling it a chapter
- **Test (Lisec golden question):** "How would I explain this to someone else so they understand without talking to the author?"
- **Fix:** every recorded chapter must pass through the edit pass that asks this question

### Reading Level Drift

- **Trap:** academic voice, jargon, impenetrable prose
- **Hard constraint:** fifth-grade reading level for all prose (per Lisec)
- **Test:** "can a ten-year-old understand and take action on this?"
- **Legacy test:** "can the reader explain it to someone else who explains it to someone else?"

### Accumulation Bias

- **Trap:** the book becomes a list because the author has a list
- **Corrective:** every chapter must answer "so what — what do I do with this?"
- **Spine check:** if removing a chapter doesn't collapse the argument, it's list filler

## Context-Length Discipline

Long structured deliverables (30-day calendars, book arcs, multi-section plans) are the #1 cause of truncation.

**Rule:** split long structured content into small, named writes:
1. Write the decision/structure first (this message)
2. Patch the plan doc in follow-up calls
3. Never attempt a full 5-section rewrite in one response

If a response is approaching the output limit, stop mid-structure and say: "I'll write this as [N] patches — here's patch 1 of [N]."

## Output Contract

- Long-form content: write to the plan doc via `patch`, do not dump into the reply
- Confirm with path + fact_store id, not with the full content
- One structural decision per message when the structure is new

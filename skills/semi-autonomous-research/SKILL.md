---
name: semi-autonomous-research
created: 2026-08-08
description: "Research from saved content. Extract, run, track state."
tags: [automation, research, cron, topic-extraction, state-tracking]
---

# Semi-Autonomous Research Runner

Build and maintain automated research systems that extract topics from saved content sources (reel summaries, RSS feeds, wiki pages), route them through a research pipeline (typically Pattern 1 iterative retrieval), save structured results to a knowledge base, and track which topics have been researched to avoid duplication.

## Trigger conditions

Use when:
- The user wants automated/recurring research on topics drawn from their content library (Instagram reels, RSS, saved pages, wiki)
- Building a system that periodically researches topics without manual triggering
- Setting up cron-scheduled research with state tracking

## Architecture

The system consists of 4 layers:

1. **Topic Extractor** — parses saved content sources and converts them into researchable topics
2. **Research Runner** — routes each topic through the research pipeline (e.g., Pattern 1 orchestrator)
3. **State Tracker** — persistent JSON file tracking completed topics and run history
4. **Cron Scheduler** — recurring job that runs the research runner on a schedule

## Implementation Steps

### Step 1: Create the topic extractor

Read content sources (wiki concept pages, RSS feeds, JSON files) and extract summary-level topics. Common source patterns:

- **Wiki concept pages** — find `## From saved reels` sections, parse bullet items with summaries
- **RSS feeds** — read `<item>` entries, extract `<title>` and `<description>`
- **JSON archives** — load array of objects, extract text fields

Extract topics as structured data: `{'topic': <text>, 'category': <label>, 'source': <identifier>}`

**Tip**: Filter out low-signal items (conf scores < 0.5, truncated text, empty content) during extraction.

### Step 2: Filter against completed topics

Load the tracking file (`~/.hermes/semi_autonomous_tracking.json`) and remove topics already in `completed_topics`. Only research un-researched topics.

Tracking file format:
```json
{
  "completed_topics": ["topic text 1", "topic text 2"],
  "run_history": [
    {"date": "2026-08-08T09:00:00", "topics_run": 5, "results": [...]}
  ]
}
```

### Step 3: Route through research pipeline

For each topic, call the research pipeline:
```python
result = research_pipeline(topic_text)
# Returns: {answer, limitations, recommendations, confidence}
```

**Best practice**: Suppress stdout from the research runner during headless/cron execution to keep output clean. Use `io.StringIO` + `contextlib.redirect_stdout`.

### Step 4: Save results to knowledge base

Write structured results as wiki source pages (or equivalent):
- Filename: `research-{category-slug}-{topic-slug}.md`
- Format: YAML frontmatter + wiki markdown with Answer/Limitations/Recommendations
- Auto-increment filename if collision (e.g., `research-ai-topic-1.md`, `research-ai-topic-2.md`)

### Step 5: Save results to JSON archive

Write full results to `research_outputs/research_<timestamp>.json` with:
- Run date
- All topic results (including failures)
- Confidence levels and metadata

### Step 6: Update tracking file

Append completed topic to `completed_topics` and add run entry to `run_history`.

### Step 7: Create cron job

Use `cronjob action=create` with:
- Prompt that includes the exact command to run
- `schedule` (e.g., `0 9 * * 0` for weekly Sunday 9 AM)
- `deliver: origin` for notification
- Size per-check drain to match replenishment: a fixed per-run cap (e.g. `--limit 5`) is right only while the queue drains faster than it refills. When topics are created faster than they're researched, give the run the WHOLE queue and raise check cadence (daily → hourly) instead, wrapped in the concurrency guard (see Pitfalls) so ticks serialize

## Unattended-loop consumer test

When the runner is scheduled unattended (cron `no_agent` gate, daemon, any background loop), a `WORK` directive it prints is not work — it only becomes work if a named, running consumer claims it. Choose the consumer first:
- **kanban card + dispatcher:** the gate creates/updates a card assigned to a worker profile; the dispatcher spawns the worker. Verify `dispatcher` is actually running — a ready queue with no dispatcher is the same dead-letter failure.
- **self-contained script:** the scheduled script itself performs the fetch/research/filing each tick and files its own outputs (the pattern every known-working recurring pipeline in this system uses). The gate shape adds value only as state bookkeeping around such a script.
- **neither available:** do not build the loop. Run the research inline in the user's session and file the deliverables; a loop with no consumer is retired with a one-line status, not left silently ticking. Audit by artifacts-on-disk count vs. ticks fired — zero artifacts means the handoff never landed, regardless of `last_status: ok`.

## Manual topic runs (user nominates a topic, outside the cron cycle)

When the user directs research on one specific topic rather than waiting for the scheduled run:

1. **Fire external evidence gathering in parallel with the research-pipeline run** (web_search / source fetches alongside the orchestrator call). The pipeline has NO external retrieval — it answers from Vault context plus model memory only, so its output alone cannot satisfy the verify-external-claims-before-recording rule.
2. **Write a one-shot script that reuses the pipeline's own functions** — `research_topic()` → `save_results_to_vault()` → tracking update — instead of re-implementing a parallel researcher. Copy-pasted research machinery drifts from the cron path and produces pages the audit/dedup steps can't match.
3. **Append the exact topic string to `completed_topics` before completing.** Dedup is exact-text membership; an omitted append (or a reworded string) makes the next cron tick re-research the same topic.
4. **A 'inconclusive / low-confidence' answer is correct behavior, not failure** — it means the Vault lacks coverage and the model is refusing to guess. Remedy: splice a `## External evidence (web-verified)` section into the saved page with the verified incidents/stats and their sources, and mark single-sourced claims. Never file unverified model-memory claims as fact.
5. **Validate `semi_autonomous_tracking.json` round-trips through `json.loads` after any programmatic edit.** The cron runner loads it raw each run; corrupt JSON silently kills the whole research loop, and a success-looking manual run is how that ships.

## Pitfalls

- **Answer truncation in saved pages**: `save_results_to_vault()` writes only the first 1000 chars of the pipeline answer. A page whose Answer section ends mid-sentence is the truncation, not a bad answer — append corrections/extra sections below it rather than trusting the page to carry full depth.
- **Empty transcripts**: Some sources (e.g., Instagram reels) have low-confidence summaries or truncated text. Filter these out during extraction.
- **Queue stagnation / cost runaway**: compare drain rate to refill rate before throttling — a backlog refilled faster than it drains never empties no matter how many topics each tick skips. Raise per-check scope (full queue) and cadence, then throttle cost with a concurrency guard + batch ceiling, not a fixed 5-10 cap.
- **Killed-batch re-research trap**: a run killed mid-batch by a timeout ceiling that saves the tracking file only at batch END loses ALL completion marks, so the next tick silently re-researches the whole queue and the backlog never drains. Persist the tracking file INSIDE the per-topic loop, and wrap the runner script in a `pgrep -f <runner>` skip-if-alive guard so raised cadence serializes instead of stacking. Live-progress oracle = tracking file mtime + completed_topics count growing mid-run (run_history entries land only at batch end, so a flat count over minutes while the pid is alive is normal between-topic time, not a stall).
- **Topic duplication**: Always check the tracking file before running. The same reel summary can appear across multiple category pages.
- **Orchestrator stdout pollution**: The orchestrator prints phase-by-phase progress to stdout. Redirect it during cron runs or the delivery message will be noisy.
- **Missing context sources**: If the reel audit hasn't been completed (reel-*.md files don't exist), topic extraction will find nothing. Check source availability first.
- **Stuck research loop = desynced `**Researched**` marker**: the marker text written into hub pages and the regex that parses it are one machine. If the writer emits template placeholders (placeholder reel links / conf values the parser's optional-groups can't match) or the regex is edited without the writer, every check stays `pending` forever, the same topics re-research each tick, and `completed_topics` never grows. Edit writer and parser in the same change, and verify by counting PARSED records, not marker strings — a "researched" count equal to the whole queue, or zero, is the failure signature, never a healthy state.
- **"Is the funnel working?" is answered from side effects, not schedules**: crontab entries, exit-0 ticks, and yesterday's digest are claims, not evidence. Evidence = the tracking file's mtime, `completed_topics` growth, zero topic overlap with the previous tick, and a shrinking queue. A daily tick that re-researches yesterday's same topics is a broken stage — audit how the count was derived before defending any derived number (unique shortcodes, not file counts; numerator and denominator on the same axis).
- **Duplicate copies of one reel are data, not noise**: sources keep multi-image reels and re-saves, so both `reel-summaries.json` and `reel-cards.json` legitimately hold several entries per shortcode. Dedup by shortcode BEFORE counting, deduping, or batch-picking, and build test fixtures with duplicate keys — a unique-key-only mock mis-indicts correct dedupe logic and mis-validates broken selection.

## Files

- `references/colibri-engine-test.md` — First successful research run output (Colibri engine), demonstrates the full pipeline end-to-end

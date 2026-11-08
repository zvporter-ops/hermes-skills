# Batch Transcription Pipeline

## Context

Captured during 2026-07-23 Instagram Saved Reels Audit. Full pipeline: scrape → transcribe → summarize → wiki.

## System Python on this Mac
- `/usr/bin/python3` (system Python 3.9) has `faster_whisper`, `playwright`, `yt-dlp` installed
- `~/anaconda3/bin/python3` lacks `faster_whisper` AND injects conda init stderr noise
- **Always use `/usr/bin/python3`** for automation scripts

## Whisper model loading
For batch jobs (50+ items), load Whisper model ONCE at module level, not per-call:
```python
from faster_whisper import WhisperModel
model = WhisperModel("medium.en", device="cpu", compute_type="int8")

def transcribe(audio_path):
    segments, _ = model.transcribe(str(audio_path), beam_size=5)
    return ' '.join(s.text for s in segments)
```
Per-call loading adds ~30s overhead. 290 reels = ~145 minutes faster with single load.

## Resume idempotency for long batch jobs
Use three tracking files:
- `done_urls.txt` — one URL per line, appended on success
- `failed_urls.txt` — one URL per line, appended on failure
- Check `transcripts/<shortcode>.txt` existence as additional recovery signal
- On restart: skip URLs in either file; skip if transcript file already exists

## Instagram scraping specifics
- `/saved/reels/` **redirects** to `/saved/` (no content). Always use `/saved/all-posts/`.
- Content loads via scroll exhaustion — collect all unique `/p/` links across scrolls
- Normalize `/p/SHORTCODE/` to `/reel/SHORTCODE/` URLs

## LLM summarization
The local Spark API at `$SPARK_HOST:8002` must be reachable for LLM-based summarization. If unreachable, pipeline falls back to truncated transcript text as summary.

## Pipeline stages & timing

| Stage | Tool | Duration (294 reels) |
|-------|------|---------------------|
| Scrape | Playwright + chromium-profile | 10-15 min |
| Transcribe | yt-dlp + faster_whisper (CPU) | ~3 hours |
| Summarize + Wiki | curl to Spark API | ~20 min |
| Total | — | ~4 hours |

## Scripts in `~/.hermes/scripts/instagram-saved-reels/`
- `scrape-final.py` — Playwright scraper, `/saved/all-posts/` with scroll exhaustion
- `transcribe-batch-v2.py` — Sequential download+transcribe, module-level Whisper model
- `summarize-and-write.py` — Wiki page generation from transcripts
- `re-summarize.py` — LLM re-summarization of placeholder pages

## YouTube channel-wide transcript pull (captions, not whisper)

For "get transcripts for all videos on a channel" — do **not** reach for whisper first. YouTube
videos almost always carry an auto/uploaded caption track, and pulling it is sub-second per video
and higher-quality than audio transcription. Whisper is the fallback only when a video genuinely
has no caption track (probe `--write-subs --list-subs` to see which ids lack one before assuming).

Pipeline (all in **Python**, not bash):

1. **Enumerate first**: `yt-dlp --flat-playlist --print` over the `/videos` tab (or the handle's
   uploads playlist `UU…`) to list every id, title, duration. Know N before pulling so progress
   is reported against it.
2. **Test the caption fetch on ~4 videos before the full run** — one you can cross-check against a
   cached/known-good copy (the ground-truth anchor), one long, one short. Proves pull + parser
   before N× the cost.
3. **Pull captions** per id: `yt-dlp --write-subs --sub-format vtt --skip-download --no-write-info
   <url>`. Downloads only the `.vtt`; never fetch the video/audio for a transcript task.
4. **Parse VTT with rolling-caption overlap dedup**: YouTube auto-captions emit rolling fragments
   whose tail of one cue repeats as the head of the next, so a naive join duplicates every line.
   For each cue, drop the leading prefix already emitted by the previous cue before appending.
   Verify the parser gives verbatim agreement against the anchor copy before running it over the set.
5. **Write each** to the vault as `NN-<sanitised-title>__<videoid>.md` with frontmatter (`title:`,
   `video_id:`, `channel:`, `url:`, `duration:`) + an INDEX.md. The on-disk slug + `__<id>` is the
   identity — check existence against the **filename stem on disk**, never a hand-typed filename
   (guessed slugs fail existence checks; derive them from the enumerate output).

Tool-usage traps that cost hours (distilled to rules):

- **Do not guess yt-dlp flags.** A build may reject `--no-playlist-items` /
  `--ignore-no-dl-errors` outright, and a wrong flag fails *every* item instantly. Test the exact
  invocation once on one video before looping it over N. `--no-write-info --skip-download` is the
  minimal caption-only set.
- **Caption-only still exits non-zero** when yt-dlp also tries to fetch video metadata and gets a
  403; that non-zero exit kills a `set -e` loop even though the `.vtt` landed fine. Treat "artifact
  on disk" as success, not the process exit code.
- **macOS bash is 3.2 — no `mapfile`, no associative arrays — and there is no coreutils `timeout`.**
  Any loop needing an array, a per-item cap, or a timeout should be **Python with
  `subprocess.run(cmd, timeout=…)`** from the start (reliable per-video cap; 76-video pull in ~5
  min). Don't debug a hanging bash 3.2 loop — port it.
- **A background `bash script.sh` can hang** past its real work time (stuck read / retry backoff /
  a bash-ism under the bg shell) after its children have exited. If "N done" stalls though each
  item measured ~2s inline, don't wait — kill it and run the loop **foreground** (Python
  `subprocess` with a per-item `timeout=`), or chunk it.
- **Straggler notifies from killed runs.** After replacing a broken batch script with a fixed one,
  the *dead* prior attempts still fire their `notify=['ALL DONE']` pattern minutes later. A notify
  whose timestamp predates the newest artifact is a straggler from a killed PID — verify against
  disk + process list, don't relay it (see SKILL.md "Verify a completion signal").

## Mining the corpus for actionable ideas ("go through them all, what can we use?")

Once the transcripts are on disk, a "read them all and recommend what's useful" request is a *different*
pipeline — do not read the corpus inline (context flood) and do not answer from memory of it:

1. **Shard** into balanced word-budget chunks (~70K words each) with a Python pre-pass that writes them
   to the scratch dir AND drops obvious archive/noise (e.g. the crypto/DeFi podcast tail of a channel).
2. **Fan out** one `delegate_task` reader per shard, IN PARALLEL, each with a schema-enforced output
   (`idea / how_to_apply_here / evidence_quote(verbatim) / source_video_id / effort / confidence`) so the
   cards are machine-mergeable. Instruct "empty list is fine, do not pad."
3. **Gate inside the reader.** The reader's task context MUST carry the live environment (hardware, served
   model, ports, harnesses) AND the standing don't-do rules (no model auto-switch, no KV offload, etc.) so
   it can reject hype / FOMO / already-done / forbidden ideas itself, not just dump quotes.
4. **Never ship a child card as a recommendation unverified** (SKILL.md "Restatement is not evidence"
   applies to children too). Re-check every load-bearing claim against the primary source: grep the actual
   transcript for the quote (an attributed quote can be a *guest's opinion in an interview*, or fabricated),
   and curl/inspect the live system for any claim about the running setup ("is that flag/config actually
   present?"). A quote being verbatim-in-the-file makes it *said*, never *true* or *applicable*.
5. **Deliver ranked tiers** — do-now / needs-build / explicit-ask-only / REJECTED-with-reason — and count the
   rejected-with-reasons tier as equal in value to the accepted one: it is what settles "should we?" against
   the user's proven rules and kills the same pitch from recurring next session.

Children only ever mine + propose; the parent synthesizes, gates against live state, and decides.

### Second fan-out: research-to-plan before committing to any recommendation

When the user then asks to research/validate the accepted items ("do more research, make a complete plan, full confidence per item") before anything is implemented, run a **second parallel fan-out — one researcher per candidate item — that web/forum/repo-researches each AND validates it against the live local machine**, not just the corpus. This is a different pipeline from corpus-mining; do not merge them.

- **Route each researcher through the tool it must actually use.** An "internet/forum/GitHub" mandate needs a researcher whose toolset is explicitly `web` + `terminal`; if you never pin a toolset the child may reason from its priors and hand back an authoritative-sounding plan with no sources. A plan assembled from un-sourced memory is the restatement failure wearing a plan shape.
- **A plan is only complete if it carries a per-item confidence rating** (high/med/low) *and* names its **unverified caveats** explicitly. A researcher that cannot confirm a tool exists, a flag's effect, or an API's shape must say so in the plan rather than fill the gap with a confident guess — that "plausible but unconfirmed" marker is the deliverable, not a failure. Force the child to distinguish confirmed-vs-assumed.
- **Local ground-truth check inside the researcher** is mandatory for any item touching the running stack: have it inspect the real config/repo/tool (`read_file`/`grep` the actual files, `which`/version the actual binaries) so "we already run this," "that file exists," or "that tool is installed" is proven against disk before it becomes a plan step — not remembered. This is what catches an item that is a silent no-op (already done) or rests on a tool that isn't what the video named it.
- **Parent cross-merges the cards into one tiered plan** (do-now / needs-build / deferred) written to the vault, with per-item confidence + caveats, and **re-checks load-bearing claims once more at synthesis time** (children agree with each other and can agree with a shared wrong premise). Deliver the plan as a durable file whose path is the evidence; do not edit any config, hook, or served path from the research turn — producing the plan *is* the deliverable, and the user's "before you do anything" means research-only. The child cards are proposals; the parent's file is the output.

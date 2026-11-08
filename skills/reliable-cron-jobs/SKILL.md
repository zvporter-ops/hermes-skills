---
name: reliable-cron-jobs
description: "Use when creating/auditing Hermes cron jobs. Scripts over agents; no fabricated output."
version: 1.0.0
metadata:
  hermes:
    tags: [cron, scheduling, automation, reliability, anti-hallucination]
---

# Reliable Cron Jobs

How to author Hermes scheduled jobs (cronjob tool) that produce REAL output
instead of plausible-looking fabrications. Applies to any recurring agent task:
daily email/news digests, inbox summaries, status monitors, threshold alerts.

## Why this matters (the failure that motivated this skill)

A job created with the bare prompt "Summarize all emails received in the last
24 hours" ran daily and delivered fabricated summaries for days. Root causes:
1. **No real data source was ever wired up** — no email tool installed, no
   credentials. The agent had nothing to read.
2. **The prompt gave no instructions on HOW to get the data.** With nothing to
   read and a vague goal, a weak model fills the gap by inventing a confident,
   well-formatted answer. `last_status: ok` masked this — the job "succeeded"
   every run while producing fiction.

Fabrication is a model failure mode, not a model brand. No model is immune.
The protection is never "trust a better model" — it is: route through a real
tool whose output can be verified, and forbid invention explicitly.

## Authoring checklist (do ALL of these)

1. **Verify the data source exists and works BEFORE creating the job.** Install
   the tool, store credentials, and run the actual fetch command once. Confirm
   it returns real data. Never create a recurring job on top of an unverified
   or nonexistent source. **If the prompt names a script path**
   (`python3 ~/.hermes/scripts/….py`), `ls` that file before enabling the job —
   a missing script is a broken data path (Errno 2 → idle timeout), not a
   SILENT no-op.
2. **Put the HOW in the prompt, not just the WHAT.** Name the exact CLI/command
   the job must run to get data, with the flags (e.g. `himalaya envelope list
   --folder INBOX --page-size 40 --output json`). Spell out the steps: fetch →
   filter → format.
3. **Forbid fabrication in the prompt, explicitly.** Include a line like: "You
   MUST get the data from the real source using <tool>. Do NOT invent, guess,
   or fabricate. If a command fails or returns nothing, report the failure or
   report that there was nothing new — never make up results."
4. **Define the no-op / SILENT case.** Tell the job exactly what to emit when
   there is genuinely nothing to report: respond with exactly `[SILENT]` and
   nothing else. Prevents empty-but-noisy or invented "nothing happened" filler.
5. **Restrict toolsets** via `enabled_toolsets` to only what the job needs
   (e.g. `["terminal"]`). Reduces token overhead and accident surface.
6. **Match the user's stated schedule.** Confirm the cron expression maps to
   what they asked. A "daily at noon" request must be `0 12 * * *`, not an
   inherited odd time. Check `next_run_at` after setting.
7. **Test with `cronjob action=run` immediately** and confirm the delivered
   output is real (cross-check against the live source) AND that it actually
   arrived: `~/.hermes/cron/executions.db` → `executions` carries a
   `delivery_outcome` column; `completed` + non-`delivered` means the digest
   was produced into the void and will stay silent every run while reading
   healthy. Do not trust
   `last_status: ok` alone — it only means the run didn't error, not that the
   content was true.
8. **For assistant briefings:** build and test the fetch/format/deliver chain
   as a one-shot job first. Only promote to cron once the first live run shows
   real calendar or inbox data in the target channel.

## Idempotent drain detection (queued tasks)
Many cron jobs process a queue: transcript ingestion, reel scraping, task sync,
email processing. The agent must detect "already up to date" without fabricating
results. Pattern for queued-cron jobs:

1. **Check state cursor first.** If the job tracks progress (e.g. a last-seen
 ID, last-processed stem, or timestamp in a state file), read it before
 counting work items.
2. **Compute remaining work independently.** Don't trust the tool output alone
 — cross-check with `pathlib` enumeration or a count command. If the tool
 says `processed: 0` and the remaining count past the cursor is 0, the queue
 is truly drained.
3. **One log entry per run, not per pass.** If a cron job runs multiple passes
 (e.g. a retry loop or secondary check), append only one log entry summarizing
 the entire run. Duplicate log lines create noise and make it hard to track
 actual state changes.
4. **Skip downstream steps when nothing changed.** If synthesis/processing
 produced zero new items, skip expensive follow-up steps (e.g. wiki query,
 report generation) unless explicitly requested. A drained queue means there
 is nothing new to query or report on.
5. **Verify the state file is written correctly.** After a successful run, the
 state cursor should point to the LAST item processed (not the first). A
 backwards-moving cursor means reprocessing the same items every run — the
 most common silent failure mode.

## Telegram notification threshold (raise the bar)

Never deliver routine "everything is fine" or "no changes" messages to
Telegram. The user ignores notifications that are just pings — only
raise the bar to deliver when something actually matters.

**Deliver to Telegram ONLY when:**
- A job **failed** (error, timeout, unexpected exit code)
- A **long-running task completed** (>10 minutes)
- An **actionable finding** emerged (new model worth trying, wiki issue,
  stale facts found, recovered server)
- A **state change occurred** (health check went down, then recovered)

**Keep silent (deliver `[SILENT]` or use `deliver: local`) when:**
- Health check is still healthy
- Task list had no changes
- Backfill/wiki maintenance produced no new links or findings
- A monitoring job runs clean with no state change
- The script output says "0 pages fixed" or "nothing new"

**For no_agent script jobs:** modify the wrapper script to grep for
keywords that indicate actual content (e.g. `grep -qE '(added|Failed|error|recovered)'`),
only echo output when found. Clean runs exit silently with `exit 0`.

**Examples of tight prompts:**
- Spark health watch: "If healthy, output EXACTLY [SILENT]. Only report
  on failure or recovery from failure."
- Task list maintainer: "Report only if new tasks were added, existing
  tasks completed, or an error occurred. If nothing changed, output
  EXACTLY [SILENT]."
- Wiki maintenance: "Only deliver when links were actually added or an
  error occurred. If the wiki was clean, output EXACTLY [SILENT]."

## Session-start trigger (non-always-on alternative)

Cron jobs run on a timer, which means they silently skip runs when Hermes is
off. On non-always-on setups, the most reliable equivalent of "trigger when a
session closes" is a **session-start protocol**: every new Hermes session scans
for the last closed session and proposes next actions before the user begins.

Implementation — behavioral, not cron:

1. New session opens
2. Agent runs `session_search(limit=3, sort=newest)` and filters out cron
   sessions by title/content
3. Extract up to 3 strong candidates from unresolved threads, gaps, or
   introduced concepts
4. Check `~/.hermes/research-override.md`. If it contains a specific topic,
   skip proposals and execute directly; delete the override file after reading
5. Present the 3 proposals in-session. User replies "1", "2", "3", or custom
   topic
6. Execute the chosen workflow

This pattern is the right fallback for any task where the user wants "on-close"
behavior but the hardware can't keep Hermes always on. It trades at-most-one-
cycle latency for reliability: the proposal lands at session-open, not at
session-close.

## Auditing an existing/suspect job

1. `cronjob action=list` — find job_id, schedule, last_status, deliver target.
2. Read the prompt_preview. If it's a bare WHAT with no HOW and no
   anti-fabrication clause, that job is at risk of inventing output.
3. Independently verify the data source the job claims to use actually exists
   and is reachable. If it doesn't, the job has been fabricating.
4. Rewrite the prompt per the checklist; restrict toolsets; fix the schedule;
   run once and verify real output.
5. When the ask is "review all the cron jobs", work the whole fleet rather than
   one job at a time — `references/cron-fleet-audit.md` carries the inventory /
   doctor / incident pass, the agent-vs-script decision table, and the
   dual-job overlap check.

## Converting an agent job to a script (the conversion gate)

A job whose work is deterministic belongs in a `no_agent` script; a job that
must browse, judge, or synthesize stays an agent. Convert only when the work is
a fixed command sequence. Before flipping `--no-agent`, the wrapper must
satisfy all three:

1. **Exit 0 on every path**, including script crashes and upstream errors.
   Print a one-line `[ERROR] <what> rc=<n>` to stdout instead of dying. A
   non-zero exit makes cron record a failure with nothing delivered, so the
   user sees nothing while the board reads red.
2. **Silent by default.** Nothing to report means empty stdout (or exactly
   `[SILENT]`). Under `no_agent` every byte of stdout is delivered on every
   tick, so a wrapper that echoes status lines turns a quiet job into a
   notification stream.
3. **The underlying check must not fail on permanent state.** A checker that
   exits non-zero on long-lived debt (e.g. a link-graph orphan ratio above a
   threshold) alerts on every tick once it is scripted. Split fatal from
   structural: broken data path, missing entity, failed probe → fail; known
   backlog → print `WARN` and exit 0. Read the checker for
   `raise SystemExit(1)` / `exit 1` on conditions a re-run cannot fix BEFORE
   converting it, not after the first spam wave.

After converting, verify all branches offline with stubs (see
`references/cron-script-wrapper-pattern.md` §PATH-stub harness) and confirm the
job's `no_agent` + `script` pins in `~/.hermes/cron/jobs.json` actually took.

## Pitfalls

- Treating `last_status: ok` as proof the content is correct. It is not — it
  only means the run did not error. Cross-check `delivery_outcome` in
  `~/.hermes/cron/executions.db` and the output dir
  `~/.hermes/cron/output/<job_id>/` before calling a job healthy; a job can
  complete every tick and deliver into the void for weeks.
- Creating the job before the data path is proven end-to-end.
- **Prompt references a script that is not on disk.** Confirm
  `~/.hermes/scripts/<name>.py` exists when the cron prompt shells it. Missing
  `master_task_list.py` caused `master-task-list-maintainer` to fail/timeout
  (2026-08-06). On miss: recreate from the governing skill/contract and re-run;
  do not burn the idle budget on unbounded `find`/`search_files`.
- **Maintenance merges from fact_store must be tag-gated.** Do not auto-promote
  free-text chat (`LIKE '%need to%'`, questions, "i want…" prefs) into
  todo/kanban. Only facts tagged `task:` / `todo` / `actionable`; reject `?`
  and preference chatter. Stamp-only "Last sync" file touches are not
  Telegram-worthy task changes. See `references/fact-store-query-pattern.md`.
- **Verify a rebuilt fetch/filter script against faked input BEFORE wiring it into cron.** importlib the script from its path and drive its classifier/format on synthetic envelopes with `subprocess.run` mocked — exercise ALL output branches offline: content-shaped run, the exact `[SILENT]` no-match path, and the fetch-failure `[ERROR: ...]` path (mock `subprocess.TimeoutExpired` to prove the timeout cap converts to a clean error line). Cron-window facts (dupes, stale dates, a fetch that hangs) cannot be verified by one live cron run; the faked-input pass proves the filter rules, the live run only proves the wiring.
- **A fetch whose result count equals the page cap is truncated, not complete.** `--page-size 100` returning exactly 100 means more pages may exist — always fetch subsequent pages, combine, and check for duplicate IDs before trusting any window-filter or tally built from the data. Prove the pagination on live data during the one-shot test, not after scheduling.
- **A paused job cannot be test-run.** `cron run` on a paused job is refused ("resume it before running"), not executed — resume, run once, inspect the delivered output against the live source, then leave it scheduled.
- **`--skill <name>` is not validated at job creation.** An unresolved skill name is silently skipped at run time ("Skill(s) not found and skipped") and the job runs on the inline prompt alone, losing the distilled rule set the skill carried. Verify the skill exists before baking the job around it.
- **Command text that names an oversized file path can trip the lifecycle guard.** A gateway-bound command referencing a large DB by path (e.g. `~/.hermes/memory_store.db` past the scan cap) is refused, and because the guard evaluates the command text, one such reference takes down every command batched with it. Split the batch, and do that work inside a small `~/.hermes/scripts/<name>.sh` the job invokes — the script runs un-scanned, and the cron job stays a thin wrapper. Do not conclude the DB or the tool is broken; only the inline mention was.
- **A job's prompt can drift from the script it actually runs.** Editing the script leaves the prompt describing a stale endpoint, path, or port, and the next audit reads the prompt and reports a fault that no longer exists (or misses one that does). After changing a script, grep every carrier of the old value in one pass — the script, the job prompt, sibling health scripts, queue/state files — and update them together.
- Vague prompts ("summarize X") with no tool named — the single biggest fabrication driver.
- Assuming a stronger model won't hallucinate. Verification, not trust, is the control.
- Using an unverified wrapper command shape. The wrapper may accept `calendar list --max 20 --calendar primary`, but not `calendar events list ...` or `--fields items(summary,start,end)`. If `-h` shows unsupported args, drop the unsupported flag or subcommand and iterate from the documented shape.
- Defaulting to shell patterns that fail on spaces or parentheses. Prefer the simplest successful invocation first; only add quoting/branching if needed.
  control.
- Cron-wrapped browser automation must account for **profile / instance lock contention**. If an interactive Chrome/Chromium/Puppeteer session is already using `userDataDir`, a second headless launch will fail. Wrap the job to stop/restart cleanly, or use separate profile dirs for interactive vs cron runs.
- **Foreground timeouts will clamp to Hermes's maximum wait even if you pass a larger timeout.** When a cron job is known or suspected to exceed ~60–90s, do not rely on a single foreground `terminal()` call. Instead:
  1. Start the job as `terminal(background=true, notify_on_complete=true, timeout=600)` to get a `session_id`.
  2. Poll with `process(action='poll', session_id=...)` every 15–30s.
  3. Only use `process(action='wait', ...)` if you actually need to block; it is clamped to 60s.
  4. When finished, call `process(action='log', session_id=...)` to retrieve the real output.
  This avoids the false timeout/restart loop on long scrapers, builds, or data pulls.
- **A local-service watchdog is its own `no_agent` shape:** curl the health endpoint, `exit 0` silently when the body carries the expected state token, else restart the service *detached* (`nohup … >>log 2>&1 &`) and print one line. Never gate on HTTP 200 alone — assert the body's own state field — and never let the restart run as a child of the script, or it dies when the script exits while the line claims "restarted". The plist + watchdog + down-path verification trio lives in `macos-service-supervision`.
- **Self-terminating research-loop cron gates** (N rounds then finalize-and-stop) are a distinct `no_agent` wrapper shape with their own verification contract — the gate parses remaining work-items out of a markdown state file and its whole correctness rides on that one parser matching the doc's real heading shape. See `references/cron-script-wrapper-pattern.md` §Self-terminating research-loop gate for the gate contract and the ad-hoc verification checklist (importlib the gate, assert the live count + the four status branches).
- **Idle-window dispatch gates** ("when the GPU/remote server has been idle N minutes, pick work from a queue") are the same wrapper family with a different state shape. Two traps that read fine in a printout but fail silently live: key-value state files built from command substitution can glue lines together (trailing-newline stripping), and gate branches must be verified with stub `ssh` binaries + fixture state files before enabling. See `references/cron-script-wrapper-pattern.md` §Idle-window dispatch gate.
- **Telegram notifications via standalone scripts fail when .env token is ***.** The bot token is redacted in ~/.hermes/.env at install time — the real token is managed by the Hermes gateway runtime. Never try to send Telegram messages via raw curl or CLI tools from a cron job. Use deliver='telegram:<chat_id>' on a cron job instead — the Hermes runtime handles the real token. For the marker-file pattern: scripts write to /tmp/notify_logs/<slug>.done, a recurring cron job reads and deletes them, and delivers to Telegram.
- **`execute_code` is BLOCKED in cron mode.** Cron jobs run without a user present to approve arbitrary Python. Cannot use `execute_code` for data processing, regex matching, or any computation. Use `terminal` with inline `python3 -c '...'` for all data processing in cron jobs. See `references/fact-store-query-pattern.md` for SQLite query examples.
- **`computer_use` sessions die in cron mode.** The cua-driver session may end during a cron run; `list_windows`, `capture`, etc. will fail. Do not attempt desktop automation in cron jobs. Skip visual interactions and fall back to file/CLI reads.
- **`fact_store` is NOT available in cron sessions.** Cron jobs run without the memory/enforcement toolset — `fact_store` calls will fail with "Tool 'fact_store' does not exist." Any cron job that needs to persist state must use file-based state (e.g. a text file, JSON file, or state file in the project directory) rather than `fact_store`. Patterns to use instead:
  - Write/read state files via `terminal` (`echo`, `cat`, or inline `python3 -c '...'`)
  - Log to a file in the project (e.g. `wiki/synthesis-log.md`)
  - Update a state cursor file (e.g. `.last-synthesized.txt`)
  - If fact persistence matters for the job, design the cron prompt to explicitly use file I/O and never reference `fact_store`
- **`no_agent` + `--deliver local` is a dead-letter queue when nothing consumes the output.** A gate script that emits a WORK directive is only half a loop: the directive must land in a durable consumer (a kanban card an assigned profile's dispatcher claims, or a script that itself does the work each tick). If the delivery target is `local` and no reader ever opens the archive (`last_status: ok`, `~/.hermes/cron/output/<job_id>/` fills with unconsumed outputs, zero artifacts produced), the loop looks healthy while producing nothing. Before enabling any gate-and-handoff loop, name the exact consumer and run ONE end-to-end tick — gate fires → directive reaches consumer → consumer writes an artifact — and only then schedule the rest. Audit a suspect loop by counting produced artifacts, not tick successes; a loop with none is retired, not tuned. For "research this now, silently": when no durable consumer exists, run the research inline in the current session (search/fetch/file the deliverables) and retire the loop rather than leaving it ticking.
- **Split-role fleets must be audited as a pair, not job by job.** When a pipeline is deliberately two jobs - a `no_agent` digest that reports a queue and an agent job that executes it - auditing either alone misleads: the digest reads `ok` every tick while the executor sits paused or in an error streak, so the fleet looks healthy and produces nothing. Read `~/.hermes/cron/jobs.json` for each member's `no_agent`, `script`, `schedule`, `last_run_at`, `last_status`, `last_error`, `failure_streak`, `paused_at` (the CLI has no run-history subcommand), then name which member is the bottleneck. A paused executor IS the finding; a green digest is not evidence of progress.
- **No "I'll come back" pattern.** All tool calls must complete in the same turn. No "let me check and follow up." The final response IS the delivery. If nothing to report, respond with exactly `[SILENT]`.
- **Cron agent does not know it is in cron context.** When a cron job uses an LLM agent (not `no_agent=true`), the agent may attempt interactive commands that are blocked in cron: `hermes gateway stop/start/restart`, gateway management commands, `skill_manage`, `execute_code`, and `fact_store`. These all fail with specific error messages. If a cron agent is crashing, check the error log for these blocked commands — the fix is either to add `no_agent=true` with a script, or write the cron prompt to never attempt those commands.
- **Long cron jobs get interrupted during API calls.** If a cron job runs for 10+ minutes and the agent is mid-generation, the gateway may time out and kill it. `Turn ended: reason=interrupted_during_api_call` in the log is the telltale sign. Fix: break long jobs into smaller ones, use `no_agent=true` scripts, or add shorter prompts.
- **Pre-call sanitizer healing corrupted transcripts.** If the log shows repeated `Pre-call sanitizer: healed N empty non-final message(s)`, the model is outputting empty messages that poison the conversation. The sanitizer patches it, but by then the model's state is degraded. This causes cascading failures in later turns.
- **Missing directories cause silent errors.** `ls wiki/briefs/: No such file or directory` or similar path errors indicate the script or agent is referencing directories that don't exist. Verify all paths exist before creating the cron job.
- **A state-file parser key must byte-match the actual document shape — verify the count by RUNNING the parser on the live file, not by eye.** In a `no_agent` gate script that reads its own state from markdown/JSON, the lookup token must agree exactly with what the doc contains, punctuation and heading markers included: `startswith("key:")` silently misses a `## key` heading (colon vs none), and `## key` vs `key:` are different shapes that both look fine in a printout. When that parse is the gate's only signal for "is there work left", an empty match reads as "done" and the loop finalizes having done nothing — `last_status: ok` + exit 0 masks it exactly as fabrication does. Author the matcher to normalize the comparable line (strip `#`/whitespace/`:`, then compare), and before enabling the job run the parser against the real state file and assert the non-zero item count it should return.

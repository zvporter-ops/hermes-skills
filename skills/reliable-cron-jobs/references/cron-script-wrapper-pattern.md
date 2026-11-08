# Cron Script Wrapper Pattern

## Problem
Cron jobs with `no_agent: false` (LLM-driven) that run Python scripts, shell pipelines, or complex file operations fail repeatedly because the LLM agent cannot reliably execute the required tool calls.

## Solution
Convert to `no_agent: true` with a shell wrapper script:

1. Create `~/.hermes/scripts/wrapper_name.sh` with the exact commands
2. Make it executable: `chmod +x`
3. Test manually: run the script, confirm exit code 0
4. Update the cron job: `no_agent: true`, `script: wrapper_name.sh`

## Example
The cross-link orphan pages job was failing nightly. The Python script itself worked fine (`python3 scripts/cross_link_orphans.py 30` returned clean output), but the LLM agent couldn't execute it reliably.

The fix: a 10-line shell wrapper that cd's into the vault and runs the script. Converted to `no_agent: true`. Now runs clean at 3am daily.

## When to use this pattern
- Cron jobs that run a single Python file
- Cron jobs that run a shell pipeline or deterministic check
- Any job where the agent is just a thin wrapper around an existing script
- The vLLM health watch pattern (silent when healthy, alerts on failure)

## Pitfalls
- Always test the wrapper manually before updating the cron job
- The wrapper should produce clean stdout on success and exit 0
- For jobs that need to deliver to Telegram, use the cron job's `deliver` field — the script itself should just produce stdout

## PATH-stub harness (driving wrapper branches offline)

A wrapper's real value is its branches: silent no-op, content, upstream error,
and crash. A single live run exercises exactly one of them, so drive all four
with stubs before enabling.

1. Copy the wrapper into a `TemporaryDirectory` and substitute its absolute
   paths (`$HOME/...`, `TODO_PATH`, script paths) with fixtures. Never edit the
   live script to make it testable.
2. Put a stub binary on `PATH` (a `python3` that inspects `"$*"` for the target
   script and echoes fixture JSON selected by an env var) and run the copied
   wrapper with `env["PATH"] = f"{bin_dir}:{os.environ['PATH']}"`.
3. **The stub must `exec` the real interpreter by ABSOLUTE path for every
   non-intercepted call** (`exec /abs/path/to/python3 "$@"`, captured from
   `sys.executable`). A bare `exec python3 "$@"` re-resolves to the stub on
   `PATH` and recurses until the subprocess timeout — the hang looks like a
   broken wrapper when it is a broken harness.
4. Assert stdout + exit code per branch, and keep the crash branch: prove an
   upstream `exit 2` surfaces as `[ERROR] ... exited` with wrapper exit 0.
5. Write the harness to a file and run it (`python3 <file>`), rather than
   inlining it through a heredoc. Multi-line bash stubs nested inside a Python
   heredoc break quoting, and `&`/`$?` constructs get mangled by the shell
   layer; a real file is re-runnable and diffable.

Call the result focused ad-hoc probes with the explicit check list — a wrapper
has no pytest harness, so do not describe the run as a suite.

## Self-terminating research-loop gate (a distinct wrapper shape)

A "run N rounds of research then stop and synthesize" cron loop is a `no_agent`
gate script + LLM tick pattern: the script does NOT do the research; it reads a
state file, decides whether to emit a directive to the agent or go silent, and
exits. The loop's whole correctness rides on one function: parsing remaining
work-items out of the state file.

Contract:
1. State lives in a markdown file with a `status`, `round`, and an
   `angles_remaining` block of `- ` bullets. The script is the single reader.
2. `angles_left(text)` returns the list of remaining items; the gate prints
   `Angles left: <n>` and exits 0. Statuses `COMPLETE`/`FINALIZED`, or round
   cap reached, print nothing (the loop is self-terminating — silence is the
   signal, same as the vLLM health watch).
3. Parse key MUST match the heading shape — see the SKILL.md pitfall. Normalize
   the line before comparing (`strip().lstrip('# ').rstrip(':')` then `== key`),
   do not hard-code a colon that the doc doesn't carry.
4. Missing state file → print a warning, exit 0 (never crash the cron; a crash
   is indistinguishable from a legit silent tick in the log).

Before enabling the job, verify end-to-end by importing the gate module
(importlib from its file path) and asserting against the LIVE state file plus
temp fixtures — the four branches that must each hold: live-state returns the
true non-zero count; COMPLETE/FINALIZED return empty stdout; round-cap-not-yet-
finalized still emits the cap directive; missing file warns but exits 0. Call
these focused ad-hoc probes, not a suite — a standalone gate script has no
pytest/lint harness, so do not call the run "suite green"; state the concrete
check list that passed. `TemporaryDirectory(prefix='hermes-verify-')` for the
fixtures so they self-clean.

Authoring the script itself: the file content is written through the
write/patch tooling, which can corrupt tokens that look like markup or
sensitive patterns (dunders, some hyphen/underscore sequences) in the payload.
Don't debug by re-editing the corrupted line repeatedly — regenerate the whole
file from a clean template, substituting fragile token fragments built via
`chr()` so no corruption-prone literal appears in the written payload. Then
confirm with `ast.parse` that it still parses, and run the assertions above.

## Idle-window dispatch gate (a third wrapper shape)

"Act when the remote GPU/server has been idle" has no native trigger — realize
it as a frequent cron tick (15–30m, `no_agent`) running a gate script that only
*decides* whether to dispatch. The agent never reads state; the script does.
Contract:

1. State lives in a key	sv file (`busy_since`, `tick`, `dispatched`,
   `cd_until`) — grep/awk-readable in macOS bash 3.2, no jq.
2. Sample busyness twice ~30s apart (e.g. two ssh `nvidia-smi` probes); empty or
   unparseable probe output counts as BUSY, never idle. A single sample races.
3. Window opens only after a continuous quiet run longer than the idle threshold
   since the last busy sample; any busy sample resets the timer to now.
4. A cooldown timestamp caps dispatch rate; put a monotonic tick counter in the
   stdout line (`STATE:open #N task:<slug>`) so cron hash-suppression cannot
   swallow a repeat dispatch of identical task text.
5. Work queue = markdown checklist with per-task markers `[ ]` pending / `[~]`
   dispatched / `[x]` done / `[!]` poisoned. A `[~]` task is re-offered exactly
   once, then poisoned — a task whose run died must not loop forever.
6. Restrict to a daytime window (hour gate, env-overridable bounds): night GPU
   idle is sleep time, not background-loop time.

Two hard-won pitfalls:
- **Command substitution strips trailing newlines.** Building a key	sv from
  command-substituted content (`get()`/`set_kv()` helpers) can glue the next
  key onto the previous value (`...1791101213tick1...`) — the lookup then
  silently misses and the idle timer restarts every tick. Write the append so a
  missing trailing newline is repaired first, then probe by counting malformed
  lines (`awk -F'\t' 'NF!=2'`) and asserting 0 — never by eye.
- **Verify gate branches with stub binaries, not the real remote.** Put a fake
  `ssh` on PATH that sleeps briefly and prints scripted utilization values
  (5 = idle, 95 = busy), then drive each branch with fixture state files:
  cold start, quiet window opens, busy reset, rotate-and-poison, drained queue.
  Assert stdout + exit code + state-file shape per branch. Real hardware will
  not have the state needed to exercise every branch; stubs make all branches
  reachable in minutes and are the ad-hoc probe checklist this shape needs
  before enabling (same rule as the research-loop gate: call it ad-hoc
  probing, not a suite).

---
name: hermes-maintenance
description: >
  Diagnose system issues, compress state.db, or debug cron.
tags: [hermes, maintenance, health, database, cron, diagnostics]
version: 1
author: hermes
license: MIT
hermes:
  tags: [hermes, maintenance, health, database, cron, diagnostics]
  related_skills: [hermes-agent]
---

# Hermes System Maintenance

## When to Use

- System health check ("health check", "how's the system", "status")
- `hermes doctor` reports actionable issues
- state.db growing large (500MB+)
- Multiple cron jobs failing simultaneously
- Telegram (or any platform adapter) goes deaf — bot stops replying, "no response on Telegram" reports
- Desktop app boots with a dead backend, or the user reports having to start `hermes serve` manually to get it working (see 4a.17 — the app uses the gateway, not serve)
- Kanban board stalls — burst of "gave up after repeated spawn failures" notices, or tasks stuck in `ready`/`blocked` with a `stale_lock=<host>:<port>` in the error
- Need to optimize or compact the session database
- Config update needed but `patch` fails on config.yaml

## Procedure

### 1. Health Check

```bash
hermes status                     # overview of all systems
hermes doctor                     # detailed diagnostics with fix suggestions
cronjob action=list               # list all cron jobs and their status
df -h / /Users                    # check disk usage
```

Parse results for: gateway status, auth expiry, cron errors, disk capacity.

### 2. State.db Optimization (when >500MB or doctor warns)

**Step 1 — Enable auto-prune:**
```bash
hermes config set sessions.auto_prune true
```
Do NOT use `patch` on `config.yaml` — it is security-locked and will be refused.

**Step 2 — Run optimization** (works with gateway running via `--force`; refusing without it):
```bash
hermes sessions optimize-storage --yes   # FTS-layout migration; on this machine it reported
                                          # 'already on compact layout' — no size win
hermes sessions optimize --force          # FTS segment merge + VACUUM — the actual reclaim step
```
Pitfalls (verified 2026-10-07):
- `optimize-storage` ≠ `optimize`. If optimize-storage says 'Search index is already on the compact layout', the DB was ALREADY migrated — the real win is `hermes sessions optimize --force` (FTS merge + VACUUM).
- The live-writer guard respawns: killing the Desktop-app's `python3 -I -c` DB helper (lsof holder) only makes the Desktop app spawn a NEW one seconds later. Don't play whack-a-mole — use `--force` or have the user Cmd+Q the app.
- '50% reduction' expectation only applies to never-migrated FTS layouts. A compact-layout DB with 254MB of message content across 5.8k sessions reclaims ~20MB + WAL collapse (~815MB WAL -> 67MB). Real space recovery requires `hermes sessions prune --older-than` (deletes history — user decision, never unilateral).
- Back up state.db+wal+shm to ~/.hermes/backups/<date>/ before --force, then `PRAGMA integrity_check` = ok afterwards.

**Step 4 — Restart the gateway from OUTSIDE it.** An agent-issued `hermes gateway restart` or `hermes gateway run --replace` is refused by the lifecycle guard (see 4a.6), so the maintenance pass ends by handing the user the exact command to run in a separate Terminal, plus what to check afterwards. Verify the *replacement*: `hermes gateway status` and `ps aux | grep hermes.*gateway | grep -v grep` — an unchanged pid means the restart did not take. Anything the old gateway spawned as a child dies in that restart (see 4c.6).

### 3. Auditing sessions straight from state.db

For "audit my sessions" / "where did my tokens go" / categorizing the whole
library, query `~/.hermes/state.db` directly with sqlite3 (read-only URI
`file:...?mode=ro` — never open write-mode while Hermes runs). Do not loop
`session_search` per topic and do not read the `sessions/` dir (request
dumps, not the store).

- `sessions` and `messages` are both in state.db; join
  `messages.session_id = sessions.id`. Useful columns: `started_at` (unix
  epoch → `datetime(...,'unixepoch','localtime')`), `title`, `cwd`, `model`,
  `message_count`, `input_tokens`+`output_tokens`, `actual_cost_usd`.
- First user message per session = the `messages` row with `role='user'`
  and `MIN(rowid)` per session_id (works as a correlated subquery).
- **Never feed the `model` column into a content classifier** — match
  patterns against title + first-user-msg + cwd ONLY. Model names contain
  model/topic words, so including them sweeps thousands of unrelated
  sessions into the models/compute category. Carrying `model` as a passive
  output column is fine; consulting it as classification input is not.
- **Verify a classifier with two runs + a key-column diff.** Live token
  counts drift between runs (the auditing session accrues its own); diff
  session_id+category columns to tell live-DB drift from a logic flaw.
- If `~/Documents/AI_Dev/AI_Development/tools/session_audit.py` still
  exists, run it instead of hand-rolling a classifier (rewrites
  AUDIT/sessions-classified.csv, prints per-category counts + total tokens).

### 3b. Diagnosing context-overflow / degraded-attention runs

When a run degraded (loops, off-task tangents, 400 `context_length_exceeded`, or `Unrepairable tool_call arguments — replaced with empty object` in errors.log):
- Per-lane token truth: `session_model_usage` has one row per (session, model, task-lane) with api_call_count / input / output / cache_read / reasoning tokens — the `task` column separates main / background_review / compression lanes, so session TOTAL ≠ any single request and summing lanes is not proof of an oversized prompt.
- `SELECT finish_reason, COUNT(*) ... GROUP BY finish_reason` on `messages` — non-empty `content` with empty finish_reason marks truncated/dead turns.
- The only ground truth for a 400 is `grep -E 'Error code: 4' ~/.hermes/logs/errors.log`: vLLM quotes exact prompt + requested-reply token counts, and the check is prompt+max_tokens ≤ served window, so a request whose prompt FITS can still 400 on reply reservation (check the requested max_tokens against the quoted window before blaming prompt size).
- `grep -i context_pin` shows every launch where `model.context_length` in config disagrees with what the server advertises — config pins win, so verify pins against the live endpoint, not model cards.
- **Big-window compression-death chain.** A generous window (262k) still dies when one session runs long enough (10+ hours → 350k+ tokens). Two markers in agent.log: `trigger_source":"overflow"` (compression fired only on overflow — too late) and `failure_class":"summary_truncated_failure"` (the compression-helper lane, which defaults to the SAME model as main, produces truncated summaries; a 900s pause fires between attempts and the session dies at 'Cannot compress further').
- **A context_length pin is NOT always a mis-pin.** The `context_pin` warning compares config pin vs what the *model family advertises*, not what the server serves — Oct 8: warning said "provider advertises 1,000,000" for qwen3.8-flash-next, but the live vLLM 400 quoted its own cap: "server's maximum context length is 262144". The 262144 pin matched the SERVED window exactly. Read the 400 error text before raising a pin; raising it past the served window just moves the death to a bigger number.
- **Compression-lane death signature:** in session_model_usage, a `compression` lane whose calls all show identical output_tokens (= the output cap, e.g. 4096) = every summary call hit finish_reason=length → `summary_truncated_failure`, `commit_status:aborted`; the lane is dead, not throttled — 'insufficient progress' warnings follow. Also ~84% empty-content assistant messages = model emitting blank turns that poison the lane (same disease as Pre-call sanitizer 'healed N empty messages'). Per-lane token truth: `SELECT task, SUM(input_tokens)+SUM(output_tokens) FROM session_model_usage WHERE session_id='<id>' GROUP BY task` — a session compressed to death also burns hundreds of k tokens in the compression lane alone.
- **Count before theorizing.** For any "happening more and more" claim, the first tool call is a daily count across the rotated error logs (`grep -h '<pattern>' ~/.hermes/logs/errors.log* | awk '{print substr($0,1,10)}' | sort | uniq -c`) — a flat distribution means isolated noise, a rising one means a chain worth root-causing.
- **Clustered 'database is locked' / 'SQLite handle is dead' errors correlate with state.db bloat, not corruption** — hundreds of processes queue on the write lock once the DB passes thousands of sessions; remedy is step 2 (gateway stop → optimize-storage → restart), and state.db >800MB is the trigger to act.

### 4. Cron Job Failure Diagnosis

When multiple cron jobs fail, especially on the same directory:

1. **Check the shared resource** — all failing jobs likely point to the same file/directory. The root cause is almost always there.
2. **Get the actual error text** — the cron system shows `last_status: error` but not the error text. The real errors live in the logs:
   - `grep -i <job_id> /Users/zacharyporter/.hermes/logs/errors.log | tail -30` — shows tool errors, blocked commands, and crashes
   - `grep -i <job_id> /Users/zacharyporter/.hermes/logs/agent.log | tail -40` — shows API calls, timeouts, and termination reasons
   - `sqlite3 /Users/zacharyporter/.hermes/cron/executions.db ".schema executions"` then `SELECT id, job_id, status, error, delivery_outcome, created_at FROM executions WHERE job_id='<job_id>' ORDER BY created_at DESC LIMIT 5` — structured error data from cron DB. `status=completed` with empty error is NOT delivery: a deliver-targeted run with `delivery_outcome != delivered` produced its output into the void and looks green in `last_status` — check the channel path too.
3. **Common root causes:**
   - Missing directory or file path mismatch
   - Python dependency/module not installed
   - Permission issues on a specific path
   - Script incompatible with current file structure
   - **Cron agent tries interactive commands** — agent attempts `hermes gateway stop/start/restart` (BLOCKED), `skill_manage`, `execute_code`, `fact_store`, and `rm -rf` (security-blocked) because it doesn't know it's in cron context. Fix: add `no_agent=true` with a script, or rewrite the prompt to never attempt those commands.
   - **Long jobs get interrupted mid-generation** — `Turn ended: reason=interrupted_during_api_call` at 10+ minutes means gateway timeout. Fix: break into smaller jobs or use scripts.
   - **Pre-call sanitizer corrupts transcripts** — repeated `Pre-call sanitizer: healed N empty non-final message(s)` means the model outputs empty messages that poison the conversation.

### 4a. "Hermes backend keeps disconnecting" (Desktop + messaging drop together)

Symptom: the Desktop chat loses its backend, Telegram goes quiet, cron turns get interrupted — all at once, repeatedly. Diagnose the gateway process lifecycle before touching models or config:

1. **Count restarts per day, not per incident** — `grep -h "Hermes Gateway Starting" ~/.hermes/logs/gateway.log* | awk '{print substr($0,1,10)}' | sort | uniq -c` and the same for `exited UNCLEANLY`. A day at 2-3x the normal count is a restart storm; a flat count means the fault is elsewhere.
2. **Unclean exit = SIGKILL, not a crash.** `gateway.lifecycle_ledger: Previous gateway life (pid=... ) exited UNCLEANLY (no exit path ran)` means the process never ran a shutdown path. Read `~/.hermes/logs/gateway-exit-diag.log` (JSON lines: `gateway.start`, `previous_unclean_exit`, `state_db_integrity`) to get exact start/stop pairs and the dead window length.
3. **The Desktop side is a symptom, not the cause.** `Gateway ticket bootstrap failed` and `[boot] Desktop boot failed: Gateway starting (deadline)` in `~/.hermes/logs/desktop.log` mean the Desktop's serve process cannot get a ticket from a gateway that is down or wedged. `[gateway] forgot stale canonical endpoint ... re-ensuring` followed by repeated `[env] merged login-shell PATH ... backend spawn` lines is the Desktop killing and respawning gateways — each respawn is one user-visible disconnect.
4. **Drain budget vs launchd ExitTimeOut.** `restart_drain_timeout=180s exceeds the live launchd exit timeout (60s)` means every signal-driven stop is SIGKILLed mid-teardown (the gui launchd domain clamps ExitTimeOut at 60s). Fix with `hermes config set agent.restart_drain_timeout 45` — never edit config.yaml directly.
5. **Half-finished `hermes update` keeps re-flagging the fleet.** `⚠ A previous hermes update pulled new code but did not restart running gateways` on every CLI call is driven by an owed `gateway_restart` obligation (`~/.hermes/serve_restart_pending`, receipt `gateway_restart`). Inspect with the venv python: `update_cmd_fleet._update_owes_fleet_restart(receipt=read_latest_receipt())` → True means an obligation is still armed even when `gateway_state.json` already reports the checkout SHA. Only a real `hermes gateway restart` discharges it.
6. **You cannot restart the gateway from inside it.** The lifecycle guard rejects `hermes gateway restart/stop/uninstall` and `launchctl bootstrap/bootout/kickstart` issued by an agent tool call, and it does not accept verb-switching. Do the restart from a separate Terminal window, or hand the user the exact command.
7. **A gateway can be wedged, not dead.** The killer failure is pid alive + `gateway_state.json` frozen + `gateway.sock` present but not accepting. launchd never relaunches a live process, so the outage lasts until something kickstarts it (2026-10-28: 20:45:36 → 21:02:09, 16.5 min, with the Desktop logging `Gateway ticket bootstrap failed` the whole time). Distinguish this from a crash by reading `last_heartbeat_at` in the `exited UNCLEANLY` line — a heartbeat minutes older than the next `Gateway Starting` is the dead window.
8. **Watchdog instead of waiting for a relaunch.** launchd `KeepAlive SuccessfulExit=false` parks clean exits and cannot heal a wedged-but-alive process. `~/.hermes/scripts/gateway_watchdog.py` + `~/Library/LaunchAgents/ai.hermes.gateway-watchdog.plist` (StartInterval 300) checks pid liveness, `gateway_state.json` freshness (>180s = wedged; housekeeping writes every 60s), and an AF_UNIX accept probe on `gateway.sock`, then sends SIGUSR2 (faulthandler all-thread dump) and `launchctl kickstart -k`. Test with `HERMES_HOME=<fake> HERMES_WATCHDOG_DRY_RUN=1` before installing.
9. **Never leave a launchd-scheduled script in a broken intermediate state.** A multi-step edit that adds a call before defining the function produced a live `NameError` at the next 5-minute tick. Apply the definition and the call in one patch, or edit a copy and swap atomically.
10. **A staleness watchdog must be sleep-aware.** A laptop on battery enters Maintenance Sleep; a suspended gateway gets no CPU, so `gateway_state.json` freezes. A naive "state older than 180s = wedged" rule then SIGKILLs a healthy gateway on every wake (2026-10-29: Maintenance Sleep cycles 18:49-19:10 produced a kickstart storm). Gate the stale check on `sysctl -n kern.waketime`: if the machine woke less than STALE_S ago and the state is older than that, it is sleep, not a wedge — report healthy and let it resume.
11. **A state-based watchdog also races graceful restarts.** A graceful restart writes `gateway_state=stopped` at shutdown, but the replacement pid can be alive and already listening on `gateway.sock` before the state file catches up. A naive check kickstarts the NEW process (2026-10-29 19:23:43: SIGKILLed pid 63964 0.3s after it opened the socket, logged as `exited UNCLEANLY`). Treat any non-running state as transitional while the recorded pid is alive and the state is younger than ~120s.
12. **`KeepAlive SuccessfulExit=false` parks clean exits** — an intentional SIGUSR1 restart is NOT relaunched by the supervisor even though the log claims "supervisor relaunches". The watchdog is the only recovery path, so its `StartInterval` bounds user-visible downtime after every restart (300s = up to 5 min of dead backend). A changed watchdog plist can only be reloaded from a shell outside the gateway: `launchctl bootout/bootstrap` is rejected inside it regardless of job label.
13. **Errno 8 DNS failures cluster in DarkWake windows.** `httpx.ConnectError: nodename nor servname provided` from the Telegram adapter or cron delivery right after a DarkWake means the network stack was not ready yet, not that the resolver is broken — check `pmset -g log` for the surrounding Sleep/DarkWake entries before touching DNS config. On this machine these ran 45-93/day on Oct 12-28 and are the main source of "cron delivery failed" noise.
14. **Prevent the sleep class instead of healing it.** A launchd agent running `/usr/bin/caffeinate -i` with `KeepAlive` holds `PreventUserIdleSystemSleep`, so Maintenance Sleep stops freezing the gateway (display sleep still allowed, so the lid/display behaviour is unchanged). Verify the assertion, not the plist: `pmset -g assertions` must show `pid <n>(caffeinate)` against `PreventUserIdleSystemSleep`. Use `-i`, never `-s` — `-s` also blocks display sleep and drains the battery for no added gateway protection.
15. **Do not silently drop queued platform messages on restart.** `drop_pending_on_cold_boot: false` under `platforms.telegram.extra` (set via `hermes config set`, never by editing config.yaml) keeps messages queued while the gateway was down instead of discarding them at boot. Without it, every watchdog-driven restart eats the user's unanswered messages — which is exactly what 4b.5 describes.
16. **Verify the fix from outside the lifecycle guard's reach.** A script that reloads launchd and restarts the gateway cannot be executed, or even syntax-checked, from inside the gateway. `references/gateway-watchdog-tuning.md` carries the neutralize-then-assert recipe that proves such a script parses, still contains its restart step, and orders its reloads correctly without executing any of them.
17. **The Desktop's backend is the gateway — `hermes serve` is a different process and is not the fix.** When the user says "I have to manually run `hermes serve` to get it working", prove what the app is actually attached to before believing it: `lsof -nP -iTCP:9119` shows only a LISTEN on the serve port with no ESTABLISHED peer, while `lsof -nP -p $(pgrep -f 'Hermes.app/Contents/MacOS/Hermes$') | grep ESTABLISHED` shows the Desktop dialling the gateway's random loopback port. The app's boot path is `hermes gateway ensure` (60s deadline; exit **7** = inaccessible/conflicting supervisor, exit 5 = deadline), and its failure line is `[boot] Desktop boot failed: hermes gateway ensure produced no result (exit 7)` in `~/.hermes/logs/desktop.log`. Confirm readiness with `hermes gateway ensure --json` (`"state":"ready"`, `supervisor:"launchd"`, exit 0) or `hermes gateway status`. A hand-started serve registers itself in `~/.hermes/spawn-ledger.json` with `purpose:"serve"`; `hermes serve --status` can print "No hermes dashboard or serve processes running" while that pid is listening on 9119, so never use it as proof either way. Correlate the failed ensure timestamps against `pmset -g log` — the same DarkWake/Sleep window that freezes the gateway is what makes ensure time out, so the fix is the sleep/watchdog work above, not a new backend.

### 4b. Telegram adapter / poller stall diagnosis ("bot stopped responding")

A deaf Telegram bot is usually a **wedged poller**, not a model problem — diagnose the transport before blaming anything else:

1. **Read Telegram's side, not Hermes's side.** Call the Bot API `getUpdates` directly (token from the `TELEGRAM_BOT_TOKEN=` line in `~/.hermes/.env`). A non-empty update queue = the poller is not consuming — those are the user's unanswered messages sitting unread in Telegram's queue; drain it manually to prove the pipeline. An empty queue with no replies means the read path was fine and the fault is elsewhere. **If Telegram deafness and stalled cron ticks coincide, skip the per-channel drills — one dead gateway event loop causes both (the process shows as 'running' while its loop is dead).** Probe with `hermes cron status` (stale ticker heartbeat = dead loop), restart the gateway, then re-check `hermes cron status` AND fire one test delivery; a restarted-but-still-deaf gateway reads identical to a healthy one until you check.
2. **`HTTP 409 Conflict` on getUpdates = a live poller already holds the connection** — that is *evidence of health*, not a failed probe. After a SIGKILL restart the conflict lingers 1–2 minutes while Telegram expires the old session; wait for "polling restarted after conflict retry" in gateway.log rather than declaring failure.
3. **Spot the wedged event loop:** a gateway process pinned at ~95% CPU with zero `getUpdates` progress in the logs is spin-looping and deaf. It will ignore SIGTERM — `hermes gateway restart` escalates to SIGKILL; verify the *replacement* process, not just that a restart was issued.
4. **Transport thrash root cause:** when the network path is flaky (e.g. Tailscale stuck on a DERP relay), the adapter's sticky/fallback-IPv4 transport thrashes and can wedge polling. Fix: set `HERMES_TELEGRAM_DISABLE_FALLBACK_IPS=1` in `~/.hermes/.env` to force the hostname path to api.telegram.org (verify `curl -sI https://api.telegram.org` reaches it first), then restart the gateway.
5. **"Cold boot: dropping Telegram updates queued while offline"** in gateway.log right after a restart = queued messages are deliberately discarded — earlier messages will never get answered, which is why a restart alone looks like "still no response".
6. **A restart that doesn't take reads identical to the old process:** high CPU persists and the update queue never drains. A fixed gateway sits near 0% CPU and the queue drains to 0 — check both before claiming it is fixed.

### 5. Config Updates

**DO NOT use `patch` on `config.yaml`** — it is security-sensitive and writes are blocked. Use:
```bash
hermes config set key.path value
```
To read the current config, `read_file` on `~/.hermes/config.yaml` is still allowed.

### 6. Stalled Kanban board / "gave up after repeated spawn failures"

A burst of identical `gave up ... stale_lock=<host>:<port>` lines means **one stuck dispatcher, not N broken tasks** (same shared-root-cause rule as cron failures). Diagnose in this order:

1. **Board pulse:** `hermes kanban --board <board> stats`. Many `ready` + `running 0` = nobody is dispatching. Check whether a daemon was ever supposed to tick (`crontab -l`, `ps aux | grep -iE "dispatch|daemon"`) — a dead scheduler, not broken tasks, is the usual fault.
2. **`stale_lock=host:port` is not a live lock.** The port is the identity of the *dead* gateway/dispatcher process that died Sep 28. Confirm with `lsof -iTCP:<port> -sTCP:LISTEN` (empty = nothing to clear; it self-heals).
3. **`hermes kanban --board <board> dispatch --dry-run` before touching any task** — it lists every task the next tick would skip and why (unassigned / terminal lane / per-profile cap).
4. **`hermes kanban --board <board> assignees` → `ON DISK: no` means terminal lane.** Tasks assigned to a nonexistent profile are permanently non-spawnable ("Skipped (non-spawnable assignee — terminal lane, OK) in the dry-run); no tick or re-dispatch revives them. Fix = `reassign <task_id> <profile>` (profile is POSITIONAL — there is no `--to` flag; add `--reclaim` if running) to a on-disk profile, or `archive <id> <id>...`. Reassigning to `default` makes the task auto-spawn on the next tick — check the task's content first (see 6).
5. **Query the board DB directly** at `~/.hermes/kanban/boards/<board>/kanban.db` (read-only): `task_runs` count per task (`>100` attempts = infrastructure stall, not task content — quota-wall/`rate-limited` requeues do NOT count toward the failure limit, which is why a task can burn 150+ attempts before auto-blocking); `task_events` carries `gave_up`/`unblocked`/`skipped_nonspawnable` payloads with the failure counter and limit source.
6. **Read what a stalled task IS before reviving it.** Auto-decomposer planning-scaffolding cards (memo/rubric/licensing/spec drafts) whose questions are already answered elsewhere → archive, not re-spawn. Reviving them re-runs answered work and re-pays its token cost.

### 4c. Gateway wedged at ~99% CPU (GIL starvation, not a dead process)

Symptom: pid alive, `gateway_state.json` frozen, control socket answers incompletely (`Gateway inaccessible (incomplete_control_response)`, then `Gateway ticket bootstrap failed`), Desktop relaunch loop — and the pid sits at ~99% CPU. The event loop is not blocked on I/O: one Python thread is spinning and holding the GIL, so every other thread (heartbeat writer, control socket, app requests) parks in `take_gil`.

1. **Sample the process, don't guess.** `/usr/bin/sample <pid> 2 -file stack.txt` — use the system binary: an anaconda `sample` shim on PATH dies with `ModuleNotFoundError: No module named 'sample'`. Read the thread whose call graph ends in work (`sre_search`, a pure-Python loop) instead of `_pthread_cond_wait`/`take_gil`; every other thread shows `PyEval_RestoreThread → take_gil`.
2. **`kill -USR2` for a faulthandler dump is blocked from inside the gateway** (the lifecycle guard reads it as a restart attempt). Sample instead — it needs no cooperation from the process.
3. **Catastrophic regex backtracking is the #1 cause.** A plugin `pre_llm_call` hook (skill-forge's matcher) used `_WORD_GAP = r"(?:[^.!?;:\n\r]|\s)*"` — an unbounded star over two overlapping branches (a space matches both), so a failed phrase match has 2^k ways to split every space. A 14 KB prompt carrying a URL extract pinned the gateway for minutes until SIGKILL. Fix: collapse the union to one character class (`[^.!?;:]`) and bound it (`{0,200}`) — same semantics, linear worst case. Audit any `(?:[^...]|\s)*` or `(\w+\s*)+` pattern in plugin hooks before blaming the model or the network. Prove the repair before handing over the restart: compile check, old-vs-new accept-set equivalence, per-rule TRUE/FALSE cases, real-payload timing, and a negative control that rebuilds the OLD pattern under a 5s subprocess timeout (it must hang) — ladder in the `self-verification-hygiene` skill (its `perf-fix-verification.md` reference).
4. **Reproduce in an isolated profile, not on the live gateway.** Create `~/.hermes/profiles/<name>` with `gateway.standalone: true` in config.yaml, symlink `skills/ plugins/ memories/ tools/ scripts/` to the real ones, and write a `.env` with the `TELEGRAM_BOT_TOKEN=` line removed (otherwise a second poller fights the live bot). `hermes -p <name> -z '<message>'` runs the turn in its own process; `hermes -z` against the real home refuses with exit 75 (`The host gateway already serves profile 'default'`) because one gateway per host serves every profile. Delete the scratch profile afterwards so the multiplexer never binds it.
5. **One bad message becomes a crash loop via durable admission.** `session_admissions.status='unknown'` (the gateway died mid-turn) is re-dispatched on the next boot, so the poison turn re-freezes every fresh gateway. Quarantine it: `sqlite3 file:$HOME/.hermes/state.db "PRAGMA busy_timeout=8000; UPDATE session_admissions SET status='terminal', outcome='abandoned_poison_turn' WHERE seq=<n> AND status='unknown'"` (WAL allows the write while the gateway runs).
6. **The fix only lands after a gateway restart** — a plugin module is imported once at startup, so an edited `matcher.py` keeps its old constant in the live process. `hermes gateway restart` must be run from a shell outside the gateway.
   - **Report the split instead of a bare "pending".** What you can prove now is that the new code behaves correctly when imported fresh (evidence: the import/probe output); what is still stale is the live tool, which keeps the pre-edit module until the restart. Say both in one message, name the single command that discharges the second half, and never call the live tool fixed on the strength of an import test.
   - **A restart also kills every process the gateway spawned.** Services started as gateway children — `terminal(background=true)` servers, embed/proxy daemons on loopback ports — go down with it. A `no_agent` cron watchdog on a 5–10 min tick is what revives them, so quote the worst-case downtime as one tick (and the lexical/fallback path that covers it) rather than claiming the service survives the restart. Creating that watchdog is part of the maintenance pass, not a follow-up.

### 4d. A tool that fails at *exactly* the configured timeout is a slow auxiliary endpoint, not a broken tool

Symptom: `vision_analyze` (or any auxiliary-lane tool) fails repeatedly, each attempt burning close to the same wall-clock duration (80–120 s against a 120 s cap) — the image is fine, the endpoint is too slow.

1. **Read the auxiliary config, not the main model config.** `hermes config get auxiliary.vision` (and `auxiliary.compression`, etc.) — the lane can be pinned to a local/custom endpoint while the main model is fine. Providers and keys live in `~/.hermes/auth.json`, not config.yaml.
2. **Time candidates on the same payload before switching.** Run one small scripted request per provider against the same image/input and print elapsed seconds; a 2.8 s provider versus 80 s+ on the pinned one is the whole diagnosis.
3. **Switch with `hermes config set`, never by editing config.yaml**, then `hermes config get` to confirm and re-run the tool end-to-end.
4. **Report the measured numbers** (old vs new latency) — "fixed" without a timing delta is a guess.

Do not record "vision is broken"; the lane is configurable and the fix is one provider swap.

## Pitfalls

- **Multiple stalled tasks share one root cause — find the common cause before touching individual tasks.** ~150 failed spawn attempts each on four different tasks + zero dispatching ticks = dead scheduler + dead assignee profiles, not four broken tasks.
- **Live-writer guard blocks compaction** — optimize/optimize-storage refuse while any process (gateway, Desktop app + its respawning DB helper) holds state.db. Use --force (with backup first) or Cmd+Q the Desktop app.
- **Half-updated install flag** — 'a source update could not be finished automatically' in hermes status means mixed sys.modules; run `hermes update` then `hermes gateway restart` before trusting compaction or model behavior.
- **`--yes` is required** for non-interactive optimization — the confirmation prompt blocks automated runs.
- **Multiple cron failures = shared root cause** — don't debug each one separately; find the common dependency first.
- **state.db grows fast** — 4,000+ sessions can hit 1GB+. Schedule periodic optimization (auto_prune helps but VACUUM is needed for actual reclaim).
- **A session whose model is named like a topic is not about that topic** — 'step-3.7-flash:free' sessions ran on that model, they are not model benchmarks; classify on content fields only (see step 3).
- **mega-sessions are the root cause of BOTH failure chains** (context overflow deaths and DB lock errors): one 10+ hour session overflows its own window AND bloats state.db until concurrent processes start timing out on write locks. Capping session length (~2h or one topic) is the single prevention that fixes both.
- **Count before theorizing.** For any "happening more and more" claim, the first tool call is a daily count across the rotated error logs (`grep -h '<pattern>' ~/.hermes/logs/errors.log* | awk '{print substr($0,1,10)}' | sort | uniq -c`) — a flat distribution means isolated noise, a rising one means a chain worth root-causing.
- **Clustered 'database is locked' / 'SQLite handle is dead' errors correlate with state.db bloat, not corruption** — hundreds of processes queue on the write lock once the DB passes thousands of sessions; remedy is step 2 (gateway stop → optimize-storage → restart), and state.db >800MB is the trigger to act.
- **Correct the user's mental model with evidence, not with a contradiction.** When they attribute a fix to a command that did not cause it, show the connection/readiness proof (lsof peer, `gateway ensure --json` state) and name what actually recovered — then give them the correct check to run next time. Do not kill a stray process they started without asking, and do not call their workaround useless without handing them the replacement command.
- **A verifier that crashes in its own helper is not evidence the artifact is broken.** A check reporting FAIL with a Python traceback naming your own harness (`TypeError: check() missing 1 required positional argument`) means the harness is wrong, not the fix — read the failure text, fix the harness, re-run, and state plainly which of the two failed. Reporting a harness bug as a code defect poisons every later verification the user sees.
- **Verify script edits against the live process, not the file alone.** `gateway_watchdog.py` is re-exec'd by launchd on every tick, so a script fix is live immediately; only plist changes (interval, KeepAlive, program args) need a `bootout`/`bootstrap` reload from a shell outside the gateway. Do not tell the user a script fix is pending a reload.

## Support Files

- `references/state-db-optimization.md` — session-specific optimization logs and results
- `references/gateway-watchdog-tuning.md` — sleep-aware health rule table, thresholds, scenario harness, keep-awake plist, and how to verify launchd/gateway scripts from inside the gateway
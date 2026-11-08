---
name: cron-automation
description: "Fix failing cron jobs by converting to no_agent scripts."
version: 1.0.0
metadata:
  hermes:
    tags: [cron, scheduling, automation, scripting, health-check]
---

# Cron Automation

## When to use
- Creating recurring cron jobs for monitoring, maintenance, data collection, or automation
- Debugging failing cron jobs (especially LLM-in-the-loop jobs that crash mid-execution)
- Writing diagnostic scripts that run in cron context (under `no_agent=true` or agent-driven)

## Cron execution constraints (critical)

Cron jobs run in a restricted environment. The agent DOES NOT know it is in cron context. Always account for these limits:

1. **Blocked tools**: `hermes gateway stop/start/restart`, `skill_manage`, `execute_code`, `fact_store` — all fail silently or with specific error messages. The agent may attempt these and crash.
2. **No interactive commands**: No prompts, no `yes/no` confirmation, no `sudo` without `-S`.
3. **API timeouts**: Gateway calls can time out for long jobs (>10 min). Use `no_agent=true` scripts for long-running work.
4. **Pre-call sanitizer**: Empty model outputs poison conversation state. Use `no_agent=true` for deterministic scripts.
5. **Missing directories**: Silent errors from missing paths. Verify all paths exist.
6. **No `fact_store`**: Use file-based state (text, JSON, state files in project directory).

## Fixing broken cron jobs

Most cron failures follow a pattern. Follow this diagnostic sequence:

1. **Check the job_id in `cronjob action=list`** — confirm schedule, last_status, paused state
2. **Read the error log** — check `~/.hermes/cron/agent.log` for recent failures matching the job_id
3. **Identify the failure mode**:
   - `gateway stop/start/restart` → agent is trying to manage gateway (blocked in cron). Fix: use `no_agent=true` with a bash script that doesn't manage the gateway.
   - `execute_code` / `skill_manage` blocked → sandbox restriction. Fix: use `terminal` with inline python or bash instead.
   - Gateway timeout / `Turn ended: reason=interrupted_during_api_call` → LLM generation running too long. Fix: use `no_agent=true` with a script, or break the job into smaller pieces.
   - Missing directory / `No such file or directory` → path doesn't exist in cron context. Fix: verify path exists, or create it in the script.
   - `Pre-call sanitizer: healed N empty non-final message(s)` → model outputting empty messages. Fix: use `no_agent=true` for deterministic scripts.
   - **Monitoring job silent while the service is actually DOWN** → the probe endpoint went stale (a port or URL hand-pinned as a default that no longer exists) or each check run is hanging/timing out on the dead endpoint and stalling its lane. Silence is ambiguous: healthy-probe and dead-probe both print nothing when the script only alerts on state change. Before believing silence, force the probe against a KNOWN-DEAD endpoint and require it to print DOWN and exit 0 — a monitor that cannot fail is a false-healthy monitor. Also grep every file that references the endpoint (health scripts, `idle_work_queue.md`, job prompts) for the stale port/URL: fix all carriers of the old value in one pass, and check whether the stall reaped other sessions (idle-timeout reaper kills look like 'random restarts' upstream).
4. **Apply the fix**:
   - Write a bash/python script that does the work deterministically
   - Place it in `~/.hermes/scripts/` or the project's `scripts/` directory
   - Create a new `cronjob` with `no_agent=true` and `script=<name>`
   - Remove or pause the old broken job

## The `no_agent=true` script pattern

The most reliable cron pattern: pure bash/python scripts that run without an LLM agent.

Structure:
```bash
#!/usr/bin/env bash
set -euo pipefail
# ... script logic ...
# Silent exit (exit 0, no stdout) when healthy/normal
# Print alert text to stdout when issues found
```

The script's stdout becomes the cron delivery. For monitoring jobs:
- Healthy = silent exit (no output)
- Issues = print alert text (which gets delivered to the target channel)

See `templates/system-health-check.sh` for a complete reusable template.

## Supported files
- `references/fix-broken-cron-jobs.md` — detailed diagnosis-and-fix patterns
- `references/spark-vllm-health-check.md` — vLLM health check debugging
- `templates/system-health-check.sh` — reusable system health check script
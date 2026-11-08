# Fixing Broken Cron Jobs — Diagnostic Patterns

## Common Failure Patterns and Fixes

### Pattern 1: Gateway Management
**Symptom**: Agent attempts `hermes gateway stop/start/restart` in cron job
**Error**: `Tool 'hermes_gateway' does not exist` or similar
**Cause**: Gateway management is blocked in cron sandbox
**Fix**: Use `no_agent=true` with a bash script that doesn't manage the gateway. If the script needs to restart the gateway, do it differently (e.g., via launchd or systemctl).

### Pattern 2: Code Execution Blocked
**Symptom**: Agent attempts `execute_code` or `skill_manage` in cron job
**Error**: `Tool 'execute_code' does not exist`
**Cause**: These tools are blocked in cron context to prevent arbitrary code execution without user approval
**Fix**: Use `terminal` with inline `python3 -c '...'` or bash for data processing. For skill management, modify the skill files directly in the script.

### Pattern 3: Gateway Timeout
**Symptom**: `Turn ended: reason=interrupted_during_api_call` or job runs 10+ minutes then dies
**Error**: Gateway times out during long LLM generation
**Cause**: The agent is generating a long response and the gateway kills the connection
**Fix**: Use `no_agent=true` with a bash/python script. The script produces deterministic output without LLM generation time.

### Pattern 4: Missing Directories
**Symptom**: `No such file or directory` errors
**Error**: Agent references a directory that doesn't exist in cron context
**Cause**: Working directory or paths don't exist when cron job runs
**Fix**: Verify all paths exist in the script. Create directories at the start of the script with `mkdir -p`.

### Pattern 5: Pre-call Sanitizer
**Symptom**: `Pre-call sanitizer: healed N empty non-final message(s)` in logs
**Cause**: Model outputting empty messages that poison conversation state
**Fix**: Use `no_agent=true` for deterministic scripts. Empty model outputs only happen in LLM-in-the-loop jobs.

### Pattern 6: Inactivity-watchdog kill (model-call hang)
**Symptom**: `TimeoutError: Cron job '...' idle for Ns (limit 600s) — last activity: starting new turn` and the job's `Last run` in `hermes cron list` shows it repeated ("N failures in a row").
**Cause**: The scheduler's inactivity watchdog killed the run while it was still on the model endpoint call — the provider route hung (check the network path to the model endpoint, e.g. a flaky relay/VPN hop), not the script or prompt.
**Fix**: Treat N consecutive identical errors as dead, not retryable — pause the job (`hermes cron pause <id>`; the CLI takes no `--reason` flag, record the reason in the reply/comment). Before rebuilding the job, check whether another active job already covers its function; if a slow dedicated digest duplicates a faster always-on pipeline job's triage/routing, retire the slower one instead of reviving it.

## Diagnostic Checklist

When a cron job fails:

1. **Get the job_id**: `cronjob action=list` — the per-job block shows consecutive-failure count; read `~/.hermes/cron/output/<job_id>/` tails to see whether the same error has been repeating for days
2. **Find the error log**: `grep <job_id> ~/.hermes/cron/agent.log`
3. **Identify the failure mode** from the patterns above
4. **Apply the fix**:
   - Write a bash/python script
   - Place in `~/.hermes/scripts/` or project `scripts/`
   - Create new `cronjob` with `no_agent=true` and `script=<name>`
   - Pause/remove the old broken job

## Example: Converting LLM-in-the-loop to Script

**Before** (fails):
```yaml
cronjob:
  prompt: "Process all transcripts in the wiki folder"
  # Agent tries to run code, manage files, etc. — blocked
```

**After** (works):
```yaml
cronjob:
  no_agent: true
  script: process-transcripts.sh
  # Pure bash script, deterministic, no blocked tools
```

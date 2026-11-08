# Cron Diagnostic and Fix Workflow (2026-08-10)

Systematic procedure for diagnosing why multiple cron jobs are failing and fixing them.

## Step 1: Read the logs

```bash
# Find job IDs from cronjob action=list
# Then grep errors by job ID:
grep "cron_<job_id>" ~/.hermes/logs/errors.log | tail -20
grep "cron_<job_id>" ~/.hermes/logs/agent.log | tail -20
```

Three error patterns indicate LLM-agent-in-cron problems:
- `Blocked: command or referenced script cannot restart or stop the gateway` → agent tried `hermes gateway stop/start/restart`
- `BLOCKED: execute_code runs arbitrary local Python` → agent tried `execute_code`
- `interrupted_during_api_call` + `Turn ended: reason=interrupted_during_api_call` → job timed out during long generation

Other errors:
- `ls: <path>: No such file or directory` → path doesn't exist
- `Pre-call sanitizer: healed N empty non-final message(s)` → model outputting empty messages, degrading state
- `description is XXX chars — new skills must fit the 60-char budget` → skill_manage description too long

## Step 2: Verify the underlying scripts work

```bash
# Run each Python script directly to confirm it works
python3 /path/to/script.py
echo "EXIT:$?"
```

If scripts work outside cron, the problem is 100% in the cron wrapper (LLM agent trying to do things cron blocks).

## Step 3: Pause the old jobs

```
cronjob action=pause job_id=<old_job_id>
```
Do this for each broken job before creating new ones.

## Step 4: Write a wrapper script

Create `~/.hermes/scripts/<name>.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail

VAULT="${VAULT_PATH:-$HOME/Documents/AI_Dev/Vault_01}"
cd "$VAULT"
SCRIPTS="$VAULT/scripts"
NOW=$(date '+%Y-%m-%d %H:%M:%S')

echo "=== <Job Name> | $NOW ==="

# Call each Python script in sequence, capturing output
OUTPUT=$(python3 "$SCRIPTS/underlying_script.py" 2>&1)
RC=$?
echo "$OUTPUT"

# Exit 0 always — the script output is the deliverable
echo "=== Done ==="
exit 0
```

Make executable: `chmod +x ~/.hermes/scripts/<name>.sh`

## Step 5: Create the new no_agent=true job

```
cronjob action=create
  name="<Name> (script)"
  schedule="<original schedule>"
  script="<name>.sh"
  no_agent=true
  deliver="local"
```

## Script template reference

The three wrapper scripts created in this session:

| Script | What it runs | Next run |
|--------|-------------|----------|
| `transcript_auto_ingest.sh` | transcript_brief.py → synthesize_claims.py --limit 10 → wiki_maintenance.py | hourly |
| `vault_backfill.sh` | index check → gap check → wiki_maintenance.py → transcript_brief.py | every 6h |
| `wiki_nightly_maintenance.sh` | wiki_maintenance.py → transcript_brief.py → synthesize_claims.py --limit 10 → update log | 2 AM daily |

Key design decisions:
- `set -euo pipefail` → fail fast on any script error
- `echo "$OUTPUT"` after each step → cron delivers real output, not LLM summary
- `exit 0` always → clean exit for cron, output is the payload
- All 3 scripts are idempotent — safe to run repeatedly

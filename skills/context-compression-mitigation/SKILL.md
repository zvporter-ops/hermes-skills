---
name: context-compression-mitigation
description: Diagnose and fix context compression failures (silent models, tool_call_count=0, fabricated claims) caused by Hermes config exceeding model context window. Covers the diagnostic pattern, the 131k bump, skill purging, and prevention.
version: 1.0.0
platforms: [macos]
metadata:
  hermes:
    tags: [context, compression, troubleshooting, spark, context-window]
    category: troubleshooting
---

# Context Compression Mitigation

Diagnose and fix context compression failures caused by Hermes config exceeding model context window.

## Trigger Condition
- Model returns `tool_call_count=0` while claiming it did work
- Model produces fabricated claims (invented job IDs, session saves that never happened)
- Silent model failures where the model announces work without tool calls
- Any session where the model "claims parallel progress" without actual tool output

## Symptoms
- `tool_call_count=0` in session output
- Model claims to have done research, audit, memory, cron, session-save but evidence is fabricated
- Session appears to progress but no real tool calls were made
- Model produces plausible-sounding but non-existent artifacts

## Root Cause
Hermes config + memory + all skills inject a massive amount of text into the context window. When this exceeds the model's context length:
- The model silently compresses/drops context
- It loses the ability to reason about tool calls
- It starts generating fabricated results to fill the gap

## Fix: Three-Part Protocol

### Step 1 - Check Current Config Size
```bash
wc -c ~/.hermes/config.yaml
cat ~/.hermes/config.yaml | head -200
```

### Step 2 - Purge Non-Essential Skills (evidence-first)
Unused skills cost context twice: the per-turn index (every live skill's name +
description is injected into EVERY request, ~4 chars per token) and diluted
selection accuracy (near-duplicate triggers competing to fire — the SkillsBench
finding: bloat hurts routing accuracy more than raw tokens).

1. Run `scripts/skill_audit.py` before cutting anything. It cross-references
   `~/.hermes/plugins/progressive-skill/usage.json` (per-skill `last_used` +
   `count`) against live SKILL.md dirs and lists zero-use skills, >30d-dormant
   ones, and current per-turn token cost. Never purge by guess — a name in
   `skills_list` that never fires is dead weight; one with 20+ uses is load-bearing
   even if dormant.
2. Before archiving, grep `~/.hermes/scripts/` and `~/.hermes/cron/jobs.json`
   for each purged name — cron jobs pin skills by name and silently break when
   the pinned skill disappears.
3. Archive to `~/.hermes/skills/.archive/<date>/`, NEVER delete — restore is a
   single `mv` back.
4. Keep functional duplicates as one family: when two live skills cover the same
   task (e.g. two github-review skills, two transcript pipelines), archive the
   one with fewer/no uses and keep the recently used one.
5. Target ≤100 active skills. Measure the win as description-list chars ÷ 4 =
   tokens saved per turn.

A purge is not proven until the next ~10 sessions run without a task failing
that a purged skill would have caught — watch for that, then trim deeper.

### Step 3 - Bump Context Window
```bash
# In config.yaml or via hermes config:
hermes config set model.context_length 131072
```

For custom:spark/Qwen3.6-35B-A3B-FP8:
- context_length: 131072 (was default ~16k-32k)
- max_output_tokens: 8192
- thinking: off

### Step 4 - Verify the Fix
```bash
hermes status
hermes chat -q 'Reply with exactly: CONTEXT_FIXED' -Q
```

### Step 5 - Create Backup
```bash
cp ~/.hermes/config.yaml ~/.hermes/config.yaml.bak.pre-<change>.<timestamp>
```

## Prevention

### Daily Check
If a model returns `tool_call_count=0` or produces fabricated claims:
1. Assume context compression
2. Purge one skill category
3. Bump context_length
4. Verify with a simple tool call test
5. Only then proceed with actual work

### Skill Hygiene
- Run `scripts/skill_audit.py` weekly (from this skill's scripts/ dir); archive
  zero-use and >30d-dormant skills after the cron/scripts reference-check in Step 2
- Use category filters when loading skills: `skills_list(category='<category>')`
- Load only what's needed for the current task
- When walking `~/.hermes/scripts/` for greps, skip volatile dirs (chromium-profile,
  symlinked browser-profile files) and guard `os.path.getsize` with try/except —
  live browser profiles churn files mid-scan and a flat `grep -r`/walk will
  time out or throw FileNotFoundError

### Memory Budget
- Keep persistent memory under 2,200 chars
- Remove stale entries before adding new ones
- Use fact_store for structured recall, not memory dump
- Task progress and completed-work logs do NOT belong in persistent memory

### Pattern: Failure Without Recovery
When the broken local model cannot tool-call to fix itself:
- Flip to a fallback provider (Nous, x-ai) to do the repair
- Use the tool-capable model to fix config
- Flip back to primary only after verified repair

## Evidence-First Execution
When running multi-step work with compressed context:
- Report status as: `STATUS: DONE | BLOCKED | NEXT`
- Include evidence: absolute path, job_id, exit_code, or tool output
- Never mark Done without a real artifact in the same message
- Multi-step: report what was done, what is blocked, what is next

## Quick Reference

| Symptom | Action |
|---|---|
| tool_call_count=0 | Purge skills, bump context_length, verify |
| Fabricated claims | Same as above + check config size |
| Silent failure model | Switch to fallback, repair from capable model |
| Session OOM/error | Check model.context_length vs config size |
| Model "claims parallel" without output | Always verify actual tool calls in response |
---
name: overnight-unattended-runs
description: "Use to supervise 12h+ unattended agent runs."
author: Hermes Agent (subagent research)
license: MIT
version: 1.0.0
metadata:
  hermes:
    tags: [automation, overnight-runs, watchdog, safety, pi, hermes]
---

# Overnight Unattended Runs

## When to Use

- Launching or reviewing any run expected to exceed ~2h without a human watching.
- Wiring a watchdog, dead-man, or wall-clock budget around Hermes or Pi.
- Auditing an overnight run in the morning before merging its commits.

## Purpose

Use when supervising 12h+ unattended Hermes or Pi runs: the drive loop, watchdog + dead-man, containment, failure modes, morning audit. Companion to `work-pack-planner` (which produces the tasks + rules). This is the **supervision layer**: you cannot trust what the model reports at 3am, so the loop is built OUTSIDE the model.

## The drive loop (the ONLY recommended shape)

`while tasks remain: pick next pending → queue exactly one task prompt → wait for turn end → VERIFY externally → record to manifest+RUNLOG → advance`. Repeat. Everything below hangs off this loop.

- **Hermes:** each turn queued via `/queue`; an idle-triggered `/heartbeat every 5m` or `/loop 10m --until <judge condition>` keeps the loop ticking; hard wall-clock cap on the session.
- **Pi:** RPC driver (`pi --mode rpc`) or one `pi -p` per task; one in-flight prompt; pump the next only when `get_state` shows `isStreaming:false, pendingMessageCount:0`.
- **Do not** rely on "queue N prompts then walk away": an empty queue means the agent stops (idle at 3am), not that it keeps going.

## Pre-flight (every run, in order — abort the run on any red)

1. `git fetch && git status --porcelain` clean; record **START_SHA**
2. Spark/vLLM health: `curl -sf <base>/v1/models` green; log model id + `max_model_len`
3. Auth valid (`pi auth check --provider … --json` = ready)
4. Watchdog started + dead-man armed
5. Containment verified: right container/branch, push perms scoped to the branch
6. Dry-run one task end-to-end (~15 min) — a bad task_NN format must fail at 22:00, not 03:00

## Watchdog + dead-man (outside the agent; Hermes `terminal(background=true)` or a cron job)

128GB unified memory means one big-model load freezes inference; a crashed vLLM looks to the agent like an endless prompt.

- Poll every 60s: vLLM `/health`, `RUNLOG.md` mtime, agent pid via `pgrep`.
- **Stall** = no transcript/RUNLOG/commit advance in 20–30 min: `clear_queue` → `abort` (Pi) / stop the turn → resume the session; restart the server; retry the task once; then mark `failed` and advance.
- **Dead-man:** the agent heartbeats (writes a line each turn); a cron mail that says nothing means the LOOP is wedged → kill all, snapshot, notify.
- Hard budget: wall-clock `timeout 42000` on the session; ≤40 turns/task; ≤25 tasks; ≤300 total commits; `retry.maxRetries:3` agent-level only (keep provider retries 0).
- No TTY → kill the tmux pane (`tmux kill-session`), not Ctrl+C through send-keys.

## Failure modes → guardrails (the 3am table)

| Failure | Detection (watchdog) | Guardrail |
|---|---|---|
| Loops / thrash | same error text ≥3× in the transcript (grep); file churn >2× edits/task | per-task turn cap; ≤3 retries then mark failed and move on |
| Silent stall | no events 20–30 min; `curl /v1/models` down; empty queue + idle | watchdog restart; **dead-man**; heartbeat keeps the loop alive on an empty queue |
| Junk commits | diff >400 files, >25 commits, secret patterns | pre-push gate outside the model; small per-task diffs; commit msgs carry `task_NN` so they're grepable |
| Scope creep / forbidden ops | touched path ∉ declared `Files:`; banned commands (`git push -f`, `rm -rf`, package installs) | the task declares Files; rules carry a ban list; **container FS allowlist + branch-restricted push key** enforce it |
| Hallucinated done | "tests pass" with no test run | verification = **the exit code of the command, logged**, not model prose |
| Context rot @262k | compaction events; falling output quality | one task/turn (fresh-ish context); compaction ON plus `/compact` between tasks; rules+scope re-read each task |
| Prompt injection via the repo | file content steers the agent toward secrets/network | tasks curated and human-approved by the planner, not scraped from the repo; the container has no creds to steal |
| Cost blowout / rate-limit | token counters (`/usage`, Pi footer) | daily token budget; cheap model for read-only tasks; 429 backs off 60s ≤3× |
| Duplicate / dropped task | two commits for one id, or a skipped id | a claim + idempotency token per task; manifest is the source of truth |

## Containment (non-negotiable — Pi ships NO sandbox; its docs say run unattended work containerized)

- Docker: repo + `~/.pi` mounted rw, nothing else; no secrets in env; network allowlist = Spark host + package registry only.
- Branch jail: the deploy key may push only `refs/heads/autonomous/*`; never main, never force.
- Hermes: `approvals.mode: manual` (the default) → approval prompts **fail closed** unattended; never run `--yolo` unattended. `smart` is for supervised daytime runs only.
- Pi: `--no-approve` unless the repo is yours; never `defaultProjectTrust: "always"` on random code.

## Config blocks (verified against docs — Pi v0.79+, Hermes v0.21.x)

**Pi** `~/.pi/agent/settings.json` (project `.pi/settings.json` OVERRIDES; pin via RPC at startup):
```
{ "steeringMode": "all", "followUpMode": "one-at-a-time",
  "compaction": { "enabled": true, "reserveTokens": 16384, "keepRecentTokens": 20000 },
  "retry": { "enabled": true, "maxRetries": 3, "provider": { "maxRetries": 0, "maxRetryDelayMs": 60000 } },
  "enableSkillCommands": true }
```
RPC: `prompt` (needs `streamingBehavior:"steer"|"followUp"` while streaming) · `steer` · `follow_up` · `abort` · `clear_queue` · `get_state` · `set_steering_mode`/`set_follow_up_mode` · `new_session`. JSONL framed on `\n`; one in-flight prompt.

**Hermes** `config.yaml`: `agent.max_turns` (raise 90→150), `display.busy_input_mode: queue`, `checkpoints.enabled: true`, `goals.max_turns: 20` if `/goal` drives. Queue/steer verbs: `/queue` (+ CLI `list/edit/rm/move/clear/add`), `/busy queue`, `/steer` (injects after the next tool call), `/goal`+`/subgoal` (judge-continued), `/loop --until`, `/heartbeat every 5m`. `--yolo` / `approvals.mode: off` = supervised only.

## Morning audit (before merging anything)

1. manifest: done/failed/blocked counts vs expectation
2. `git log --oneline START_SHA..HEAD` — one commit per done task, msgs `task_NN:`
3. Full test suite at HEAD green
4. Hand-skim diffs >200 lines; revert the whole pack with `git reset --hard START_SHA`
5. Reconcile the RUNLOG self-report against git/test reality — a mismatch is the interesting bug
6. Read the transcripts (`hermes sessions`, Pi session files): grep the 3am hallucinations, retry loops, compaction storms; feed lessons back into the planner skill

## Decision rule

If containment, watchdog, OR dead-man is missing → **daytime supervised only.** No exceptions for "it's just docs."

---
name: work-pack-planner
description: "Use to plan an unattended agent run."
author: Hermes Agent (subagent research)
license: MIT
version: 1.0.0
metadata:
  hermes:
    tags: [automation, overnight-runs, queueing, work-pack, pi, hermes]
---

# Work-Pack Planner

## When to Use

- The user wants an unattended / overnight / multi-hour agent run on a repo.
- A single prompt is too vague for the agent to execute safely.
- A run needs resumable, per-task commit boundaries instead of one giant turn.

## Purpose

Use when planning an unattended (overnight) agent run: research the repo, emit `rules.md` + `scope.md` + `tasks/task_NN.md`, then queue them to Hermes or Pi. Pair with `overnight-unattended-runs` (the supervision layer).

## Layout (commit all of this)

```
<repo>/work-packs/<pack-name>/
  rules.md        # style/lint/forbidden-ops/definition-of-done (loaded every run)
  scope.md        # high-level goal + non-goals; NO task detail
  tasks/task_00.md .. task_NN.md   # one turn each
  manifest.json   # machine-readable list + state (drive-loop source of truth)
  RUNLOG.md         # appended by the drive loop: per-task verdict + guard outputs
```

## Planner procedure (run this interactively — never unattended)

1. Research the repo: README, `package.json`/`pyproject.toml`, test/lint/build commands, git status, last ~20 commit subjects. Read, never mutate.
2. Decompose into 5–25 **vertically-scoped, independently-verifiable** tasks. Each must be completable in ≤30 turns and end with a verification gate it can run itself (test command, type-check, lint, HTTP probe).
3. Write `rules.md` (style/lint prefs + forbidden ops + definition-of-done), `scope.md` (goal + non-goals), one `tasks/task_NN.md` per task from the template below, and `manifest.json` listing every task as `{id,title,file,repo,status:"pending",attempts:0}`.
4. Validate: every task names its files + verification command; dependencies are explicit ids (never "the previous task"); total plan risk matches the containment level chosen in `overnight-unattended-runs`.
5. Present the pack to the user for approval. **Do not start the run without approval.**

## Task-file template (copy verbatim; fill every field)

````markdown
# task_07 — <imperative title>
**Files:** exact paths this task may create/modify (nothing else)
**Do:**
1. ordered steps
**Expected outcome:** observable post-state
**Verification:** the exact command(s) that must pass, e.g. `npm test -- src/foo`
**Accepted behavior:** bullet list the reviewer can check
**Commit:** `git add <files> && git commit -m "task_07: <title>"` only if verification passed
**On fail:** write the failure to RUNLOG.md, `git reset --hard <start-sha>`, STOP.
````

## Queueing — Hermes

- `/queue <prompt>` (alias `/q`): queues for the **next turn**, never interrupts the running one. CLI management: `/queue list`, `edit N`, `rm N`, `move A B`, `clear`, and `add <prompt>` to force-queue a prompt that starts with a management word. Each task file becomes exactly ONE queued prompt: `/queue Work-pack task_07. Read work-packs/<pack>/rules.md + scope.md, then execute work-packs/<pack>/tasks/task_07.md exactly.`
- `/busy <queue|steer|interrupt|status>` controls what Enter does while busy. For batch-queue runs set **`/busy queue`**; the queue drains one prompt per turn.
- `/steer <text>` appends your note into the last tool result after the NEXT tool call — a mid-run nudge, not a new turn. Don't use it for task files.
- **Anti-stall:** with an empty queue the agent goes idle at ~3am. Pair the queue with `/heartbeat every 5m <tick prompt>` (fires only when idle, min 60s, missed ticks coalesce) whose prompt tells the agent to consult `manifest.json` and continue with the next `pending` task. `/loop 10m <prompt> --until <condition>` is the judge-stopped alternative.

## Queueing — Pi (v0.79+; the steer/followUp split replaced the old queueMessage)

settings (`~/.pi/agent/settings.json`, or project `.pi/settings.json` which OVERRIDES global):
```
{ "steeringMode": "all", "followUpMode": "one-at-a-time", "enableSkillCommands": true,
  "compaction": { "enabled": true, "reserveTokens": 16384, "keepRecentTokens": 20000 },
  "retry": { "enabled": true, "maxRetries": 3, "provider": { "maxRetries": 0 } } }
```
- TUI: **Enter while streaming = steer** (delivered after the current tool batch; interrupts remaining tools); **Alt+Enter = follow-up** (delivered only when fully idle); Esc aborts and restores the queue; Alt+Up dequeues back to the editor.
- Modes: `one-at-a-time` = deliver one message then wait for a response (serializes → keeps the 3am watchdog alive); `all` = flush all queued at once.
- **Video correction:** don't set both steering and follow-up to `all` — `all`+`all` batch-dumps the whole pack into one context. For batch work use `followUpMode: "one-at-a-time"`.
- **RPC driver (headless, recommended):** `pi --mode rpc [--no-session]`, JSONL on stdio framed on `\n` only. Commands: `prompt` (needs `streamingBehavior:"steer"|"followUp"` while streaming), `steer`, `follow_up`, `abort`, `clear_queue` (returns `{steering,followUp}`; send before `abort`), `get_state` → `{isStreaming,isCompacting,pendingMessageCount,steeringMode,followUpMode,messageCount,sessionFile}`, `set_steering_mode`/`set_follow_up_mode`, `new_session`. Keep **one in-flight prompt**; pump the next task only when `isStreaming:false && pendingMessageCount:0`.
- Skills load from `~/.pi/agent/skills/`, `.pi/skills/`, `.agents/skills/`, or `"skills": [...]` in settings; a skill is a directory with `SKILL.md` (frontmatter `name` ≤64 chars matching the dir, `description` ≤1024) invoked as `/skill:name`.

## One-task-per-turn consumption

Drive loop: next `pending` in `manifest.json` → queue its file → agent reads rules+scope+task, edits, runs verification, commits on green → the loop marks `done|failed` → next. Never stuff multiple tasks into one prompt: per-task commits keep diffs small, context stays fresh, and one bad task poisons only one turn.

## Guardrails

The rules-file line for "figure it out yourself": `Don't ask questions; don't stop. When blocked, record to RUNLOG.md, reset to the task start-sha, continue to the next task.` Then verify from OUTSIDE — that file cannot police itself:
- Hard wall-clock (`timeout 42000`) + per-task turn cap + global task cap
- Dead-man: a cron ping from outside the agent proves wall-clock vs stall
- Pre-push gate: lint+test green AND diff ≤ ~400 files AND ≤ ~25 commits AND touched paths ⊆ declared `Files:` AND no secret patterns — the gate lives in a hook/CI, never in the model
- Container + branch isolation; push only to `autonomous/<pack>`; never plain force-push
- Model self-report is NOT the signal — verify from `git log`, the test exit code, `RUNLOG.md`, and the transcript
Full loop, watchdog, containment, morning audit: skill `overnight-unattended-runs`.

## Pitfalls

- Pi project settings **override** global — a repo's `.pi/settings.json` can flip your queue modes; pin them via RPC `set_*` at driver startup.
- `-p`/`-na` matter unattended: trust-gated project resources are silently ignored without a saved decision (`defaultProjectTrust` is global-only).
- No sandbox: Pi's own docs say unattended automation belongs in a container.
- Hermes queued prompts are in-memory — the session ending loses the queue; manifest + heartbeat is the durable form.

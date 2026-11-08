---
name: durable-agent-state
description: "Use on long multi-step runs. File state + findings handoff."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [context-engineering, state, compaction, handoff, long-running]
---

# Durable Agent State

The 262k context window is RAM; the filesystem is disk. Never treat the
conversation as the only record of working state. Two failure modes this
prevents: (1) Hermes compaction (`compression.threshold 0.50`, default 0.50
/ target_ratio 0.20) lossily summarizes mid-run and can silently rewrite
working state; (2) attention decay — goals stated early drift ("lost in the
middle"). File-based state survives both.

## When to Use

Activate on: any task with >8 tool loops, multiple sessions, or an explore-then-build
shape. Create the state dir at task start, not after the first drift.

## Directory layout

Two locations, pick by task shape:
- Project task: `.agent-state/<task-id>/` inside the repo (git-visible,
  auditable; gitignore it unless state is meant to be committed).
- Throwaway / cross-project: `~/.hermes/cache/scratch/state-<task-id>/`
  (auto-pruned after 24h idle — do NOT keep long-lived state here; if the
  task may outlive a day, use the project location).

```
.agent-state/<task-id>/
  state.json        # machine-readable single source of truth (structured)
  plan.md           # human-readable steps + decisions + next action (recitation)
  findings.md       # explore-phase output; input to the build phase
  log.md            # append-only journal (append-only => no read-modify-write races)
  artifacts/        # large outputs (test logs, dumps); context stores PATHS only
  .write.lock       # single-writer lock file
```

## Session-start / post-compaction protocol

1. `read_file` plan.md, then state.json. Files beat the summary: if the
   compacted summary contradicts the files, the files win — say so in one
   line and continue from the files.
2. Verify `content_hash` of state.json (Integrity below). Mismatch =>
   stale/drifted: read log.md tail to reconcile; ask the user if unresolved.
3. Recite: restate goal, current step, next action (from the files) before
   acting. Rewriting plan.md on every update pushes the plan into the
   model's recent attention span — that is the point, not a formality
   (Manus todo.md pattern).

## Loop protocol (each tool loop)

- After every significant step (decision made, fact established, step
  completed): update state.json + plan.md. Rewrite plan.md whole; atomic-
  write state.json.
- Re-read plan.md before acting whenever the loop has gone noisy (long
  tool output, errors, retries) — cheap insurance vs. drift.
- Keep the files as your view, not the conversation's: pass large data by
  path, put a 3-line summary + pointer in state.json (restorable
  compression: drop content, keep the pointer).
- Save huge tool outputs to artifacts/ and reference by path.

## Atomic write + integrity (pattern verified on this machine)

``python
import json, os, hashlib, time
META = ("content_hash", "written_at", "writer")
def _canon(obj):
    return json.dumps({k: v for k, v in obj.items() if k not in META},
                      sort_keys=True, ensure_ascii=False)
def atomic_write(path, obj):
    obj["written_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    obj["content_hash"] = hashlib.sha256(_canon(obj).encode()).hexdigest()[:12]
    tmp = path + ".tmp"
    with open(tmp, "w") as f: f.write(json.dumps(obj, indent=2))
    os.replace(tmp, path)          # atomic: readers never see torn files
def check(path):
    o = json.load(open(path))
    return hashlib.sha256(_canon(o).encode()).hexdigest()[:12] == o["content_hash"]
``

Run `check()` at session start and after every compaction boundary. A
mismatch means an out-of-band writer touched the file — reconcile via
log.md before trusting state.json.

## Single-writer lock

One writer per task dir; readers unrestricted. Before writing:
1. If `.write.lock` exists and its `ts` is < 120s old: another writer is
   live — do NOT write; report the collision.
2. Stale lock (`ts` older, unparseable): reclaim atomically (tmp + replace).
3. Lock content: `{"owner": "<session-or-task id>", "ts": <epoch>}`.
This is what makes two-session handoffs safe. log.md needs nothing beyond
this (tail-appends are atomic).

## state.json schema (v1)

``json
{
  "schema_version": 1,
  "task_id": "kebab-name",
  "goal": "one sentence — the acceptance criterion",
  "status": "exploring|planning|building|blocked|done",
  "current_step": "s3",
  "next_action": "the single next tool-level action",
  "steps": [{"id": "s1", "title": "...", "status": "pending|in_progress|done|skipped",
             "evidence": "path or one-line proof"}],
  "established_facts": [{"fact": "...", "source": "file:line | command | url"}],
  "decisions": [{"decision": "...", "why": "...", "rejected": "alternatives",
                 "when": "iso-date"}],
  "assumptions": [{"text": "...", "confidence": "low|med", "check_when": "..."}],
  "artifacts": [{"path": "...", "desc": "..."}],
  "open_questions": ["..."],
  "gotchas": ["tried X, failed because Y — do not retry"],
  "content_hash": "sha256-12", "written_at": "iso", "writer": "session-id"
}
``

Rules:
- Every fact needs a source pointer. No provenance => it is an assumption,
  store it as one.
- `gotchas` is the highest-value field: keeps failures in the loop and
  prevents retry-of-doom.
- Totals (counts, file lists) are derived from files/commands, never from
  in-context memory.

## plan.md schema (v1)

``markdown
# Plan: <task-id>
Goal: <one line — acceptance criterion>
Status: building | step s3 of 5 | blocked on <thing>
Updated: <iso> by <writer>

## Next action
<exactly one concrete action>

## Steps
- [x] s1 ... — evidence: path/cmd
- [ ] s2 ...

## Decisions
- <decision> — <why> (rejected: <alt>)

## Do not
- <gotcha>
``

Keep plan.md < ~150 lines. It is recitation material, not a journal — push
history to log.md / state.json.

## Explore -> findings.md -> build handoff (replaces hidden delegation)

Use when exploration would flood the build context (codebase mapping, API
research, debugging archaeology) or when a delegated result would be
un-checkable. Hermes `delegate_task` children start with ZERO parent
context, the parent receives only an un-eyeballable summary, and children
can fabricate results. Make the transfer file-based and human-inspectable:

1. **Explore session** (leaf, read/search tools only, no code writes).
   Delegation is a contract with four fields: objective (questions to
   answer), output (findings.md), allowed tools, boundaries (scope dirs,
   token/turn budget, stop rule for partial work). Ends by writing
   findings.md + updating state.json open_questions.
2. **findings.md contract** — distilled, never raw file dumps:
   ``markdown
   # Findings: <question>
   Answers (each with file:line proof):
   - Q1 -> A1 [src]
   Relevant files (path + one-line role): ...
   Signatures / data shapes: ...
   Gotchas & edge cases: ...
   Unresolved: [...]
   Confidence: high|med|low — why
   ``
   Cap ~500 lines. Longer than that = raw data, not findings.
3. **Human review gate**: user reads findings.md, edits/approves. This is
   the step hidden delegation skips, and the reason the pattern exists.
4. **Build session (fresh context)**: prompt = task brief + PATHS to
   findings.md and state.json. It reads files, not a paraphrase — pass
   artifacts by path; chat only points at them (a retold summary loses
   evidence at every hop). Verify the receipt: spot-check 2-3 findings
   claims against source before building on them.
5. Concurrent writers: separate task dirs, or the lock protocol above.
   Never two writers on one state.json.

Delegation is still fine for: bounded leaf questions whose answers you
verify yourself against disk. Never for: anything that becomes a decision
input or an acceptance claim.

- **Child self-reports are not progress evidence.** A child's "10 pages written" is a claim about intent; recompute progress from disk (file count, gate run, `git status`) before quoting it in state.json or to the user. Batches overlap, so the on-disk count is usually higher than any single summary — and a child that reports done while writing nothing is only visible in that delta.

## Compaction specifics (Hermes)

- Hermes auto-compresses near `compression.threshold` of the context
  (~50% of 262k here). The summary keeps goals/decisions but exact early
  instructions, file contents, and counts get lossily rewritten —
  documented failure mode: mid-run state silently mutates.
- Hermes re-injects AGENTS.md/SOUL.md/skills from disk after compaction,
  but NOT your task state — only your files restore that. Standing rule
  lives in AGENTS.md/skill; task state lives in the task dir.
- On `/compress` or an observed compaction boundary: immediately re-read
  state.json + plan.md, `check()` the hash, recite, then continue. Never
  continue "from memory".

## Enforcement (what makes it actually happen)

- Per-repo: an `AGENTS.md` "Long-running task protocol" block pointing at
  this skill. AGENTS.md is re-injected every session and survives
  compaction — the rule itself must live outside the conversation too.
- Cross-project: one-line pointer in `~/.hermes/SOUL.md`.
- Trigger the skill: >8 loops expected, multi-session work, explore+build
  shape, or any run where the user has previously seen drift.
- Optional stronger gates on this install: hooks in `~/.hermes/hooks/`, or
  a `verification_evidence.db`-style receipt per step; kanban board for
  multi-agent runs instead of ad-hoc delegation.

## Anti-patterns

- Appending journal/ledger prose with `printf '...'`: a `%` or a bare `"` in the text is parsed as a format character and the append dies with `printf: '%': invalid format character` — and when that append sits in an `&&` chain, the commit or verification after it never runs. Append prose with a quoted heredoc (`cat >> file <<'EOF' ... EOF`); the quoted delimiter disables all expansion. Use `printf` only for format-controlled output.
- Treating the compacted summary as truth — files win.
- Updating state.json only at the end — the value is in mid-run updates.
- Pasting findings.md contents into a delegation prompt instead of passing
  the path — recreates the bloat you're fixing.
- Two writers, one file, no lock — need single-writer or append-only.
- Storing secrets or big blobs in state.json — paths only.
- Long-lived state in `~/.hermes/cache/scratch` — 24h prune eats it.
- User-facing deliverables (plans, filing kits, reports, briefs) parked in
  scratch — the prune takes them and the next session has to rebuild from
  facts instead of the file. Write them to the vault/project dir and point the
  user at the absolute path.

---
name: master-task-list
description: Auto-maintain the master task list at Vault_01/raw/todo.md. Add items in real-time, query on demand, merge from kanban/fact_store periodically.
---

# Master Task List Maintenance

## Trigger
- User says "todo list", "check tasks", "what's pending", or any variation
- During any conversation where the user mentions a task, project, commitment, or decision
- On cron job runs (see below)

## Source of Truth
**Primary:** `$VAULT_ROOT/raw/todo.md`
**Backup:** fact_store `task:` tagged entries
**Sync from:** `hermes kanban --board life list` (if board has been updated manually)

## Adding Items (in every session)
1. When user mentions anything actionable, add it to `todo.md` IMMEDIATELY
2. Format:
   ```
   - [ ] **Title** (source, date)
     - Details / why it matters
   ```
3. Choose status:
   - **BLOCKED** — waiting on user or external thing
   - **TODO** — actionable now
   - **READY** — on the board, not urgent
4. Don't ask "should I add this?" — just add it. The user will remove what doesn't belong.

## Querying the List
1. Read `$VAULT_ROOT/raw/todo.md`
2. Show the user the current state
3. If they say "do this one" — start working on it, update status to `🔄 working` when active

## Updating Status During Work
- Start: change `[ ]` to `[🔄]` and add `Started: today`
- Complete: change `[🔄]` to `[✓]` and move to "COMPLETED" section at bottom
- Blocked: change status to BLOCKED section if not already there

## Merging from Kanban (periodic)
Run `hermes kanban --board life list` and merge any new ready items.
Don't archive — user wants memory aids preserved.

## Merging from fact_store (periodic)
Scan for `task:` tagged entries. If actionable, add to todo.md.
If already covered, add `→ fact_store` tag to existing entry.

## Rules
- NEVER use ephemeral session `todo` tool for this
- NEVER tell user to manage it themselves
- ONLY show items that cross the "important for me to read" threshold
- Archive items older than 30 days with no activity (ask user first)

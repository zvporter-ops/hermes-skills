---
name: task-auto-add
description: Auto-add actionable items to the master task list whenever the user mentions them in conversation.
category: productivity
---

# task-auto-add

When the user mentions needing to do something concrete (build, open, create, figure out, fix, email, schedule, research), immediately add it to the master task list.

## File Locations

**Master task list** (always add here):
```
~/Vault_01/raw/todo.md
```

**Task detail** (save full content here):
```
$VAULT_ROOT/wiki/concepts/<Task Name>.md
```

**Pointer to task** (save here after creating above):
```
fact_store — short pointer like "Task <name> → Vault_01/wiki/concepts/<name>.md"
```

These three files are THE source of truth. ALWAYS use these absolute paths.

## When to Add

Add to todo.md whenever the user says:
- "i need to X"
- "can you X"
- "i want to X"
- "let's X"
- "i need to open/create/fix/build/find..."

Not for: casual conversation, philosophical discussion, one-off questions with no follow-up.

## How to Add (3-step sequence, all in same turn)

**Step 1:** Read `~/Vault_01/raw/todo.md` to find the right section

**Step 2:** Insert the new item in the appropriate section:
- **BLOCKED** — waiting on user or external factor
- **TODO** — actionable now, no blockers
- **READY** — on the board, not urgent

Format in todo.md:
```markdown
- [ ] **Task name** (YYYY-MM-DD)
  - Brief context (1 line)
  - Resume: what to do next
```

**Step 3:** If the task has substantive detail needed later:
1. Save detail to `$VAULT_ROOT/wiki/concepts/<Task Name>.md`
2. Save pointer to fact_store: `fact_store(action='add', content='Task <name> → Vault_01/wiki/concepts/<name>.md', tags='task,<keyword>')`

## After Adding

Confirm in your response: "Added to todo list: ~/Vault_01/raw/todo.md"

## Never Skip This

If a task has follow-up work or represents actual commitment, it goes in todo.md in the same turn as the conversation about it. Never let actionable items live only in session text.

---
name: memory-ruleset
description: Rules for choosing which memory system to use — holographic (fact_store) vs plain memory vs vault. Makes durable recall automatic.
category: productivity
---

# memory-ruleset

Rules for when the agent stores information, using the right system for each type of fact. The goal is to make durable recall automatic — the user never has to think "where did we save this."

## The Three Systems (in order of priority)

### 1. fact_store (holographic memory) — THE DEFAULT for durable facts

Use for ANY fact that should persist across sessions. No char limit. HRR vectors, fuzzy recall, trust scoring.

**What goes here:**
- User preferences and corrections
- Project context (state, decisions, architecture)
- Task pointers: "Task LLC → Vault_01/wiki/concepts/LLC Formation Roadmap.md"
- Workflow patterns: "Task lookup pattern: save detail to wiki/, pointer to fact_store, add to todo.md"
- Environment facts (paths, config, tools)
- Decisions made: "User chose X over Y because Z"
- Corrections: "This is wrong, it should be..."

**How to add:**
```
fact_store(action='add', content='compact declarative fact', category='user|project|tool|general', tags='tag1,tag2')
```

**How to recall:**
```
1. fact_store(action='probe', entity='entity-name') — always start here
2. fact_store(action='reason', entities=['a', 'b']) — combine entities
3. fact_store(action='search', query='keywords') — fallback only
```

### 2. Vault_01 (Obsidian wiki) — for detailed reference documents

Use when the information is long-form, structured, or needs to be readable in Obsidian.

**What goes here:**
- Full roadmaps, guides, plans
- Technical documentation
- Research summaries
- Any content longer than ~200 words

**How to add:**
```
write_file(path='$VAULT_ROOT/wiki/concepts/<Name>.md', content='...')
```

**Always also:**
1. Save a pointer to fact_store: `fact_store(action='add', content='Task X → Wiki: ...', tags='task,keyword')`
2. Add to todo.md if actionable

### 3. Plain memory tool — ONLY for ultra-high-signal system facts

The 2,200-char plain-text memory is DEPRECATED for general use. Reserve it only for:
- System instructions that must be injected into EVERY turn (e.g., "User prefers concise responses")
- Critical environment quirks (e.g., "Tool X always fails, use Y instead")
- User preferences that steer tone/style (e.g., "Use framework language overtly")

**NOT for:**
- Tasks or project items → use fact_store
- Detailed context → use vault
- Anything that will be stale in a week → don't save

## The Automatic Flow (what happens in every turn)

When the user shares anything that could be durable:

**IF it's a task/actionable item:**
1. Add to `~/Vault_01/raw/todo.md` (BLOCKED/TODO/READY)
2. If substantive: save detail to `Vault_01/wiki/concepts/<Name>.md`
3. Save pointer to fact_store: `fact_store(action='add', content='Task <name> → Vault_01/wiki/concepts/<name>.md', tags='task,<keyword>')`

**IF it's a user preference/correction:**
1. `fact_store(action='add', content='declarative fact', category='user', tags='pref,correction')`
2. Optionally update plain memory if it's ultra-high-signal

**IF it's project context/decision:**
1. `fact_store(action='add', content='declarative fact', category='project', tags='project,decision')`
2. If long-form: also save to vault

**IF it's environment/tool config:**
1. `fact_store(action='add', content='declarative fact', category='tool', tags='tool,config')`

## Never Skip

- If it happened in conversation and could matter next session → save it
- If the user states a preference → save it
- If you learn a stable fact about the environment → save it
- Plain memory is the fallback, not the default. Always start with fact_store.

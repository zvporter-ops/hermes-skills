# fact_store Query Patterns for Cron Jobs

When running cron jobs that need to check fact_store for task-related or decision-related items, the `hermes memory` CLI only supports setup/status/off/reset — no search. The reliable approach is direct SQLite queries.

## Direct SQLite Query

```bash
sqlite3 ~/.hermes/memory_store.db "SELECT fact_id, content, category, tags FROM facts WHERE content LIKE '%keyword%' LIMIT 30;"
```

## Useful Query Patterns

**Task/todo-related facts — TAG-GATED ONLY (preferred for auto-merge):**

```sql
SELECT fact_id, content, category, tags FROM facts
WHERE (
  tags LIKE '%task:%'
  OR tags LIKE 'task,%' OR tags LIKE '%,task' OR tags LIKE '%,task,%' OR tags = 'task'
  OR tags LIKE '%todo%'
  OR tags LIKE '%actionable%'
)
AND category IN ('user_pref','project','tool')
AND content NOT LIKE '%MEMORY SYSTEM%'
AND content NOT LIKE '%Task lookup%'
AND content NOT LIKE '%Master task list lives%'
AND content NOT LIKE '%When user says%'
ORDER BY fact_id DESC
LIMIT 40;
```

Do **not** auto-promote from free-text content search (`content LIKE '%need to%'`,
`%todo%`, `%task%`). That pulls chat debris, preferences, and one-off questions
into the master task list (false positives: fact #86 llama-site question,
fact #148 notification-threshold preference — 2026-08-06).

**Exploratory content search (human/agent review only — never auto-add):**

```sql
SELECT fact_id, content, category, tags FROM facts
WHERE content LIKE '%keyword%'
AND category IN ('user_pref','project','tool')
AND content NOT LIKE '%MEMORY SYSTEM%' AND content NOT LIKE '%Task lookup%'
AND content NOT LIKE '%Master task list%' AND content NOT LIKE '%When user says%'
LIMIT 30;
```

After any exploratory hit list, still reject before writing todo.md:

- ends with `?`
- starts with `i want` / `i prefer` / `please` / `can you`
- meta/system rules and lookup patterns
- length > ~280 chars unless it is a clearly titled commitment

**Cross-check kanban IDs in todo.md:**

```bash
# Prefer 6+ hex chars so Vault_01 does not false-match as t_01
grep -oE 't_[a-f0-9]{6,}' ~/Vault_01/raw/todo.md | sort -u
hermes kanban --board life list | grep -oE 't_[a-f0-9]{6,}' | sort -u
```

## Master task list maintain script

Canonical path (cron `master-task-list-maintainer`):

```bash
python3 ~/.hermes/scripts/master_task_list.py maintain ~/Vault_01/raw/todo.md
```

- JSON stdout: `changed`, `added`, `completed`, `cancelled`, `errors`, `counts`
- `changed` false + empty `errors` → cron replies `[SILENT]`
- Last-sync stamp alone is not a Telegram-worthy change
- If script missing: recreate from skill contract; do not idle-timeout on search

Governing skill for in-session adds: `master-task-list` (user-owned — run
`hermes curator adopt master-task-list` before autonomous patches).

## Cron-Mode Notes

- Always use `terminal` with inline `sqlite3` command — do NOT use `execute_code`
- Use `python3 -c "import sqlite3; ..."` as alternative for complex queries
- Keep queries fast (< 1 second) to avoid timeout
- Capture output to disk for large result sets, then read with `read_file`

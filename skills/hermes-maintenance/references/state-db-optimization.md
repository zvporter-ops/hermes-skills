# State.db Optimization — Reference

---

## Steady-state truth (read first)

`auto_prune: true` alone does NOT keep the DB small: with it enabled, state.db regrew from ~550MB (84K messages) to 830MB / 161K messages within two months — mega-sessions (10+ hour runs, millions of tokens) regenerate bloat faster than pruning removes it. Treat 800MB as the re-run trigger, not as an achieved steady state.

## What the optimization does

- Rebuilds the FTS (full-text search) index into the compact v23 external-content layout
- Reclaims duplicate message content that the old layout stored
- VACUUMs at the end to return freed pages to the OS
- Safe to interrupt and resume — tracks progress internally
- Result scale: ~50% reduction (1.14GB → 552MB measured on an 84K-message DB)

## Commands

```bash
# Enable auto-prune (config update; helps but does not cap growth)
hermes config set sessions.auto_prune true

# Stop gateway (exclusive DB access required)
hermes gateway stop

# Run optimization (requires --yes for non-interactive)
hermes sessions optimize-storage --yes

# Restart gateway + verify it is up
hermes gateway run --replace &
ps aux | grep hermes.*gateway | grep -v grep

# Verify compaction landed (read-only; row counts before/after)
sqlite3 "file:$HOME/.hermes/state.db?mode=ro" "SELECT COUNT(*) FROM sessions; SELECT COUNT(*) FROM messages;"
ls -la ~/.hermes/state.db*
```

## Key learnings

1. `--yes` is **required** for non-interactive runs — the confirmation prompt blocks automated runs.
2. `patch` is **blocked** on `config.yaml` — use `hermes config set` for config changes.
3. Gateway **must be stopped** first — otherwise the DB lock fails or risks corruption.
4. Budget ~5–10 min of gateway downtime on large DBs (84K+ messages); run it as one backgrounded sequence with a generous timeout — an interrupted mid-run VACUUM means re-checking the WAL sidecars before restarting the gateway.
5. A default-timeout shell call can interrupt the run mid-VACUUM; measure and report actual downtime.
6. Bloated state.db announces itself as `database is locked` / `SQLite handle is dead` errors — concurrent processes queue on the write lock once the DB passes thousands of sessions. Those errors are the symptom; the bloat is the cause.

## When to re-run

- `hermes doctor` reports `state.db is large`, or state.db exceeds 800MB
- Clusters of "database is locked" errors in errors.log
- FTS search becomes noticeably slow
- After major session cleanup or migration

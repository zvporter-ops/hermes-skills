# User feedback signals → required behavior

Captured from Spark/Qwen failure recovery session (2026-07-22) and diagnosis chat.

## Explicit corrections

| User signal | Required agent behavior |
|-------------|-------------------------|
| "not getting a lot of feedback" / "more feedback while you're doing" / "especially when you finish a task" | 1-line status after each tool batch; DONE with evidence when a ticket finishes |
| "in parallel" called out / "fix the feedback first" / "ok stop. fix the feedback first." | Drop other tracks. Serial only. No "also in parallel". |
| "did you do it?" / "where is it saved" (repeated) | Answer from filesystem/tool state only. Path or BLOCKED. Never another promise. |
| Silence → `?` / `well?` | Immediate scoreboard of real state; never re-announce intent |
| "you're still using jargon" / "impossible for me to understand" | Rewrite the whole passage (not just the last line) in plain human words, one item per paragraph; name the action and the choice, never the internal machinery that produced it |
| Primary is nous/grok after local fail | Treat as intentional diagnose mode, not misconfig |

## Preference alignment (already global for this user)

- Plain language, no filler ("would you like me to…", "honest")
- CLI-first, evidence/path over narrative
- Batch when actually parallelizable; serial when user is steering mid-flight

## Notify preference (stated, not yet implemented that session)

- Jobs expected longer than ~10 minutes should complete-notify via Telegram
- Prefer Hermes native: bg `notify_on_complete`, kanban notify-subscribe, cron `deliver: telegram`

## Time-cost alarms ("why is this taking so long", repeated)

These are first-class workflow corrections, not requests for an explanation. A user measuring your elapsed time against the artifact they asked for means the allocation is wrong. Required behavior on the *first* such ping, and absolutely on a repeat:

1. **Stop iterating on tooling.** No more harness edits, no re-runs of your own checker, no new probes "to be sure".
2. **One measurement probe, then ship.** Name what is missing with a single check (file list, grep, existence test), then write the deliverable itself.
3. **Answer with the artifact + a corrections ledger**, not with a process story. If verification forced real fixes, list them as what-was-wrong → what-the-measurement-showed; that is the legible proof the time bought something. Burying them under "21/21 passed" reads as celebrating your scaffolding.
4. **No self-flagellation, no confessional tone** — plain facts ("the count was 163, I had written 106"). The user wants the artifact and an honest defect list, not an emotional arc.

Root cause pattern to pre-empt: treating a *self-invented* gate ("every quote must verbatim-match", "every named entity needs a safety annotation") as if it were the user's requirement, then grinding for hours to satisfy it. An invented gate is a hypothesis you hold at the *user's* cost: ship, verify once, and promote a gate into a standing checklist only after it has actually caught a defect — a gate that never fires was decoration and its iteration was pure overhead.



Caught when `web_extract` was pointed at a dead local proxy and the agent reached for `curl` — user corrected: "you should be using browser use."

- One tool's configured provider failing is a **provider** problem, not a **capability** problem. Try the sibling tool that owns the same capability before dropping to a shell primitive: `web_extract` down → `browser_exec` (`new_tab` + `js("document.body.innerText")`); browser down → `web_extract`; `web_search` (Tavily) usually still works when extract is broken. Reach for `curl`/`terminal` only after both semantic tools are exhausted, and say why.
- Diagnose the provider before working around it: `config.yaml` `web.search_backend` / `web.extract_backend` name the provider; an `http://127.0.0.1:<port>` extract_backend with nothing listening = stale leftover, the fix is pointing it at a real provider, not scripting around it.
- Config files under `~/.hermes/` are **write-protected** — `patch`/`write_file` on `config.yaml` are refused by design ("cannot modify security-sensitive configuration"). Do not retry the write; tell the user the exact key/value to change and that it needs a session restart (config is read at boot). Use this path, don't fight it.
- `cmd; echo "exit=$?"` after a pipe reports the **last stage of the pipeline** (`tail`'s status, not the script's). For exit-code evidence run the command unpiped, or set `set -o pipefail` and check `PIPESTATUS`. Otherwise every "verified" run in your log is unverifiable.
- "Did you actually run the full pipeline?" asked **twice** = your first answer asserted completeness on a partial run. Answer completeness only from the stage ledger with per-stage evidence, and when a stage is held say BLOCKED with that stage named (see `transcript-analysis-pipeline` completeness gate).
- `browser_exec` gotchas that cost retries: helpers are pre-imported (a `from browser import *` line raises ModuleNotFoundError); `js()` chokes on a `.slice()`/`.substring()` under an arrow wrapper with `TypeError: unhashable type: 'slice'` — return the full string and slice it in Python host-side; a tab can go stale (empty body, `url=="{}"`) — recover with `ensure_real_tab()` and re-read with fresh defs.

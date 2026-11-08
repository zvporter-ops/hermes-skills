# Cron Fleet Audit (review ALL scheduled jobs)

For "review all the cron jobs" / "why is my cron a mess" — a whole-fleet pass,
not a single-job debug. Work from live scheduler state; prior chat context is
unreliable (session search can miss the earlier review, so rebuild the
inventory rather than trusting a summary).

## Procedure

1. **Inventory from the source of truth.** Parse `~/.hermes/cron/jobs.json`
   (`["jobs"]`) with Python and print id, name, schedule, `no_agent`, `script`,
   `last_status`, `deliver`. Count active-agent vs active-script vs paused —
   that ratio is the headline finding.
2. **Run `hermes cron doctor`.** It surfaces late/catch-up fires, failed last
   runs, and stale warnings. Late fires of a few minutes are scheduler
   contention, not job logic — separate them from real failures.
3. **Read incidents and executions.** `~/.hermes/cron/executions.db` →
   `executions.delivery_outcome`; check the incidents table for open alerts.
   A run can be `completed` while delivery `failed`.
4. **Check script executability.** Any job whose `script` lacks the exec bit
   fails with a permission error that reads like a logic bug:
   `chmod +x` every referenced script in `~/.hermes/scripts/`, including
   `.py` ones invoked directly.
5. **Smoke each converted/suspect wrapper** with a real run and read stdout —
   silent is only correct if silence is the designed no-op.
6. **Record findings to disk** before writing the summary: a `findings.md`
   with the fleet table, root-cause patterns, fixes applied, and an explicit
   open-decisions list; plus `state.json` + `plan.md` under
   `.agent-state/<task-id>/` so a resumed session reads files, not memory.

## Agent-vs-script decision table

| Job shape | Verdict |
|---|---|
| Runs one fixed command / script sequence | `no_agent` script |
| Deterministic monitor (probe → alert on change) | `no_agent` script |
| Queue drain / backfill / maintenance pass | `no_agent` script |
| Needs `web_extract` / browser / judgment per item | agent (keep) |
| Needs a monitor-change block + queue file pick | agent (keep, `monitor`) |
| Research, model comparison, synthesis | agent (keep) |
| Agent that only shells out to one script | `no_agent` — the agent is pure overhead |

An agent wrapper around a deterministic script buys nothing and pays the full
model-latency and interruption cost. Convert those first; they are the bulk of
"interrupted while waiting for model response" failures.

## Dual / overlapping job assessment

Two jobs covering the same ground is not automatically a bug — decide per pair:

- **Intentional redundancy** (a fast probe plus a slower independent watchdog,
  different state files): keep both, and say so explicitly in the findings so a
  later audit does not "fix" it.
- **Same output, different depth** (a deterministic digest plus an agent pass
  that adds follow-ups/drafts): keep both until the agent pass can be scripted
  against its rules file.
- **Superseded**: a paused job whose function moved into a newer script — mark
  for removal, do not resume it to "tidy up".

Never re-enable a paused job during an audit without an explicit user request;
list them with a recommendation instead.

## Common root causes to name

- Agent-in-cron + slow/flaky model → `Operation interrupted: waiting for model
  response (~Ns)`; the job never finishes a turn.
- Gateway restart windows → `GatewayUnavailableError: Gateway starting:
  deadline` for everything scheduled in that minute.
- Wall-clock caps on long pipelines → 3600s script timeouts; split the job.
- `last_status: ok` masking undelivered or fabricated content.
- Prompt/script drift on endpoints, ports, and paths.

## Output shape

Deliver: fleet table (class / count / notes), root causes with mechanism, fixes
actually applied with evidence, then an explicit numbered open-decisions list
for the user. State the fixes that landed, not the ones you intend to make — a
review that ends in intentions is not a review.

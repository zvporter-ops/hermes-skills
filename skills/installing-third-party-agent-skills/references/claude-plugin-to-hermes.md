# Porting a Claude Code plugin to Hermes

Claude plugins ship slash commands, subagent definitions (`agents/*.md`), a
`hooks.json`, and a marketplace manifest. On Hermes three of those four have a
native analogue and one has none. Port in this order and verify each step with a
command, not a README claim.

## 1. Slash commands — free, verify anyway

Installed skills auto-register as `/name` (`agent/skill_commands.py:scan_skill_commands`),
so `/plugin install` is unnecessary: copy the plugin's `skills/` tree into
`~/.hermes/skills/<pack>/skills/` and every skill becomes a command. A name that
collides with a built-in is skipped (loadable only via `/skill <name>`). Verify:

```
hermes skills list | grep <pack>
<hermes venv python> -c "from agent.skill_commands import get_skill_commands; print(sorted(k for k in get_skill_commands() if '<pack>' in k))"
```

Trailing text after the command arrives as a **User instruction** block, not as
`$ARGUMENTS` — rewrite the skill's argument handling accordingly.

## 2. Skills must be real directories, nested like the plugin

Two separate traps:

- Hermes scans with `Path.rglob("SKILL.md")`; on Python ≤3.12 that does not
descend into symlinked directories. A pack installed by symlinking its skills
folder registers **zero** skills. Copy with `cp -RL`.
- Bundled scripts resolve their plugin root as `resolve(__dirname, '../..')`.
So the copied skill must sit at `<pluginRoot>/skills/<name>/` and `<pluginRoot>`
must contain `package.json`, `packages/`, `agents/`, `node_modules/` (symlinks to
the clone are fine). A flatter layout resolves to `~/.hermes/skills` and every
script dies with `ERR_MODULE_NOT_FOUND`.

## 3. Subagents — `delegate_task`, not the Task tool

`agents/*.md` are prompt payloads, not runnable. Emit each one behind a tool-mapping
preamble and pass it as `delegate_task(context=...)`, with `toolsets=["terminal","files"]`.
State plainly that children cannot delegate further. A small CLI
(`myport.py agent <name>`) that prints preamble + definition keeps the skill text
short and the mapping in one place.

## 4. Hooks — only `pre_llm_call` can inject

`post_tool_call` and `on_session_start` fire, but `invoke_hook(...)`'s return value is
discarded for them: a hook that prints `{"context": ...}` there is a no-op. Port any
Claude `PostToolUse` / `SessionStart` context injection to `pre_llm_call`, and
gate it yourself (marker file keyed by session + the state that triggers it) so it
speaks once instead of every turn.

Hooks also run with **`cwd = HERMES_HOME`**, not the user's project (verified in the
payload: `"cwd": "/Users/<user>/.hermes"`). Claude hooks that detect a project from
cwd silently never fire. Keep a registry file that the pack's own CLI touches, and
resolve the project from it, falling back to the payload cwd only when it really is
a project directory.

Resolve that registry by *what the directory contains*, not by recency alone. A
resolver that takes the highest `last_seen` among entries whose path merely exists
lets a stray entry — a directory that was never a project, a deleted fixture, a
single hook fire from `HERMES_HOME` — win the lookup; its config file is absent, the
gate reads that as `autoUpdate: false`, and every later reminder is a silent no-op
while `status` still reports stale. Filter both the resolver and the registry-write
path on "holds the pack's data dir" (`.ua/`, `.graphify/`, whatever the pack writes),
and pin it with a regression check: plant a newer decoy entry with no data dir, then
assert the real project still resolves and the decoy's path never appears in the
injected text.

Registration is `hermes config set hooks.pre_llm_call '[{"command":"...","timeout":20}]'`
(never hand-edit `config.yaml`), then one `hermes --accept-hooks -z "ok"` run to
write `~/.hermes/shell-hooks-allowlist.json`. `hermes hooks doctor` is the verifier:
it reports allowlist state, mtime drift, and a synthetic run.

Keep the hook script a thin delegator (`exec python3 …/ua.py hook-context`) and put
every rule in the CLI it calls. Doctor keys its approval on the script's mtime, so
editing the script means re-approving the hook while editing the CLI does not —
after a CLI-only change, re-run doctor and require "script unchanged since approval"
plus a clean synthetic run.

## 5. MCP servers

`hermes mcp add <name> --command node --args <bin.mjs>`; it connects and lists tools
before saving. The tool-enable prompt is interactive and **self-cancels** under a
non-interactive shell — pipe `Y` into it (`printf 'Y\n' | hermes mcp add ...`) or the
server is never saved. Verify with `hermes mcp list` and `hermes mcp test <name>`.

## 6. Verify by exercising, not by listing

End-to-end proof for a code-graph pack: run the deterministic phases on a tiny
project (scan → batches → merge → fingerprints), confirm the validator reports zero
issues, then serve the dashboard and `curl` both `/` and the graph endpoint with the
token from its log. For hooks, make the triggering state real (a commit that moves
HEAD past the stored graph commit) **and prove the note reaches the model**, not merely
that the script prints it. Run a headless session inside the fixture project:

```
hermes -z "If a note starting with [<marker>] appears anywhere in your context, reply
          with exactly NOTE_SEEN and nothing else. Do not run any commands."
```

and require `NOTE_SEEN` in stdout. Hooks fire with `cwd = HERMES_HOME`, so this exercises
the same registry path a real session uses. A sentinel echo is the only unambiguous
signal: asking whether the agent "acted on the note" reads green when it performed the
follow-up without ever quoting it, and red when it did neither. Keep the action-path
check as a second, separate assertion (the pack's meta advanced to HEAD).

Fixture runs that write the pack's registry and marker state must back up and restore
them (`reg_backup = REG.read_text()` … `REG.write_text(reg_backup)` in `finally`) and
sweep the `*.stale-warned` markers the run created. Skip that and the test project
outlives the harness: later sessions resolve notes against a deleted directory and the
user's real project list carries a phantom entry.

## 7. Injecting an adapter block into ported skills

Ported skills carry `agents/` references and other-harness tool names Hermes cannot
honour. Rewrite them with a marker-delimited block (`HERMES-ADAPTER:BEGIN` / `:END`)
written by one `patch_skills.py` that strips any existing block before appending the new
one. Verify idempotency rather than assuming it: hash every `SKILL.md`, run the patcher
twice, and require the digest unchanged (`before == mid == after`) plus exactly one BEGIN
marker per file. A patcher that appends without stripping accumulates blank lines and
duplicated preambles on every re-run, and the drift is invisible in a diff read once.
Keep the block small — a tool-mapping line and a pointer to the pack's CLI — because it
loads on every activation of every skill in the pack.

## 8. Running the pack on a real repo (lessons from a 35-file full analysis)

A fixture proves the plumbing; a real repo proves the pipeline. Things that only show up
at real-repo scale:

- **Phase 1 must produce `importMap`.** `scan-project.mjs` writes files + stats only. If
  you skip the project-scanner agent's `extract-import-map.mjs` merge, every batch gets
  empty `batchImportData`, analyzers emit no cross-file imports, and merge reports
  "Recovered 0 imports edges" while still exiting 0. Check
  `len(scan-result.json["importMap"])` and that some values are non-empty before
  batching.
- **The driver's `finalize` does not save the graph.** It builds fingerprints, writes
  `meta.json`, and trashes `intermediate/`. `knowledge-graph.json` must be written
  *before* it, or the run reports success while the old graph stays on disk and `meta`
  now claims a commit the graph never saw.
- **The reviewer is read-only by design** (all counters zero). Its `recommendedFixes`
  are a plan, not an edit: apply the ones you can ground in source yourself, then re-run
  the inline validator — the graph must still show 0 issues, 0 dangling, 0 duplicates.
- **Order the LLM phases by dependency, not by phase number.** Architecture → tour (tour
  needs layers). Assemble-review is independent of architecture, so it can run beside it.
- **Wall clock is dominated by subagents.** Six file-analyzer children on a 35-file repo
  took ~45–50 min each; they run in parallel, so dispatch every batch in one
  `delegate_task` call rather than strictly honouring a "5 concurrent" hint.
- **HEAD can move under you.** Re-read `git rev-parse HEAD` at save time, diff it against
  the Phase 0 hash, and confirm the analyzed content still matches (line counts of the
  changed files) instead of stamping the stale hash into `meta.json`.

### Diagnosing the dashboard's rendering, headlessly

The browser tool refuses `127.0.0.1` ("private or internal address"), so a locally served
dashboard cannot be inspected through it. Drive Playwright against the user's installed
Chromium instead: `chromium.launch(executable_path="/Applications/Brave Browser.app/
Contents/MacOS/Brave Browser", headless=True)`. Seed `localStorage` in an init script to
dismiss first-visit overlays, otherwise screenshots are a modal, not the canvas.

Do not trust a screenshot alone for "is it visible". Read computed styles off the live
DOM (panel background vs node fill, mask fill/stroke, bounding rects, overlap with the
attribution watermark) and then sample pixels of the cropped region with PIL — a panel
that renders with 1.1:1 contrast looks like an empty square to both the eye and the
vision model, and a stroke can be present in CSS while painting zero pixels. SVG strokes
inside a minimap scale with its `viewBox` (thousands of user units mapped onto ~200px),
so `stroke-width: 2` paints a fraction of a pixel; `vector-effect: non-scaling-stroke` is
the fix. Verify the production bundle separately (`grep` the built CSS for the new rule)
and rebuild `dist/` after any source patch, then keep the diff as a patch file under the
port's `patches/` so a `git pull` can re-apply it.

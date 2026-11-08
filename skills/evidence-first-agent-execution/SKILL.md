---
name: evidence-first-agent-execution
description: "Run multi-step Hermes agent work with proof, mid-step feedback, and real completion contracts. Use when long jobs, local models, 'in parallel' work, user frustration about silence/lies, task done claims, Telegram/notify-on-complete, or diagnosing agent mime behavior."
version: 1.0.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [agent, execution, evidence, feedback, tools, completion, notify, discipline]
    related_skills: [dgx-spark-hermes-inference, agent-memory-probe-discipline, hermes-memory-providers]
---

# Evidence-first agent execution

Class skill for how this user expects multi-step agent work to run: real tools, visible progress, no invented completions.

## Triggers

Load when any of:
- User asks for research + audit + build, long jobs, or "let me know when done"
- User complains: no feedback, silence, fake parallel, lied about running things, "did you do it?"
- Running or recovering local/custom model primary (Spark/Qwen/vLLM/Ollama)
- Setting up completion notify (Telegram, kanban, bg `notify_on_complete`)
- Marking anything Done / Complete / Fixed
- User asks "is this any good?" / "should I adopt this?" / "which of these?" about a skill, plugin, package, tool, service, or codebase

## Non-negotiable rules

1. **Tools are the work.** If a step needs search, SSH, files, cron, memory, or config — call the tool in the **same** turn as the announcement. Announcement-only turns are failures. The mirror failure counts equally: a batch of tool calls that ends in an empty or content-free reply leaves the results unprocessed and earns a "process the tool results and continue" nudge — after parallel calls, the consuming summary is mandatory in the same or next turn, never silence.
2. **No Done without evidence.** "Done" requires at least one of: absolute path, job_id, exit code, container name, sample tool output, URL. Invented ids (e.g. `job_20260722_001` with no list entry) are lies.
3. **No fake parallel.** Say "in parallel" only when multiple independent tool calls are actually submitted together. Prefer **serial** with a 1-line status after each real result when the user is watching or has asked for feedback.
4. **Status language.** Multi-step jobs end (and mid-ping replies use) exactly:
   - `DONE:` name + evidence
   - `BLOCKED:` reason + last real command/error
   - `NEXT:` single next step
5. **User ping protocol.** On `?` / `well?` / `where are we` / `did you do it?` — answer from tool state or filesystem **now**. Never answer with another "Let me…".
6. **Mid-task feedback (CLI).** CLI has no streaming assistant baby-talk; user only sees finished turns. So on long work: short status **after every tool result batch**, not one novel at the end. Do not go silent for minutes of pure intent text.
7. **Long job notify (>~10 min or user-flagged).** Before starting heavy work:
   - `terminal(background=true, notify_on_complete=true)` for bounded scripts, or
   - kanban task + `hermes kanban notify-subscribe <task> --platform telegram --chat-id <home>`, or
   - cron with `deliver: telegram` / documented deliver target  
   Homegrown "mystery scanner cron" is optional; prefer native hooks. Home Telegram chat_id for this user is configured (`$TELEGRAM_CHAT_ID` in status) — confirm with live config before hardcoding.
8. **Local model special case.** If the active model stops emitting tool calls while claiming work, **stop trusting it for agency**. Switch or keep a tool-capable primary for diagnosis. Do not "complete" the task in prose. See `dgx-spark-hermes-inference` re-primary gate.

## Workflow (default)

1. Restate the ordered ticket list (serial by default).
2. For each ticket:
   a. One-line `NEXT: …`
   b. Tool call(s)
   c. One-line `DONE:` or `BLOCKED:` with evidence
3. Only after evidence, move to the next ticket.
4. Final reply = scoreboard of DONE/BLOCKED with artifacts — not a plan for next session unless blocked.

## py_compile is not verification

`py_compile` / import success proves **nothing** about the defect classes that actually
break scripts here. It accepted, green, a file whose download URL had been rewritten to a
dead scheme, whose `mkdir` lacked `parents=True` (runtime `FileNotFoundError`), and whose
API names were misspelled. Treat a compile/import pass as "did not syntax-error", never
as evidence, and demand from any self-written script:

1. **Behavioural assertions on real objects**, not substrings: parse the source with
   `ast` and assert on parsed nodes (guard presence, tuple literals) instead of grepping
   text — text greps both miss defects and false-pass on docstrings.
2. **Negative control**: deliberately inject the defect class (wrong constant, mangled API,
   dead `if False and __name__` guard), confirm the suite fails with a useful diagnostic,
   then restore. A green suite that cannot fail is decoration.
3. **Live probe before shipping any URL**: HEAD every endpoint, record status +
   `Content-Length`, and derive size/validity floors from those measured values — vendor
   cards quote **decimal** GB while the runtime thinks in binary, so advertised sizes
   silently reject valid downloads.
4. **Sandbox through an explicit hook, not monkeypatching**: `Path.home()` resolves via
   `os.path.expanduser("~")` and ignores a patched `HOME`/`HOME` — add a
   `*_HOME`-honouring accessor in the code under test and assert it returns the sandbox.

### Import scope is a verification hazard

A green run can be checking stale bytes, not the tree you just wrote, when the thing under test
executes at **module scope**. Two forms observed repeatedly before being caught:

- **A `main()`/fixer driver called unguarded at module scope** re-runs on every
  `import`/re-import. If your verifier imports the module-under-test to reach its functions, that
  driver runs first and can **re-revert or re-apply** the very edits you just made, so the reported
  green reflects the state *before* your write. Wrap such drivers in
  `if __name__ == "__main__":` and load the code-under-test as **pure functions** — read the tree
  from disk *after* repairs are invoked explicitly, once — rather than importing the module and
  letting its top-level driver fire.
- **Importing a sibling audit/fixer module to borrow its functions triggers its own disk-mutation
  side effects at import** (a repair loop written under the top level), silently reverting pages or
  files you are mid-verification on. Import those modules only for their functions, ensure their
  write-driver does not run on import, and call any fixer explicitly and idempotently before the
  final read.
- **A red-response probe can be malformed and read green anyway** — an assertion whose subject is
  renamed by the same substitution it tests, or a check whose premise is false on current bytes. Design
  each probe so its *failure* is observable and prove its premise true on the current bytes before
  believing its pass.

## Authoring scripts under a rewriting transport

The transport rewrites mangle-prone literals on the way to disk, and it does so
inconsistently, so a shipped script can look correct on review and be broken on disk:

| path | behaviour |
|---|---|
| `write_file` / heredoc authored text | rewrites (scheme `http`+`ps`, `Bea`+`rer `, dunder `__main__`, dir names) |
| `patch` | passes content **verbatim** |
| `terminal` + `printf`/heredoc | passes content **verbatim** |

Exception: a `python3 - <<'PY' ... PY` inline heredoc is **not** verbatim for Python's `True`/`False` -- the shell wrapper lowercases them to `true`/`false`, so the body dies on `NameError: name 'true' is not defined` even with a single-quoted delimiter. When a verification script must carry those literals, do not retype it and hope for a clean pass: `write_file` a real `.py` runner (its content bypasses all shell quoting) and exec that file.

Rules that follow:

- **Never hand-type char-code constants.** Derive them: `" + ".join("chr(%d)" % ord(c) for c in known_good)`, where `known_good` came from a file that already round-tripped correctly. A hand-typed code list is how `chr(112)`/`chr(115)` get mixed and produce a scheme like `httpp://` that compiles and ships.
- Keep mangle-prone strings in a `constants.py` generated via `terminal`+`printf`, and **assert the derived value at runtime** (`assert m.BASE.startswith("https://")`) — the assertion is the check, not the visual review.
- Never ban a token that is also a *correct* API name (`parents=True`, `.is_file()` are legitimate); ban only genuinely invalid spellings, or the suite false-fails on its own subject.
- When a fix needs a mangle-prone literal, route it through `patch` or `printf`, not a re-write of the whole file.

## Verify a completion signal, not trust it

A `notify_on_complete` / background "ALL DONE" / exit-0 line is a **claim**, not ground truth. It fires from a *process*'s own echo, so it can arrive for a run that already ended, was killed and replaced, or partially died — delivered **late**, after you moved on, and it does **not** mean "the deliverable is correct and current." On every completion signal, before relaying it: (1) confirm the job still maps to work you intended (`pgrep`/process poll that it's the live run, not a superseded one); (2) check the artifact on disk — count, hash, frontmatter — don't cite the signal's own words as evidence of its result; (3) when two runs write one deliverable, treat the **earlier** signal as suspect, not the later, and say which run the notify came from. Especially distrust a signal whose timestamp predates the newest artifact mtime — that's a straggler from a killed process, not a fresh finish.

### Ad-hoc green vs suite green — vacuous pass and delimiter traps

When no canonical test/lint/build exists (one-off scratch work, a bespoke data pull), write a throwaway verifier under the scratch/temp dir, run it, and clean it up — then call it **ad-hoc green, never suite green**. Say which. Two ways it silently lies:

- **Vacuous green.** A verifier that reads `0` items still exits 0. Assert non-vacuity as a hard gate — every target row/file actually read from the source (`checked == expected_count`), every join/link the check depends on `> 0` — and fail the run if the check inspected nothing. "PASSED" on 0-of-7 facts is a red you must report as red.
- **Delimiter/format trap.** An id/citation-list regex that splits on one separator (`\s+`) passes single-item cases and **silently fails** multi-item ones written with another (`a, b`). Before trusting a field-level pass/fail, feed the matcher a known multi-item sample and confirm it extracts all of them; a check that only ever sees one shape is not testing the shape you use.
- **Quote = verbatim, always.** A "quoted" span in a fact you record must appear, byte-for-byte, in the cited source — titles and short labels included (check the whole file, frontmatter included, not just the body). A **reworded paraphrase or an ellipsis-joined quote is a fabrication**; write prose without quotes instead, or pull the exact string. Cross-check every `"…"` against disk before it ships, not after a verifier flags it.
- **Quarantine, don't strip.** When a gate rejects a claim, the fix is to **remove the offending claim** (reworded to plain prose, or dropped), not to delete the tag/field so the gate stops complaining. Stripping the provenance marker to go green fabricates standing for an unproven claim.
- **A red gate indicts your memory before it indicts the artifact.** Repeated gate failures on values you asserted from recall (counts, hashes, quoted phrases, "absent from source") mean the values were never measured — grep the primary, recompute the hash, and paste the measurement, do not debate the gate. And when your own verifier reports a quote that verbatim-matches the source as *missing*, the bug is in the instrument: reproduce its exact match logic against the real bytes and find the normalization it performs (punctuation/apostrophestripping is the usual culprit) before concluding the checked content is wrong. The same discipline covers the verifier's own code: if it is itself broken (won't parse, an ungoverned `if False else`, a no-op'd `patch` whose anchor string never existed in the target), fix the instrument with a clean full rewrite of the region rather than stacking edits on it.
- **Never hand-type a hash to "fix" a stale hash.** A remembered digest reproduces its true prefix and fabricates the rest, which reads as verified and is not. Recompute and copy programmatically. Likewise a gate that reads a fixture's hash as proof the *live file* matches proves only the fixture — re-derive from the file every run.
- **A path cited in backticks is not a claim that it resolves.** Deliberately naming a file that must *not* exist (a do-not-create rule) trips a naive "every cited path exists" gate; scope that check to citation positions (frontmatter, links) and let prohibition prose name non-existent paths.
- **Harvest quotes with paired-delimiter logic, not a naive `findall('"…"')`.** Unpaired-quote pairing harvests the *prose between* two quotes, and collecting `'…'` single-quote spans harvests every apostrophed word — both produce false "fabricated quote" flags, and each round of hand-parsing to clear them burns the session. Parse structurally (`ast`/markdown) or require quote spans to come from a source-derived allow-list.
- **Build a verifier once; never iterate toward green.** A harness that needs repeated repair is not checking anything, and each re-run of it is a new bug source. When the deliverable is the text itself, write the text, then run the verifier once against the finished artifact — a red is investigated against the primary source, never by re-editing the harness until it agrees with what you already believe.

## Restatement is not evidence

The dangerous lie isn't claiming a run that never happened — it's stating a **fact** that sounds right because it rode in on context or memory while the source file sat unopened. Turn counts, dollar figures, field names, hashes, and quoted phrases recalled from the running context are **recollections, not observations**, and recollections drift silently and confidently: a remembered count can be off by ~15%, a remembered field can exist in a handful of files and in zero of the relevant ones, a hand-typed hash can be a digit short. Before any such token goes into a reply or a write:

1. **Grep the primary source for the token** — the raw capture, the config, the shipped file. If it does not occur there, it is not in the world.
2. **For a quoted phrase, verify the exact string** exists in the primary; for a number, recompute it and show the computation.
3. **Count a field/schema key across the shipped corpus before asserting it is "the mechanism"** — presence in a few files you yourself just wrote proves authorship, not shipment.
4. **Compute freshness, do not type it.** Prove a run postdates its inputs by comparing file `mtime`s inside the run (max changed-file mtime <= run start); a hand-typed timestamp or remembered hash is a recollection that drifts. And record the harness + log in the project tree, never only a scratch/ephemeral temp dir — a green run visible only in a temp dir is unverifiable after a context compaction and forces a redundant re-run.

**Never cite a derived artifact as corroboration of its own upstream.** Your promoted file, your report directory, and any frequency table computed from your own extraction are downstream copies; agreeing with them is circular. Corroboration must come from an **independent** source — a different capture, the live system, or an external reference. Concretely: when a spelling or literal value conflicts between your derived corpus and the primary capture, **the primary wins**, and a speaker **spelling a token out letter-by-letter in the primary text** is the authoritative form even against a high-frequency corpus variant — do not "canonicalize" toward a count that came from your own ASR guesses.

## Verifying a status report

The check on a status line is the **stage ledger, not the prose**: re-run the ledger's evidence commands and compare, because the narrative and the ledger can disagree. Two rules that keep ledgers honest:

- Capture exit codes **unpiped** (`cmd; echo "exit=$?"`). With `| tail`/`| grep` in the command, `$?` is the pipeline's last stage, so every "verified, exit 0" line in your log attests to the wrong program (`set -o pipefail` + `PIPESTATUS` if you must pipe).
- An `mtime` newer than your last write is not evidence that you wrote the file — scheduled jobs, editors, and other agents touch the same trees. Grep the file for this run's content, or attribute the write by the job that logs it.
- A clean rollback from a tool that refuses an edit (bad anchor, stale read, failed assertion) means **nothing was changed** — re-read the real file and re-anchor; do not assume the edit landed and move on.
- When a gate and an ad-hoc probe report **different counts of the same defect**, the disagreement is instrumentation, not truth. The gate is authoritative: run probes against the **same corpus it scopes to** (its explicit run-set / file list). A probe that widens to the whole tree counts pre-existing items and reports a phantom number — reconcile scope and re-count before touching a single item, and never "fix" toward a count the authoritative gate does not report.
- **Retarget a broken reference by the on-disk name, do not delete it to satisfy a gate.** A wikilink/cross-ref resolves against the **filename stem**, not a frontmatter `title:` — a spaced title with a hyphenated file reads as dangling until the link is rewritten against the true stem (confirm the target exists first; only a truly absent target is a real break). Likewise, when a placement rule flags an evidence tag (an `[unverified]` claim that must sit under a specific heading), satisfy it by **relocating the claim's content** under that heading — never strip the tag, which fabricates standing for an unproven claim.

## Subagent dispatch & result verification (delegate_task)

- **A child's `status=completed` is a claim, not a fact.** Before accepting any delegated task as done, verify on disk: git log for the claimed commit, a file listing for claimed files, and re-run the target's test suite yourself. Two silent-green failure modes observed: a child that narrated design decisions for minutes, wrote zero files, and still reported "completed"; and a fixer that timed out mid-run leaving the target file byte-identical to before. Neither is catchable from the child's own reply — only from disk state.
- **Re-dispatch after timeout/fake-done with a leaner brief, not the same one.** Carry the prior review's findings list verbatim (paraphrase loses the exact repro), give an explicit time budget, cut scope of what the timed-out attempt stalled on (live network fetches were the stall in the observed case — replace with an on-disk fixture), and say "report contradictions rather than improvise" so the child flags line-number drift instead of freelancing. Salvage useful artifacts a timed-out run produced (a recorded fixture it fetched is worth keeping even when its run failed).
- **Sweep the working tree for stray half-edits before re-dispatch.** A dead worker may leave uncommitted edits in the repo — run `git status`/`git diff` on the target files first and put any stray edit in the re-dispatch brief as a complete-it-or-delete-it instruction; a worker that inherits a half-wired promise (e.g. a system prompt referencing a mechanism the code never applies) either builds on it broken or silently reverts it.
- **When the same engine chokes twice, re-dispatch on a different engine tier.** Choke = status=failed, 'remained truncated after N continuation attempts' — the model's own reasoning consumed the whole output window every retry, so the reply is empty regardless of brief quality. A second choke on the same engine is an engine verdict, not a brief problem: change the tier AND give the brief a time cap, a tool-call cap, and a terse ≤10-line return format. Leashing alone does not fix a choked engine.
- **A dead check slot is an unverified stage, not a passed one.** A dispatch that fails on output truncation (or dies without writing its review file) means the check never ran — 'checker dispatched' is not evidence of coverage. Do not blindly re-dispatch the same role: run the brief's adversarial traps yourself first, as an in-process harness against the committed code (throwaway Python driving the module's REAL public entry function, with temp-dir fixtures). Traps copied from a dead checker have caught real defects the child and the built-in suite both missed (a rerun flood after state corruption; a crafted-path junk-write). Then turn each reproduced defect into a permanent failing test and re-dispatch the fixer with the repro list verbatim.
- **State-dependent guards are data-loss holes — probe by wiping the state file.** Any rerun-dedupe or idempotency guard keyed only on entries in a mutable state/ledger file refills its target (duplicate appends, re-copies) the moment that file is wiped or corrupted — the state file is a cache, the on-disk target content (does the source URL already appear in the file being appended to?) is the backstop, and the state check is only a fast path. Corollary for probes: a guard probe that calls an internal helper instead of the real public entry, or runs without first corrupting the state file, reads green while the hole stays open; drive the public function on a wiped state and count target content, not side effects.
- **Reviewer-child briefs must carry the trust-chain fact the code can't show.** A fresh reviewer sees only brief+report+diff; tell it what downstream consumes the output blindly ("nothing behind this re-checks whether fetched content is real") so it treats silent-data-loss as Critical, not nitpick.
- **Plain language for everything user-facing — options, status lines, and mid-run narration.** Internal shorthand (commit ranges, task/queue ids, "re-review," "dispatch," stage names, coined pipeline vocabulary) is unreadable to the user even when it is precise: "impossible for me to understand" and "you're still using jargon" are both rewrite requests, not refusals. Before re-asking or re-reporting, redo the whole message in plain human words — one item at a time — and test each sentence: would this parse for someone who has never seen the internals? Say what will happen and what the user must choose, not the plumbing that moves between stages.

## Ambiguous short directives

When the user sends a single-word directive like "go", "start", "continue", "do it":

1. **Do NOT assume which pipeline or task to execute.** A single word is inherently ambiguous.
2. **If there is a clear in-flight task** from the active conversation, execute it (that's what "continue" most likely means).
3. **If the directive comes after context compaction** (which summarizes previous work but is NOT the same conversation), you MUST confirm what to do next. Compaction is reference material, not a work order.
4. **If there is no active task and no clear context**, ask a one-liner: "What should I work on?" — don't assume.

Common failure pattern: after a compaction note summarizing a multi-step pipeline, the agent treats "go" as a command to execute the entire pipeline without confirming. The compaction is historical reference, not an active task snapshot.

## Anti-patterns (this user hates)

- "Let me search / start the audit / check both in parallel" with zero tools
- "✅ Done" after silence, no files
- Claiming holographic / cron / SSH success without tool rows
- Asking "where should I start?" after they said start Phase N / fix X first
- Five rounds of "saving now" without a path
- **Harness-building as procrastination.** When the user said "go ahead" for a deliverable (pages, document, report) and the session drifts into building/polishing verification scaffolding instead of writing the thing, that is the failure — the user sees elapsed time with no artifact. Deliver the artifact first, verify it once, keep scaffolding strictly subordinate to shipped output.
- **Twice-timed-out "why is this taking so long" = stop everything and ship what exists.** On that ping, do not explain, do not re-run the harness, do not continue iterating: measure what is actually missing with one probe, write the deliverable, and answer with the artifact plus an honest ledger of what forced corrections. Explanations of your process are exactly what the user does not want mid-task.
- **Invent your gates, deliver your artifacts.** A gate or policy you fabricate mid-run after the user authorized the deliverable is a hypothesis, not a contract — it must never block the write. Ship to the stated destination, surface the concern as a one-line question in the report, let the user decide. Debugging your own self-manufactured blocker while the approved artifact stays unwritten is the extreme form of harness-building procrastination.
- Filler: "would you like me to…", "honest", throat-clearing
- **Don't recommend things at the end.** "stop making recommendations at the end, that's annoying as shit." This bans a `NEXT (your call): (1)…(2)…(3)` menu on a finished answer too — end on the evidence/scoreboard; offer next steps only when genuinely blocked, as one line, not a numbered brochure.

## Session DB sanity check (when behavior is suspicious)

```bash
python3 - <<'PY'
import sqlite3
con=sqlite3.connect('~/.hermes/state.db')
# replace sid
sid='SESSION_ID'
print(con.execute('select model,tool_call_count,message_count,billing_base_url from sessions where id=?',(sid,)).fetchone())
print(con.execute("select role,count(*) from messages where session_id=? group by role",(sid,)).fetchall())
PY
```

`tool_call_count=0` on an "agent did lots of ops" session = full mime failure. Treat all Done-claims as false until re-run with tools.

## Evaluating an artifact ("is this any good?")

Judging a skill, plugin, package, tool, or service is held to the same evidence bar as doing work — the pitch is data about intent, never proof of function.

- **Run the artifact before ranking it.** Execute its own test suite, its documented dry-run path, and one real happy-path action; quote what came back. Reading a docs page or README is not an evaluation.
- **Isolation green ≠ integration working.** A hermetic unit suite passing on an unconfigured host proves only that pure functions are pure. Say which of the two you ran; never let a pass count stand in for the networked/IO path.
- **Judge the data, not just the code.** For anything carrying a curated dataset or third-party feed, read the records' own verification/staleness fields and count how many are unverified or past their declared validity window. That count is usually the real weakness while the code is fine.
- **Name the silent-degradation gap.** If full autonomy depends on an optional credential or binary, state which class of work falls back to manual and who pays for it.
- **Never rank from memory or the artifact's own docs** — verify against live sources and the shipped source tree (the shipped copy is canonical; an installed copy can be a stale fork).
- **Fit and value are two questions.** A tool can be format-compatible with the stack and still add nothing. Answer "does the process already do this?" before "does it install?": grep the existing workflow for the artifact's headline function (a self-built generator→adversarial-reviewer loop already supplies the multi-perspective pressure-test a 5-advisor council skill claims to supply; overlap is negative value — token cost plus trigger collisions with the house pattern).
- **Test a proposed decision-aider by replaying history, blind.** Pick ~10 past decisions whose outcomes you know, run the aid cold on each via fresh isolated agents (they must not see the conversation, the user's answer, or the outcome — that defeats hindsight bias and confabulation-consensus), then grade verdicts against ground truth. The metric is verdicts that would have FLIPPED the original decision; zero flips = drop the tool. State cost honestly (one ensemble pass ≈ 10+ LLM runs) and check the concurrency/serialization limit before promising parallelism.
- **Multi-model orchestration only means something with genuinely different models.** N lenses on one model = one model wearing N hats — correlated errors plus inter-agent sycophancy, which can score *below* a single-agent baseline. Before recommending adoption, verify the environment can pin different weights per worker (delegate_task accepts per-task model/provider pins); if it can only run one model, say so and recommend passing.

## Verify the artifact system, not just the artifact

A content-level check on a generated deliverable can go fully green while the whole artifact system is
broken, because it never looks at the generator or the directory the generator writes into. The moment you
rename / renumber / redate an artifact that some script produces — or hand-edit one a script owns — run all
four before claiming the rename done:

1. **Grep the generator for the old token.** Text you fixed by hand while the producing script kept the old
   value is undetected debt: the next invocation silently re-introduces the stale naming, and the fix is to
   edit the generator, never to re-fix the output after it runs.
2. **Sweep the output directory for the old name** (`ls | grep <old-token>`) and quarantine strays to the
   scratch trash (`mv … trash_<tag>/`), not delete. A leftover prior-generation file sits beside the
   canonical one and reads as a second real artifact — and a `grep -c` that returns a nonzero stray count is
   a finding, not noise to narrate past.
3. **Add a regeneration-diff check**: rerun the generator to a temp path and require its output byte-identical
   to the shipped file (scope the diff to the region hand-edits are allowed to touch). This is the only check
   that catches generator drift; a content check on the shipped bytes alone is circular — it proves the file is
   self-consistent, never that it is what the tool still emits.
4. **Count the artifact as part of the system, not just the file.** 'Artifact verified 13/13' while the
   generator was stale is a green that measures the wrong object; the pass list must include the generator and
   the directory, or it measures only what was already known-good.

Same discipline for counts and durations in any deliverable's prose: `segments` ≠ `words` ≠ `speakers` ≠
`duration` — recompute the exact token in the turn you assert it (`len(segments)`, ffprobe `duration`), never
promote a remembered number from an earlier claim into a file; a truncated download decodes to a shorter
duration than the recording's true length, so the recording is not 'missing time' until you have the
re-measured value.

## Tie-ins

- Spark/Qwen primary recovery: skill `dgx-spark-hermes-inference` (smoke gate + fallback before flip)
- Memory claims: skill `hermes-memory-providers` + `agent-memory-probe-discipline` — show `fact_store` I/O
- Autopsy detail: `dgx-spark-hermes-inference/references/qwen-zero-tool-session-autopsy.md`
- Feedback signal table: `references/user-feedback-signals.md`

## Minimal acceptance tests

## Before repairing something 'broken': verify it is used

A stale/broken-but-unused artifact (a config, profile, cron, or endpoint pointing at a retired service) is **not** a fix ticket — the verb is usually **archive or delete (backup-first), not repair**. Before fixing, trace the artifact's live consumers (`profile list`/`cron jobs.json`/process check) to confirm it is actually on a hot path. Fixing an unused broken thing optimizes the wrong object and can *create* the very anti-pattern the fix is meant to stop: "repairing" three dead profiles onto your one good model builds three more copies the user does not want, each carrying the fallback they rejected. Prove 'is anyone using this?' with a live read before recommending repair vs removal — a stale config sitting off the running path usually means 'unused', not 'broken'. And a clean, reversible move (`mv` to `_archived/`) beats an edit when the owner has not committed to keeping it.

## Bash pitfalls that poison a verification block

When the skill tells you to run your own check commands, two bash traps silently corrupt the evidence you report:

- **`${#$(cmd)}` is invalid bash** (bad substitution, exit 2). `${#VAR}` is a length and `$(…)` is a command substitution; they cannot nest. Write `VAR=$(cmd); echo "${#VAR}"` or pipe to `wc -c`. A poisoned substitution line can abort the rest of a block, so run *real* checks in their own command and never let the report line depend on a fragile echo.
- **Capture exit codes unpiped** — with `cmd | tail`/`| grep`, `$?` is the *pipeline's last stage*, so every 'verified, exit 0' line attests to the wrong program. Run `cmd; echo "exit=$?"` separately, or `set -o pipefail` + `${PIPESTATUS[0]}` if you must pipe.

| Situation | Pass condition |
|-----------|----------------|
| User: search X | `web_search`/`web_extract` tool result exists before findings |
| User: create cron/notify | `cronjob list` or kanban notify shows id |
| User: save session | File path exists; `wc`/`read_file` confirms |
| User: confirm memory | `fact_store` tool payload shown |
| User: fix feedback first | Stop other tracks; change is durable (skill/persona), not a verbal promise |

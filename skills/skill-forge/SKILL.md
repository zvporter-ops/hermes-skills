---
name: skill-forge
description: Use when a SKILL.md drop never self-activates.
category: agent
---

# skill-forge — owner-owned skill activation

A third-party `SKILL.md` copied into `~/.hermes/skills/` self-activates only when the
*upstream author's* frontmatter `description` happens to match how the owner phrases a
request. Two consequences, both observed:

- a skill whose description is empty (`caveman` shipped `description: ''`) can never
  trigger, no matter how apt the request is;
- a skill with `disable-model-invocation: true` (`i-have-adhd` ships that) is slash-only and
  never fires on a natural prompt.

Editing upstream frontmatter fixes neither durably: the next `git pull`/update overwrites it.

`skill-forge` moves the trigger decision into a file the owner controls. It holds no skill
content, patches no core file, and injects a pointer rather than the skill body.

## Layout

```
~/.hermes/plugins/skill-forge/
  .hermes-plugin/plugin.yaml      # manifest; this nested layout is what the loader imports
  .hermes-plugin/__init__.py      # hooks + CLI verbs
~/.hermes/skill-forge/
  matcher.py                      # pure stdlib, no Hermes imports, unit-testable
  policy.json                     # THE FILE THE OWNER EDITS
  usage.json                      # telemetry written by post_tool_call
```

## Day-to-day commands

```bash
hermes skill-forge status                      # policy state + per-skill view counts
hermes skill-forge check --prompt "be brief"   # dry-run triggers; ACTIVATE/skip + token cost
hermes skill-forge logs                        # in-process activation log
```

`check` is the tuning loop. It prints, per rule, the verdict, the reason, and the body cost:

```
ACTIVATE  caveman       trigger matched (~1769 tok body)
skip      i-have-adhd   no trigger match (~1801 tok body)
```

and the exact nudge that would inject, with its first-turn price (`~78` tokens). Tune triggers
against `check` output instead of guessing; a rule that never fires and a rule that fires
constantly are both visible here.

## policy.json rules

```json
{
  "enabled": true,
  "max_per_session": 2,
  "rules": [
    {"id": "caveman-on-briefness", "skill": "caveman", "category": "productivity",
     "triggers": ["be brief", "too verbose", "caveman"],
     "regexes": ["/caveman\\b"], "force": false}
  ]
}
```

- `triggers` — case-insensitive phrases, matched word by word between `\b` bounds with a
  tolerant gap, so `be brief` fires on `be really brief`, `be-brief`, `BE BRIEF`, and a pasted
  multi-line prompt. The gap excludes sentence-ending punctuation on purpose: a wider gap was
  measured firing `be brief` on "I do not want to be long. Brief me later, after lunch." — the
  false-positive class that makes a skill fire constantly. Bounds are what stop `caveman`
  matching `cavemanish`.
- `regexes` — trusted raw regexes for the owner's own commands; a broken regex is dropped,
  not fatal to the rule.
- `always: true` — activate on every first turn. Reserve for a skill that should always
  govern output shape.
- `force: true` — override an upstream `disable-model-invocation: true`. This is an owner
  decision; record it in the rule (`_force_comment`).
- `max_per_session` — hard cap so one prompt cannot stack a pile of skill bodies.
- A malformed `policy.json` fails **open**: the plugin goes idle and the owner's prompt is
  untouched. Never auto-repair the file; read the warning.

After editing, restart the gateway (`hermes gateway restart`) — the policy is read per call
but registration happens at boot.

## Adding a skill to the forge

1. Drop the skill at `~/.hermes/skills/<category>/<name>/SKILL.md` (clone upstream, copy the
   one directory, strip foreign harness dirs such as `agents/`).
2. `skill_view(name)` it once, read it, and write triggers from *your* vocabulary for that
   job — the words you actually type, not the author's marketing description.
3. `hermes skill-forge check --prompt "<those words>"` until the verdict is `ACTIVATE` for
   the intended prompt and `skip` for an unrelated one.
4. Verify live with a real one-shot turn, the only proof the hook chain works:
   `hermes -z "<trigger phrase> <question>"`. Compare against the same question without the
   trigger phrase; the difference must be the skill's own voice or structure.

## Verification standard (do not accept less)

A skill is *not* proven active because the plugin loaded. Prove it with a differential test:

| signal | why it counts |
| --- | --- |
| reply opens with a phrase verbatim from that `SKILL.md` | only a loaded skill can produce it |
| `usage.json` view count increments for that skill | the agent really called `skill_view` |
| control prompt (no trigger phrase) lacks the effect | rules out the model's own habits |

Prefer a skill whose effect is *shape* over content, since brevity or terseness can look like
the model's own choice. `i-have-adhd` is the clean probe: its output-shaping rules cannot come
from the question.

## Hard-won constraints (violating any yields a plugin that silently never loads)

- **Layout.** `<plugin>/.hermes-plugin/{plugin.yaml,__init__.py}` is the loadable form. A root
  `plugin.yaml` with a separate module is *discovered* but never imported. The key reads
  `name/.hermes-plugin`.
- **Stale bytecode.** `__pycache__` left by an earlier layout shadows the real source and
  produces `Failed to load plugin ... matcher.py not found`. Delete both cache dirs and retry
  before believing an import error.
- **No dunder tokens.** The agent's write path flattens double underscores, so avoid
  `__future__`, `__init__`, `__slots__`; use plain dicts and functions. `py_compile` passes
  such corruption, so it is invisible to a syntax check — assert on behaviour.
- **Never `import matcher` naively.** A cached module of the same name (including this
  plugin itself) can satisfy the import while providing nothing. Bind by path and assert the
  required callables exist (`_usable`).
- **Plugin skills are not in the tree.** `tools/skills_tool._find_all_skills()` excludes them;
  only `get_plugin_manager().list_plugin_skill_metadata()` advertises them, named
  `namespace:skill`. A nudge must print the namespaced address, since a bare name will not
  resolve — a pointer to something unloadable is worse than silence.
- **CLI verbs and argv.** `hermes` skips plugin CLI discovery when argv[1] is a builtin
  (~500-650ms saved), so a plugin verb appears only for an unknown first token.
- **Failure is contained.** A raising `register()` is caught per plugin
  (`plugins_loader.py:317`), that plugin's registrations are disposed, and boot plus siblings
  survive. Expect a warning, not a broken gateway — but read the warning.
- **First turn only.** Injecting mid-conversation risks the prompt cache. Gate on
  `is_first_turn` and return `{"context": ...}`, never a message.

## Verifying it (do this after any matcher edit)

There is no suite for this; write a throwaway assertion script and run it unpiped so the exit
code is real. Four cases that were each wrong *in the test* and cost time:

- A helper building a rule with the wrong shape reads as a matcher bug. Assert on
  `match_prompt`, the public path; call `_rule_hits` only with a well-formed rule.
- `_decide` returns `reason`, not `error`.
- `max_per_session` truncates before the count you assert. Set the budget above the rule count
  when you mean to test duplicate-collapsing, and separately when you mean to test the cap.
- Do not use file size as a proxy for "no skill body was smuggled in"; it flags this plugin's
  own source. Grep the module for known body phrases instead.

Adversarial probes worth keeping: a phrase split across a sentence end, `cavemanish`,
`themany` vs the phrase `the man`, `verbosity`, and a multi-line pasted prompt. Then confirm
the shipped triggers still fire, and finish with a live `hermes -z` turn for one trigger.

## When NOT to use it

- Skills that already trigger well leave alone; a trigger you must force is a skill you will
  not want forced.
- A skill whose value is a one-off instruction is cheaper pasted into the message.
- Do not replicate upstream skill bodies here — the pointer design exists so bodies load on
  demand through `skill_view`, keeping the fixed per-session cost near one line per skill.

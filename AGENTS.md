# AGENTS.md — hermes-skills

Guidance for coding agents working in this repo.

## What this repo is

A curated pack of Hermes Agent skills: procedural knowledge for long-running agent work, evidence
discipline, verification hygiene, and local-model operations. Markdown, not code — the only
executable is the validator.

| Path | Role |
|---|---|
| `skills/<category>/<name>/SKILL.md` | One skill per directory, YAML frontmatter + body. |
| `scripts/check_skills.py` | Validator: frontmatter closed, body non-empty, name matches directory. |
| `ATTRIBUTION.md` | Which skills are adapted from third-party work and under what licence. |

## Invariants — do not break these

1. **Frontmatter must close.** A file missing the trailing `---` parses as one YAML document with an
   empty body: valid, correct byte count, no content. The validator asserts both a closed block and
   a non-empty body — never weaken it to a file count.
2. **No personal material.** No home paths, host IPs, chat ids, client names, or third-party
   psychological profiles. The leak check is part of verification; a skill that needs a private
   corpus stays out of this repo.
3. **`description` ≤ 60 chars and starts with "Use when…".** It is the index line every agent reads
   before deciding to load the skill.
4. **Attribution is not optional.** Anything adapted from someone else's skill goes in
   `ATTRIBUTION.md` in the same commit that adds it.

## Commands

```bash
python3 scripts/check_skills.py     # 39 skills, exit 1 on any malformed file
```

This is the whole CI workflow. It is cheap; run it before every commit.

## Style

- One rule per lesson; imperative voice; no incident narration or PR numbers.
- Prefer patching an existing skill over adding a near-duplicate.

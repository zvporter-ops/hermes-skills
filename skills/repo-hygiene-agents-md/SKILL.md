---
name: repo-hygiene-agents-md
description: Use when wiring AGENTS.md trees or linter janitor rules.
---

# Repo Hygiene: Recursive AGENTS.md + Linter-as-Janitor
version: 1
author: Hermes subagent research 2026-09
license: MIT

## When to Use
- Setting up a repo for agent-driven work (Pi/Hermes/Codex/Zed) and it has no AGENTS.md tree.
- The agent keeps writing oversized files / dumping files into one dir / leaning on `any`.
- Wiring the lint→agent feedback loop for a local model.

## Fact table (verified 2026-09)

| Harness | AGENTS.md | Nesting |
|---|---|---|
| Hermes | YES: root→cwd chain at session start + progressive per-subdir injection (`agent/subdirectory_hints.py`, ~32 KiB/file). SOUL.md = identity, HERMES_HOME only. Priority: `.hermes.md` → `AGENTS.md` → `CLAUDE.md` → `.cursorrules` (first match) | FULL |
| Pi (badlogic/pi-mono) | YES: `~/.pi/agent/AGENTS.md` + parents walking UP from cwd + cwd; concatenated; `AGENTS.override.md` replaces; `--no-context-files` disables | up-walk only |
| Codex | YES: `~/.codex` → git-root → every dir down to cwd; `AGENTS.override.md` > `AGENTS.md` > `project_doc_fallback_filenames`; 1/dir; 32 KiB cap (`project_doc_max_bytes`); `/init` generates | FULL |
| Zed | YES personal `~/.config/zed/AGENTS.md` + project, but FIRST match in [.rules,.cursorrules,.windsurfrules,.clinerules,.github/copilot-instructions.md,AGENT.md,AGENTS.md,CLAUDE.md,GEMINI.md]; no nesting | none |
| Cursor | root AGENTS.md auto; scoped rules = `.cursor/rules/*.mdc` globs | partial |
| Claude-style | CLAUDE.md only → first line `@AGENTS.md` import | — |

Hermes injects subdirectory AGENTS.md the moment the agent touches that dir → best nudge channel for a local model: put 'when you change X run Y' + the lint-gate contract there.

## Linter janitor
- ESLint core `max-lines` EXISTS (since v2.12; `['error',{max:300,skipBlankLines:true,skipComments:true}]`).
- No core dir-count rule: virtual local plugin in `eslint.config.mjs` (`plugins:{janitor:{rules:...}}` requiring `./.eslintrules/*.js`) or npm `eslint-plugin-rulesdir`.
- `@typescript-eslint/no-explicit-any: 'error'` (never 'warn').
- Ruff has NO custom rules (plugin system unsupported) → file-size/dir-count via flake8 plugin or `scripts/check_repo_shape.py` wired into pre-commit + `make check`.
- golangci-lint `funlen`/`dupl`/`lll` exit 1; dir-count via shell.

Error-vs-warn: warnings don't fail exit code, so the agent's `lint && typecheck && test` gate passes and it moves on. Errors fail the run; stderr lands in tool output — the only text that steers a local model. Make messages imperative with the exact fix + pointer to `<dir>/AGENTS.md`.

## One-pass generation
1. Candidate modules: dirs with ≥8 code files, excluding `.git node_modules dist build .venv vendor target __pycache__`.
2. Draft per-module `AGENTS.md` (≤8 KB): purpose, entry files, invariants, run-commands, lint gate. Root keeps cross-cutting rules + routing table (pattern proven by hermes-agent repo: root + ~12 area files).
3. `ln -s AGENTS.md CLAUDE.md`; commit; human review.

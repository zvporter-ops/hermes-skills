---
name: pre-commit-quality-gate
description: Use when adding typecheck+lint gates to agent commits.
---

# Pre-commit quality gate for AI-agent repos

Purpose: force a local model that falsely claims 'done' to actually run checks — a git pre-commit hook that runs FULL typecheck + lint and blocks the commit on any error.

## Tool truth (verified Sept 2026)
- 'TSGO' = Microsoft's native TypeScript 7 compiler, npm `@typescript/native-preview` (beta; staging repo microsoft/typescript-go ARCHIVED Sept 2026, dev moved to microsoft/typescript). Install: `pnpm add -D @typescript/native-preview@beta` → `node_modules/.bin/tsgo`. ~10-20x faster than tsc 5.9 (28s→~3s).
- Gotchas: `tsgo --project <path>` misfires 'TS5042 cannot be mixed with source files'; use bare `tsgo` or `tsgo -p .`. It prints every lib `.d.ts` path to stdout — filter before judging output. Files-as-args ignores tsconfig → needs `--ignoreConfig`.
- Biome = real, maintained (biomejs/biome, v2.5.x, Sep 2026 releases). One binary lint+format, 500+ rules, no type info. v2 config gotchas: `files.include`/`files.ignore` (NOT files/include), `assist.actions`, `formatter.enabled:false` opt-in. `biome ci .` gates.
- Python: ruff, not Biome: `uv tool run ruff@latest check . --no-cache`. Never gate on absent type-checkers (mypy/pyright) where the repo never had them.
- Detect before choosing: pyproject.toml/setup.py → ruff; tsconfig.json+node_modules → tsgo; if repo already uses eslint, gate on eslint — Biome only if deliberately migrating.

## Gate content (pre-commit)
- cd to git toplevel. Run FULL project checks (agent editing one file can break any consumer; staged-file-only checks miss it; cheap because tools are fast). Skip sections with no staged files of that type.
- Errors to stderr, exit 1 with 'COMMIT BLOCKED — fix and re-commit' banner. Missing tool = fail loudly (agents won't install deps themselves).
- Human-only escape: SKIP_PRE_COMMIT=1 env var (documented, agents forbidden).
- Shared copy: ~/.hermes/hooks/pre-commit-gate.sh; wire per repo: `git config core.hooksPath ~/.hermes/hooks` (dir must contain file named exactly `pre-commit`).

## Anti-bypass (agents DO use --no-verify; Claude Code issue #40117 documented stash+quiet-flag dodges too)
Layers, weakest→strongest:
1. AGENTS.md/CLAUDE.md policy text (advisory).
2. Agent pre-tool hooks inspecting bash commands: Claude settings.json hooks.PreToolUse→block regex `git.*--no-verify`, `commit.* -n`, `SKIP_PRE_COMMIT=1`, `core.hooksPath` (exit 2 = deny). Pi: extension in ~/.pi/agent/extensions/ using `pi.on('tool_call')` returning {block:true} (see ~/.hermes/hooks/pi-no-no-verify.ts).
3. CI re-runs the gate on push (agent can't --no-verify CI).
4. Branch protection (outside agent reach). pre-commit alone = Low bypass-resistance; need 2+3 minimum.
Don't chmod -w the hook (agent can chmod it back) and don't hide it (looks broken; invites humans to disable).

## Rollout order
Add devDeps → write configs → run gate manually, inventory & fix/quarantine PRE-EXISTING errors first (waiver list) or the gate poisons trust day 1 → then install hook + blockers + CI job. Gate on ERRORS only; new-style rules (noExplicitAny, useImportType) as warnings.

## Verification discipline (proven 2026-09-27/28 on mission-control)
- The verification LEDGER clears ONLY via `hermes verify --json` returning {"ok":true} — running `pnpm run lint`/`typecheck` manually by hand does NOT clear it (I burned two 'unverified' nudges on that). Use `--phase test --phase start` (skips bootstrap) to get vitest+lint+typecheck+next-build + a dev-server boot/readiness poll; `--detect-only` first to see the recipe before firing. Record the JSON {ok, phases:[{command,exitCode}], readiness} as the evidence.
- Before ANY gate/commit claim, run the repo's OWN commands and cite the exit code, not prose: `pnpm run lint` + `pnpm run typecheck` must be exit 0. On Hermes, `hermes verify --json` records passing evidence for the workspace; otherwise cite the exit codes yourself. A changed path is 'unverified' until a fresh green run against that HEAD.
- A WARN-level lint rule (noExplicitAny, max-lines, max-directory-files, no-restricted-syntax) does NOT raise the exit code: lint stayed `0 errors / 1248 warnings / exit 0`, so the pre-commit gate never blocks on them. That is the whole point of shipping new-style rules as warnings — you get the nudge without freezing commits. Verify this (a rule accidentally at 'error' WILL block commits).
- Prove the hook actually BLOCKS, not just passes once: stage a deliberate type error, attempt `git commit` (no --no-verify), assert exit!=0 and no commit created; then `git reset`+rm the probe. A gate that has only ever seen clean code is unproven.
- pnpm hoisting gotcha: a dep present in the .pnpm store (e.g. typescript-eslint@8.62 transitive) is NOT importable top-level — `import` throws ERR_MODULE_NOT_FOUND. You must `pnpm add -D <pkg>` to pin an explicit devDep (got 8.70.1). Don't assume 'in lockfile == importable'.
- Custom ESLint 9 rules that are ESM (`export default`, `import`) in a repo without `"type":"module"` print a MODULE_TYPELESS_PACKAGE_JSON warning — name them `.mjs` and point the config imports at the `.mjs`. eslint 9 + typescript-eslint@8: register `tseslint.plugin` under `plugins['@typescript-eslint']` and use the `@typescript-eslint/no-explicit-any` rule id.
- Hermes BLOCKS writes to agent-instruction files (AGENTS.md/CLAUDE.md) behind an explicit approval prompt that can TIME OUT; an unanswered/silenced prompt is not consent and you must NOT route that attempt around via terminal/execute_code (the guard names that explicitly). BUT a later EXPLICIT user 'try again'/'write it' IS affirmative consent — re-issue the same sanctioned write_file (the approval prompt then fires for the user) rather than hold forever; a timed-out prompt is a failed prompt, not a ban. On the mission-control run the retry landed fine. Staged artifacts like eslint.config.mjs/.eslintrules/database.md are unguarded and commit fine; only the AGENTS.md files need the approval.
- Also note: a nested AGENTS.md is only worth writing where the dir has real content — check the dir is non-empty first (src/app/api had 0 top-level files: App Router nests routes under route.ts subdirs, so a module file there is fiction). Ground every 'module map' by reading actual file inventory + line counts before asserting split targets.

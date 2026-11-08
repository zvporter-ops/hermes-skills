---
name: universal-loop
description: >
  Universal loop layer above personas and pipelines.
  Use when asked to build loop engineering, run autonomous agent loops,
  schedule repeating goals, persist state across runs, or wire external
  connectors without rebuilding per persona.
category: automation
version: 0.2.0
---

## Audit 2026-10-06 (agent-assess, evidence from live runs)

- `runner.run_once()` is a PLUMBING STUB: it only writes `run_started`/`run_completed` checkpoint lines and returns `"next": "attached pipeline/human_gate decision"`. The old "Proven with goal vp-inbox-digest-001" claim tested checkpoint plumbing + adapter import, NOT a working end-to-end loop. Never cite that file as proof a loop ran.
- `vp-inbox-digest-001` goal is DEAD on two counts: (1) `persona.profile: fox` points at `~/.hermes/profiles/fox/` which was archived 2026-09-27 to `~/.hermes/profiles/_archived/fox.20260927_195513/` — `orchestrator.py ... smoke` now exits with `profile directory not found`; (2) its job is superseded by live cron `62e5fab3b6d7` "Pipeline Agent Inbox Triage" (enabled) — do not revive it, edit that cron instead.
- `orchestrator.execute()` swallows adapter `RuntimeError` into `status: no-pipeline` and never enforces `human_gate.required` or `checkpoint_every` — a goal YAML's runtime block is descriptive text, not enforced config.
- Verified still-true: vault-6-stage `adapter.py` import + `run()` callable from `Vim/.hermes/skills/universal-loop/loop_runner/`; connectors import (GmailConnector/TelegramConnector/FilesystemConnector); PyYAML present. Connectors are import-only shells — no live send/receive path.
- `loops/` dir (not `loop-runner/loops/` per old layout text); `pipelines/{vault-6-stage}` is a literal dir named `{vault-6-stage}`.
- The July-2026 session task list (loop-server / loop-edge / agent-assess) was a zombie: no server/UI code, no state-*/loop*.json, no cron or kanban task references them. Resolved 2026-10-06: closed as superseded. If loop-engineering work resumes, start fresh from this audit, not from the zombie list.

## Concept
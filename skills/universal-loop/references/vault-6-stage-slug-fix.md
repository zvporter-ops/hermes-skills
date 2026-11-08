# Vault 6-Stage Slug Wiring

## Failure mode

`process_project.py`, `approve_project.py`, and `execute_project.py` all require a `slug` CLI arg.
If the universal-loop wrapper calls them without a slug, they exit 1 with:
`{"status":"error","detail":"slug required"}`

## Fix applied

`adapter.py` now accepts `slug` and forwards it only to `process`, `human_gate`, and `execute`.
`orchestrator.py` resolves the slug via `_select_slug()`:
1. explicit `input.slug`
2. first `potential_projects/<slug>/brain-dump.md`

## Reproduce

From `~/.hermes/skills/universal-loop`:

```bash
python3 loop_runner/orchestrator.py vp-inbox-digest-001 exec
```

Expected: 6 stages complete, final stage stdout includes `"status": "executed"`.

## Notes

- Universal-loop wrapper needs `pyyaml` at runtime.
- Dry-run only works when `slug` is absent; otherwise stages still require it.
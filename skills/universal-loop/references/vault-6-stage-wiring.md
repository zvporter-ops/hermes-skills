Real wiring pattern for calling the vault-6-stage scripts from the universal-loop orchestrator, validated on macOS 2026-07-07.

## Build summary

- universal-loop skill lives at ~/.hermes/skills/universal-loop/
- vault pipeline scripts live at ~/Documents/AI_Dev/Vault_01/scripts/
- Adapter path: $VAULT_ROOT/scripts/pipelines/vault-6-stage/adapter.py
- State path: ~/.hermes/loop-state/<goal_id>.jsonl

## Pain points and fixes

1. dir naming mismatch: directories with hyphens break package imports under universal_loop; unify nested package directories to underscores.
2. goal file naming: use slug-suffix for lookup or rename vp-inbox-digest.yaml to vp-inbox-digest-001.yaml.
3. connector naming: add imap alias pointing to GmailConnector.
4. YAML schema typo: use on/not_on keys instead of true/not_on.
5. orchestrator imports: ensure the skill package root is inserted into sys.path and use importlib.util to load external adapters.
6. orchestrator CLI: changed from runner.py/runnable to loop_runner/orchestrator.py.
7. adapter runtime: formerly empty output from straight call; kept as thin wrapper and let universal-loop be the call site.

## Smoke test command

PYTHONPATH=~/.hermes/skills/universal-loop python3 ~/.hermes/skills/universal-loop/loop_runner/orchestrator.py vp-inbox-digest-001 smoke

Expected result: JSON showing goal, persona head, connector names, pipeline id, decision, and no pipelines errors.

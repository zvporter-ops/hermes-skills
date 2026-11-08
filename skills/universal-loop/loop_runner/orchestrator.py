#!/usr/bin/env python3
"""
universal_loop/loop_runner/orchestrator.py
Resolve a goal into a runnable loop: load persona, connectors, and pipeline.
CLI: python orchestrator.py <goal-id> [smoke|exec|dry]
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from loop_runner.runner import Runner  # type: ignore
from persona_loader.loader import load as load_persona  # type: ignore
from connectors import load as load_connector  # type: ignore

GOALS_DIR = ROOT / "goals"


def _select_slug(goal: dict) -> str | None:
    explicit = goal.get("input", {}).get("slug")
    if explicit:
        return str(explicit)
    project_root = Path("$VAULT_ROOT/potential_projects")
    if not project_root.exists():
        return None
    for path in sorted(project_root.iterdir()):
        if path.is_dir() and (path / "brain-dump.md").exists():
            return path.name
    return None


def _pipeline_adapter(name: str):
    if name == "vault-6-stage":
        adapter_path = "$VAULT_ROOT/scripts/pipelines/vault-6-stage/adapter.py"
        spec = importlib.util.spec_from_file_location("vault_6_stage_adapter", adapter_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("unable to load vault-6-stage adapter spec")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.run
    raise RuntimeError(f"unknown pipeline: {name}")


def prepare(goal_id: str) -> dict[str, Any]:
    goal_path = GOALS_DIR / f"{goal_id}.yaml"
    if not goal_path.exists():
        raise FileNotFoundError(f"goal spec not found: {goal_path}")
    import yaml

    with goal_path.open() as f:
        goal = yaml.safe_load(f) or {}

    profile = goal.get("persona", {}).get("profile", "default")
    persona = load_persona(profile)

    connectors = {}
    for connector_name in goal.get("connectors", {}).get("required", []):
        connectors[connector_name] = load_connector(connector_name, {})

    pipeline_name = goal.get("pipeline", {}).get("id")
    pipeline_run = _pipeline_adapter(pipeline_name) if pipeline_name else None
    return {
        "goal": goal,
        "persona": {
            "profile": persona["profile"],
            "soul_path": persona["soul_path"],
            "soul_head": persona["soul"][:800],
        },
        "connectors": {k: v.__class__.__name__ for k, v in connectors.items()},
        "pipeline": pipeline_name,
    }


def smoke(goal_id: str) -> dict[str, Any]:
    prepared = prepare(goal_id)
    runner = Runner(goal_id)
    prepared["decision"] = runner.decide()
    prepared["status"] = runner.status_summary()
    prepared["execution"] = "dry_run=true only"
    return prepared


def execute(goal_id: str) -> dict[str, Any]:
    prepared = prepare(goal_id)
    runner = Runner(goal_id)
    runner.checkpoint("execution_started")
    pipeline_name = prepared.get("pipeline")
    pipeline_run = None
    if pipeline_name:
        try:
            pipeline_run = _pipeline_adapter(pipeline_name)
        except RuntimeError:
            pass
    if not pipeline_run:
        out = {"status": "no-pipeline", "goal_id": goal_id}
    else:
        stages = prepared["goal"].get("pipeline", {}).get("config", {}).get("stages")
        slug = _select_slug(prepared.get("goal", {}))
        try:
            out = pipeline_run(stages=stages, dry_run=False, slug=slug)
        except TypeError:
            out = pipeline_run(stages=stages)
    runner.checkpoint("execution_completed", out)
    return {
        "goal_id": goal_id,
        "pipeline": pipeline_name,
        "pipeline_callable": pipeline_run.__name__ if pipeline_run else None,
        "result": out,
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if not argv:
        print("usage: orchestrator.py <goal-id> [smoke|exec]")
        return 2
    goal_id = argv[0]
    mode = argv[1] if len(argv) > 1 else "smoke"
    try:
        data = smoke(goal_id) if mode == "smoke" else execute(goal_id)
    except Exception as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}, indent=2))
        return 1
    print(json.dumps(data, indent=2)[:12000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
universal_loop/loop-runner/runner.py
Goal execution with checkpoints, retries, and status hooks.
"""
from __future__ import annotations

import json, os, sys
from pathlib import Path
from datetime import datetime, timezone

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
GOALS_DIR = ROOT / "goals"
DEFAULT_STATE_DIR = Path.home() / ".hermes/loop-state"


class Runner:
    def __init__(self, goal_id: str, *, state_dir: Path | None = None):
        self.goal_id = goal_id
        self.state_dir = Path(state_dir or DEFAULT_STATE_DIR)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / f"{goal_id}.jsonl"
        self.goal = self._load_goal()

    def _load_goal(self) -> dict:
        yml = GOALS_DIR / f"{self.goal_id}.yaml"
        if not yml.exists():
            raise FileNotFoundError(f"goal spec not found: {yml}")
        import yaml
        with yml.open() as f:
            return yaml.safe_load(f) or {}

    def checkpoint(self, event: str, payload: dict | None = None) -> None:
        rec = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "payload": payload or {},
        }
        with self.state_path.open("a") as f:
            f.write(json.dumps(rec) + "\n")

    def status_summary(self) -> dict:
        if not self.state_path.exists():
            return {"state": "no-checkpoints"}
        lines = self.state_path.read_text().splitlines()
        events = [json.loads(x)["event"] for x in lines if x.strip()]
        return {
            "state": "ready" if events else "empty",
            "checkpoints": len(lines),
            "last_event": events[-1] if events else None,
            "path": str(self.state_path),
        }

    def decide(self) -> str:
        cfg = self.goal
        retry = cfg.get("runtime", {}).get("retry", {})
        max_retries = int(retry.get("max", 3))
        backoff = float(retry.get("backoff", 2))
        forbidden_events = set(retry.get("not_on", []))
        return f"decide: retries={max_retries}, backoff={backoff}s, forbidden_events={sorted(forbidden_events)}"

    def run_once(self) -> dict:
        self.checkpoint("run_started")
        result = {
            "ok": True,
            "next": "attached pipeline/human_gate decision",
        }
        self.checkpoint("run_completed", result)
        return result

    def report_state(self) -> dict:
        summary = self.status_summary()
        return {
            "goal_id": self.goal_id,
            "status": summary,
            "decision": self.decide(),
            "human_gate_required": self.goal.get("human_gate", {}).get("required", False),
            "state_path": str(self.state_path),
            "goal_path": str(GOALS_DIR / f"{self.goal_id}.yaml"),
        }


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if not argv:
        print("usage: runner.py <goal-id> [status|summary|report-state]")
        return 2
    goal_id = argv[0]
    runner = Runner(goal_id)
    if len(argv) > 1 and argv[1] in {"status", "summary", "report-state"}:
        print(json.dumps(runner.report_state(), indent=2))
        return 0
    print(runner.decide())
    out = runner.run_once()
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

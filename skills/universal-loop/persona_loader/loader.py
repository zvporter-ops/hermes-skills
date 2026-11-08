#!/usr/bin/env python3
"""
universal_loop/persona-loader/loader.py
Load persona context from a Hermes profile directory.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Any


PROFILES_ROOT = Path.home() / ".hermes/profiles"


def load(profile: str) -> Dict[str, Any]:
    base = PROFILES_ROOT / profile
    soul_path = base / "SOUL.md"
    config_path = base / "config.yaml"

    if not base.exists() or not base.is_dir():
        raise FileNotFoundError(f"profile directory not found: {base}")
    if not soul_path.exists():
        raise FileNotFoundError(f"SOUL.md not found: {soul_path}")

    soul = soul_path.read_text()
    config: Dict[str, Any] = {}
    if config_path.exists():
        try:
            import yaml

            with config_path.open() as f:
                config = yaml.safe_load(f) or {}
        except Exception as e:
            config = {"_warn": f"config load failed: {e}"}

    return {
        "profile": profile,
        "base": str(base),
        "soul_path": str(soul_path),
        "config_path": str(config_path),
        "soul": soul,
        "config": config,
    }

#!/usr/bin/env python3
"""
universal_loop/connectors/__init__.py
Reusable external connector wrappers.
"""
from __future__ import annotations

from typing import Any
import os
from pathlib import Path


class ConnectorError(Exception):
    pass


class GmailConnector:
    def __init__(self, config: dict | None = None):
        self.config = config or {}

    def connect(self) -> dict:
        return {
            "adapter": "himalaya",
            "config_path": self.config.get("config_path") or os.getenv("HIMALAYA_CONFIG"),
        }

    def inbox(self, since: str, mailbox: str = "INBOX") -> dict:
        return {
            "command": ["himalaya", "envelope", "list", "-f", since, "--mailbox", mailbox],
            "status": "todo",
        }

    def message(self, message_id: str) -> dict:
        return {"command": ["himalaya", "message", "read", message_id], "status": "todo"}


class TelegramConnector:
    def __init__(self, config: dict | None = None):
        self.config = config or {}

    def send(self, text: str, chat_id: str | None = None) -> dict:
        return {
            "adapter": "telegram-send",
            "text": text,
            "chat_id": chat_id or self.config.get("chat_id"),
            "status": "todo",
        }


class ObsidianConnector:
    def __init__(self, config: dict | None = None):
        self.config = config or {}

    def read(self, path: str) -> dict:
        if not os.path.exists(path):
            raise ConnectorError(f"obsidian path missing: {path}")
        return {"path": path, "status": "todo"}

    def write(self, path: str, content: str) -> dict:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return {"path": path, "status": "todo"}


class FilesystemConnector:
    def __init__(self, config: dict | None = None):
        self.config = config or {}

    def list(self, pattern: str) -> dict:
        return {"pattern": pattern, "status": "todo"}

    def read_file(self, path: str) -> dict:
        if not os.path.exists(path):
            raise ConnectorError(f"file missing: {path}")
        return {"path": path, "status": "todo"}

    def write_file(self, path: str, content: str) -> dict:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return {"path": path, "status": "todo"}


def load(connector: str, config: dict | None = None) -> Any:
    if connector == "imap":
        return GmailConnector(config)
    registry = {
        "gmail": GmailConnector,
        "imap": GmailConnector,
        "telegram": TelegramConnector,
        "obsidian": ObsidianConnector,
        "filesystem": FilesystemConnector,
    }
    if connector not in registry:
        raise ConnectorError(f"unknown connector: {connector}")
    return registry[connector](config)

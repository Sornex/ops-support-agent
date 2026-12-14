"""Append-only audit log of tool calls, one JSON object per line."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_AUDIT_PATH = Path(__file__).resolve().parents[2] / "audit.log"


class AuditLog:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or DEFAULT_AUDIT_PATH)

    def record(
        self, tool: str, tool_input: dict[str, Any], outcome: str, detail: str = ""
    ) -> None:
        entry = {
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool": tool,
            "input": tool_input,
            "outcome": outcome,  # approved | denied | success | error
            "detail": detail,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

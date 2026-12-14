"""Simulated service manager.

Nothing real is touched: states are loaded from a JSON file and changed only in
memory. A real backend (systemd, Kubernetes, ...) would replace this class.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

DEFAULT_SERVICES_PATH = Path(__file__).resolve().parents[2] / "data" / "services.json"


@dataclass(frozen=True)
class Service:
    name: str
    status: str  # healthy | degraded | down
    detail: str


class ServiceManager:
    def __init__(self, services: list[Service]):
        self._services = {service.name: service for service in services}

    @classmethod
    def from_file(cls, path: Path | str = DEFAULT_SERVICES_PATH) -> ServiceManager:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([Service(**item) for item in raw])

    def names(self) -> list[str]:
        return sorted(self._services)

    def status(self, name: str) -> Service:
        if name not in self._services:
            raise ValueError(f"unknown service '{name}'; known: {', '.join(self.names())}")
        return self._services[name]

    def restart(self, name: str) -> Service:
        restarted = replace(self.status(name), status="healthy", detail="Restarted successfully.")
        self._services[name] = restarted
        return restarted

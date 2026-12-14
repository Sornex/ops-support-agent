"""File-based ticket store: one JSON file per support ticket."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TICKETS_DIR = Path(__file__).resolve().parents[2] / "tickets"

CATEGORIES = ("network", "accounts", "email", "hardware", "services", "software", "other")
PRIORITIES = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Ticket:
    id: str
    title: str
    description: str
    category: str
    priority: str
    status: str
    created_at: str


class TicketStore:
    def __init__(self, directory: Path | str = DEFAULT_TICKETS_DIR):
        self.directory = Path(directory)

    def create(self, title: str, description: str, category: str, priority: str) -> Ticket:
        title, description = title.strip(), description.strip()
        if not title or not description:
            raise ValueError("title and description must not be empty")
        if category not in CATEGORIES:
            raise ValueError(f"category must be one of {', '.join(CATEGORIES)}")
        if priority not in PRIORITIES:
            raise ValueError(f"priority must be one of {', '.join(PRIORITIES)}")

        self.directory.mkdir(parents=True, exist_ok=True)
        ticket = Ticket(
            id=self._next_id(),
            title=title,
            description=description,
            category=category,
            priority=priority,
            status="open",
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        # "x" mode refuses to overwrite an existing ticket.
        with open(self.directory / f"{ticket.id}.json", "x", encoding="utf-8") as file:
            json.dump(asdict(ticket), file, indent=2, ensure_ascii=False)
        return ticket

    def get(self, ticket_id: str) -> Ticket | None:
        path = self.directory / f"{ticket_id}.json"
        if not path.is_file():
            return None
        return Ticket(**json.loads(path.read_text(encoding="utf-8")))

    def _next_id(self) -> str:
        numbers = [
            int(path.stem.removeprefix("TCK-"))
            for path in self.directory.glob("TCK-*.json")
            if path.stem.removeprefix("TCK-").isdigit()
        ]
        return f"TCK-{max(numbers, default=0) + 1:04d}"

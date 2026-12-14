"""Tool registry for the agent.

Each tool is a name, a description, a JSON schema and a handler. The registry
turns them into the `tools` parameter of the Messages API and executes calls
safely: unknown tools and handler exceptions become error results the model
can read and recover from, instead of crashing the agent loop.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ops_agent.audit import AuditLog
from ops_agent.knowledge_base import KnowledgeBase
from ops_agent.services import ServiceManager
from ops_agent.tickets import CATEGORIES, PRIORITIES, TicketStore

ToolHandler = Callable[[dict[str, Any]], str]
ConfirmCallback = Callable[[str, dict[str, Any]], bool]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: ToolHandler
    requires_confirmation: bool = False

    def to_api_schema(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "strict": True,
            "input_schema": self.input_schema,
        }


@dataclass(frozen=True)
class ToolResult:
    content: str
    is_error: bool = False


class ToolRegistry:
    def __init__(
        self,
        tools: Iterable[Tool],
        confirm: ConfirmCallback | None = None,
        audit: AuditLog | None = None,
    ):
        self._confirm = confirm
        self._audit = audit
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"Duplicate tool name: {tool.name}")
            self._tools[tool.name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.to_api_schema() for tool in self._tools.values()]

    def execute(self, name: str, tool_input: dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return self._finish(name, tool_input, "error", f"Unknown tool: {name}")
        if tool.requires_confirmation:
            # Enforced here, outside the model's reach: no callback means no.
            if not (self._confirm and self._confirm(name, tool_input) is True):
                return self._finish(
                    name,
                    tool_input,
                    "denied",
                    f"Tool '{name}' was not executed: the user did not approve it.",
                )
            # Logged before running: if the log can't be written, nothing runs.
            self._record(name, tool_input, "approved")
        try:
            content = tool.handler(tool_input)
        except Exception as exc:  # noqa: BLE001 - the model should see any tool failure
            return self._finish(name, tool_input, "error", f"Tool '{name}' failed: {exc}")
        return self._finish(name, tool_input, "success", content)

    def _finish(
        self, name: str, tool_input: dict[str, Any], outcome: str, content: str
    ) -> ToolResult:
        self._record(name, tool_input, outcome, content)
        return ToolResult(content, is_error=outcome != "success")

    def _record(
        self, name: str, tool_input: dict[str, Any], outcome: str, detail: str = ""
    ) -> None:
        if self._audit:
            self._audit.record(name, tool_input, outcome, detail)


def build_knowledge_base_tool(kb: KnowledgeBase, top_k: int = 3) -> Tool:
    def handler(tool_input: dict[str, Any]) -> str:
        results = kb.search(tool_input["query"], top_k=top_k)
        if not results:
            return "No matching knowledge base articles found."
        return "\n\n".join(
            f"[{r.entry.id}] {r.entry.title}\n{r.entry.content}" for r in results
        )

    return Tool(
        name="search_knowledge_base",
        description=(
            "Search the internal IT support knowledge base (VPN, accounts and "
            "passwords, MFA, email, printers, Wi-Fi, software requests, internal "
            "services). Returns the most relevant articles, each prefixed with "
            "its ID. Use short keyword queries, e.g. 'vpn dns internal sites'. "
            "Call it again with different keywords if the first results miss."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Keywords describing the user's problem.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        handler=handler,
    )


def build_create_ticket_tool(store: TicketStore) -> Tool:
    def handler(tool_input: dict[str, Any]) -> str:
        ticket = store.create(
            title=tool_input["title"],
            description=tool_input["description"],
            category=tool_input["category"],
            priority=tool_input["priority"],
        )
        return f"Created ticket {ticket.id} (priority: {ticket.priority}, status: {ticket.status})."

    return Tool(
        name="create_ticket",
        description=(
            "Open a support ticket for a human IT engineer. Use it when the user "
            "asks for a ticket, or agrees to one after the knowledge base did not "
            "solve the problem. Each call creates a new ticket, so call it once "
            "per problem. Never put passwords or one-time codes in a ticket."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "One-line summary of the problem."},
                "description": {
                    "type": "string",
                    "description": "What happens, since when, and what was already tried.",
                },
                "category": {"type": "string", "enum": list(CATEGORIES)},
                "priority": {
                    "type": "string",
                    "enum": list(PRIORITIES),
                    "description": (
                        "critical: outage for many people; high: one person fully "
                        "blocked; medium: degraded but can work; low: request or question."
                    ),
                },
            },
            "required": ["title", "description", "category", "priority"],
            "additionalProperties": False,
        },
        handler=handler,
    )


def _service_schema(services: ServiceManager) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {"service": {"type": "string", "enum": services.names()}},
        "required": ["service"],
        "additionalProperties": False,
    }


def build_check_service_status_tool(services: ServiceManager) -> Tool:
    def handler(tool_input: dict[str, Any]) -> str:
        service = services.status(tool_input["service"])
        return f"{service.name}: {service.status}. {service.detail}"

    return Tool(
        name="check_service_status",
        description="Read the current status of an internal service. Changes nothing.",
        input_schema=_service_schema(services),
        handler=handler,
    )


def build_restart_service_tool(services: ServiceManager) -> Tool:
    def handler(tool_input: dict[str, Any]) -> str:
        service = services.restart(tool_input["service"])
        return f"{service.name} restarted, status is now {service.status}."

    return Tool(
        name="restart_service",
        description=(
            "Restart an internal service, interrupting everyone who is using it. "
            "Check its status first and only restart if it is degraded or down. "
            "The system asks the user to approve before anything happens."
        ),
        input_schema=_service_schema(services),
        handler=handler,
        requires_confirmation=True,
    )


def default_registry(
    kb: KnowledgeBase | None = None,
    ticket_store: TicketStore | None = None,
    services: ServiceManager | None = None,
    confirm: ConfirmCallback | None = None,
    audit: AuditLog | None = None,
) -> ToolRegistry:
    kb = kb or KnowledgeBase.from_file()
    ticket_store = ticket_store or TicketStore()
    services = services or ServiceManager.from_file()
    return ToolRegistry(
        [
            build_knowledge_base_tool(kb),
            build_create_ticket_tool(ticket_store),
            build_check_service_status_tool(services),
            build_restart_service_tool(services),
        ],
        confirm=confirm,
        audit=audit or AuditLog(),
    )

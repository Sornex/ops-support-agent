import pytest

from ops_agent.tickets import TicketStore
from ops_agent.tools import default_registry

VALID = {
    "title": "VPN drops every 5 minutes",
    "description": "Since Monday. Reconnected and flushed DNS, no change.",
    "category": "network",
    "priority": "high",
}


def test_create_writes_a_ticket_that_can_be_read_back(tmp_path):
    store = TicketStore(tmp_path / "tickets")

    ticket = store.create(**VALID)

    assert ticket.id == "TCK-0001"
    assert ticket.status == "open"
    assert store.get("TCK-0001") == ticket


def test_ids_increase_and_skip_over_gaps(tmp_path):
    store = TicketStore(tmp_path)
    store.create(**VALID)
    store.create(**VALID)
    (tmp_path / "TCK-0001.json").unlink()

    assert store.create(**VALID).id == "TCK-0003"


@pytest.mark.parametrize(
    "field, value",
    [("title", "   "), ("description", ""), ("category", "coffee"), ("priority", "urgent")],
)
def test_invalid_input_is_rejected_and_nothing_is_written(tmp_path, field, value):
    store = TicketStore(tmp_path)

    with pytest.raises(ValueError):
        store.create(**{**VALID, field: value})
    assert list(tmp_path.iterdir()) == []


def test_unknown_ticket_returns_none(tmp_path):
    assert TicketStore(tmp_path).get("TCK-9999") is None


def test_create_ticket_tool_reports_the_new_id(tmp_path):
    registry = default_registry(ticket_store=TicketStore(tmp_path))

    result = registry.execute("create_ticket", VALID)

    assert not result.is_error
    assert "TCK-0001" in result.content
    assert (tmp_path / "TCK-0001.json").is_file()


def test_create_ticket_tool_turns_bad_input_into_an_error_result(tmp_path):
    registry = default_registry(ticket_store=TicketStore(tmp_path))

    result = registry.execute("create_ticket", {**VALID, "priority": "urgent"})

    assert result.is_error
    assert "priority" in result.content

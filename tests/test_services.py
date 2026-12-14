import pytest

from ops_agent.services import Service, ServiceManager
from ops_agent.tools import default_registry


def manager():
    return ServiceManager([Service("wiki", "down", "Not responding.")])


def test_default_services_file_loads():
    assert "wiki" in ServiceManager.from_file().names()


def test_unknown_service_is_rejected():
    with pytest.raises(ValueError):
        manager().status("mainframe")


def test_status_tool_needs_no_confirmation():
    result = default_registry(services=manager()).execute(
        "check_service_status", {"service": "wiki"}
    )

    assert not result.is_error
    assert "down" in result.content


@pytest.mark.parametrize(
    "confirm",
    [None, lambda name, tool_input: False, lambda name, tool_input: "yes"],
    ids=["no-callback", "declined", "truthy-but-not-true"],
)
def test_restart_is_blocked_without_explicit_approval(confirm):
    services = manager()
    registry = default_registry(services=services, confirm=confirm)

    result = registry.execute("restart_service", {"service": "wiki"})

    assert result.is_error
    assert "not approve" in result.content
    assert services.status("wiki").status == "down"


def test_approved_restart_runs_and_shows_the_user_what_it_will_do():
    asked = []
    services = manager()

    def approve(name, tool_input):
        asked.append((name, tool_input))
        return True

    result = default_registry(services=services, confirm=approve).execute(
        "restart_service", {"service": "wiki"}
    )

    assert not result.is_error
    assert services.status("wiki").status == "healthy"
    assert asked == [("restart_service", {"service": "wiki"})]

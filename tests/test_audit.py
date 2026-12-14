import pytest

from ops_agent.audit import AuditLog
from ops_agent.services import Service, ServiceManager
from ops_agent.tools import default_registry

RESTART = ("restart_service", {"service": "wiki"})


def manager():
    return ServiceManager([Service("wiki", "down", "Not responding.")])


def outcomes(log):
    return [(e["tool"], e["outcome"]) for e in log.entries()]


def test_missing_log_has_no_entries(tmp_path):
    assert AuditLog(tmp_path / "none.log").entries() == []


def test_successful_call_is_logged_with_input_and_result(tmp_path):
    log = AuditLog(tmp_path / "audit.log")
    registry = default_registry(services=manager(), audit=log)

    registry.execute("check_service_status", {"service": "wiki"})

    [entry] = log.entries()
    assert entry["tool"] == "check_service_status"
    assert entry["input"] == {"service": "wiki"}
    assert entry["outcome"] == "success"
    assert "down" in entry["detail"]
    assert entry["time"]


def test_denied_and_approved_restarts_are_both_visible(tmp_path):
    log = AuditLog(tmp_path / "audit.log")
    answers = iter([False, True])
    registry = default_registry(
        services=manager(), audit=log, confirm=lambda *_: next(answers)
    )

    registry.execute(*RESTART)
    registry.execute(*RESTART)

    assert outcomes(log) == [
        ("restart_service", "denied"),
        ("restart_service", "approved"),
        ("restart_service", "success"),
    ]


def test_failures_and_unknown_tools_are_logged(tmp_path):
    log = AuditLog(tmp_path / "audit.log")
    registry = default_registry(services=manager(), audit=log)

    registry.execute("check_service_status", {"service": "mainframe"})
    registry.execute("delete_everything", {})

    assert outcomes(log) == [
        ("check_service_status", "error"),
        ("delete_everything", "error"),
    ]


def test_restart_does_not_run_if_it_cannot_be_logged(tmp_path):
    services = manager()
    # A directory where the log file should be makes every write fail.
    registry = default_registry(
        services=services, audit=AuditLog(tmp_path), confirm=lambda *_: True
    )

    with pytest.raises(OSError):
        registry.execute(*RESTART)
    assert services.status("wiki").status == "down"

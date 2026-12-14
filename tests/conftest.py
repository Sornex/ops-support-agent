import pytest


@pytest.fixture(autouse=True)
def isolated_audit_log(tmp_path, monkeypatch):
    """Keep tests from writing to the real audit.log."""
    monkeypatch.setattr("ops_agent.audit.DEFAULT_AUDIT_PATH", tmp_path / "audit.log")

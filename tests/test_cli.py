import anthropic
import httpx2
import pytest

from ops_agent.agent import AgentReply, ToolCall
from ops_agent.cli import make_confirm, run_chat


def scripted(*answers):
    """An input() replacement that returns answers in order, then hits EOF."""
    remaining = list(answers)

    def input_fn(_prompt):
        if not remaining:
            raise EOFError
        return remaining.pop(0)

    return input_fn


class FakeAgent:
    def __init__(self, *results):
        self._results = list(results)
        self.received = []

    def run(self, message):
        self.received.append(message)
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.mark.parametrize(
    "answer, approved",
    [("y", True), (" YES ", True), ("", False), ("n", False), ("sure", False)],
)
def test_only_an_explicit_yes_approves(answer, approved):
    output = []
    confirm = make_confirm(scripted(answer), output.append)

    assert confirm("restart_service", {"service": "wiki"}) is approved
    assert "restart_service(service=wiki)" in output[0]


def test_closed_input_declines():
    confirm = make_confirm(scripted(), lambda _text: None)
    assert confirm("restart_service", {"service": "wiki"}) is False


def test_chat_shows_tool_calls_and_answer_and_skips_blank_lines():
    reply = AgentReply(
        text="Flush your DNS cache [vpn-002].",
        stop_reason="end_turn",
        tool_calls=[ToolCall("search_knowledge_base", {"query": "vpn"}, "...", False)],
    )
    agent = FakeAgent(reply)
    output = []

    code = run_chat(agent, scripted("", "vpn broken", "exit"), output.append)

    assert code == 0
    assert agent.received == ["vpn broken"]
    assert "  [tool] search_knowledge_base: ok" in output
    assert any("[vpn-002]" in line for line in output)


def test_api_error_keeps_the_chat_running():
    error = anthropic.APIConnectionError(request=httpx2.Request("POST", "http://test"))
    agent = FakeAgent(error, AgentReply(text="back", stop_reason="end_turn"))
    output = []

    run_chat(agent, scripted("one", "two"), output.append)

    assert agent.received == ["one", "two"]
    assert any("Request failed" in line for line in output)


def test_missing_credentials_exit_with_a_hint():
    agent = FakeAgent(TypeError("Could not resolve authentication method."))
    output = []

    assert run_chat(agent, scripted("hi"), output.append) == 1
    assert any(".env" in line for line in output)

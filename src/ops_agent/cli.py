"""Command-line chat interface for the agent."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

import anthropic

from ops_agent.agent import AgentReply, OpsAgent
from ops_agent.tools import ConfirmCallback

InputFn = Callable[[str], str]
OutputFn = Callable[[str], None]

EXIT_COMMANDS = {"exit", "quit"}
NO_CREDENTIALS_HINT = "Set ANTHROPIC_API_KEY in the .env file (see .env.example)."


def make_confirm(input_fn: InputFn, output_fn: OutputFn) -> ConfirmCallback:
    """Ask the person at the keyboard. Anything but an explicit yes is a no."""

    def confirm(name: str, tool_input: dict[str, Any]) -> bool:
        arguments = ", ".join(f"{key}={value}" for key, value in tool_input.items())
        output_fn(f"\nThe agent wants to run: {name}({arguments})")
        try:
            answer = input_fn("Approve? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            return False
        return answer.strip().lower() in {"y", "yes"}

    return confirm


def print_reply(reply: AgentReply, output_fn: OutputFn) -> None:
    for call in reply.tool_calls:
        status = "failed" if call.is_error else "ok"
        output_fn(f"  [tool] {call.name}: {status}")
    output_fn(f"\nAgent: {reply.text}")


def run_chat(agent: OpsAgent, input_fn: InputFn = input, output_fn: OutputFn = print) -> int:
    output_fn("Ops Support Agent. Describe your problem, or type 'exit' to quit.")
    while True:
        try:
            message = input_fn("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if message.lower() in EXIT_COMMANDS:
            return 0
        if not message:
            continue

        try:
            reply = agent.run(message)
        except (anthropic.AuthenticationError, TypeError) as exc:
            # The SDK raises TypeError when it finds no credentials at all.
            if isinstance(exc, TypeError) and "authentication" not in str(exc):
                raise
            output_fn(f"Could not authenticate. {NO_CREDENTIALS_HINT}")
            return 1
        except anthropic.APIError as exc:
            output_fn(
                f"Request failed: {exc.message} "
                "Any actions already taken are recorded in audit.log."
            )
            continue
        print_reply(reply, output_fn)


def main() -> None:
    # Don't crash on characters the Windows console can't show.
    sys.stdout.reconfigure(errors="replace")
    agent = OpsAgent.from_env(confirm=make_confirm(input, print))
    sys.exit(run_chat(agent))


if __name__ == "__main__":
    main()

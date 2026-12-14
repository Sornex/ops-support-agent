# Ops Support Agent

An AI support agent that answers IT/ops questions from a knowledge base and can
safely take action — creating tickets, checking service status, restarting
services — through explicit, logged tool calls with human confirmation on
anything destructive.

Built to demonstrate practical **agentic tool use**: an LLM that doesn't just
chat, but plans which tool to call, calls it, and reports back — with
guardrails so it never does anything risky without confirmation.

## Why this exists

Most "AI agent" demos are RAG chatbots with no side effects. This one actually
*does* things — but anything disruptive (like restarting a service) runs only
after the user explicitly approves it. The check lives in code, not in the
prompt, so the model cannot approve its own action. That guardrail pattern is
the interesting part of this project.

Service status and restarts are **simulated**: no real systems are touched.

## Features (planned / in progress)

- [x] Knowledge-base lookup (FAQ-style retrieval, no vector DB needed for v1)
- [x] Claude API integration with tool use (function calling)
- [x] `create_ticket` tool — logs a structured support ticket to disk
- [x] `check_service_status` tool — read-only, safe to call anytime
- [x] `restart_service` tool — destructive, requires explicit confirmation
- [x] Full audit log of every tool call the agent makes (`audit.log`, JSON lines)
- [x] CLI chat interface

## Tech stack

- Python 3.11+
- [Anthropic Claude API](https://docs.anthropic.com/) (tool use / function calling)
- No framework — the agent loop is written by hand to keep the mechanics visible

## Project structure

```
ops-support-agent/
├── src/ops_agent/
│   ├── agent.py            # Core agent loop (Claude API + tool dispatch)
│   ├── tools.py             # Tool definitions and implementations
│   ├── tickets.py           # File-based ticket store
│   ├── services.py          # Simulated service manager
│   ├── audit.py             # Audit log of tool calls
│   ├── knowledge_base.py    # FAQ lookup
│   └── cli.py                # Command-line chat interface
├── data/
│   ├── knowledge_base.json  # Sample support FAQ
│   └── services.json        # Sample service states
└── tests/
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -e .
cp .env.example .env           # add your ANTHROPIC_API_KEY
```

## Usage

```bash
ops-agent
```

Things to try:

- `My VPN connects but internal sites don't load` — answers from the knowledge base
- `That didn't help, open a ticket` — creates a file in `tickets/`
- `The wiki keeps returning 502, can you fix it?` — checks the status, then asks
  you to approve the restart (`y` to allow, anything else to refuse)

Every tool call is recorded in `audit.log`. To run the tests:

```bash
pip install pytest
pytest
```

## Status

Early development — building this incrementally, one commit per working
step. See commit history for progress.

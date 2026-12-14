# Ops Support Agent

[![tests](https://github.com/Sornex/ops-support-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/Sornex/ops-support-agent/actions/workflows/tests.yml)

A command-line AI agent for IT support. It answers questions from a knowledge
base and can act: open tickets, check service status and restart services.
Anything disruptive runs only after a person approves it.

Service status and restarts are **simulated**: no real systems are touched.

## Why this exists

A chatbot that only answers is low-risk. An agent that can *act* needs limits it
cannot talk its way around. This project is a small, readable example of that:
the approval check lives in code, not in the prompt, so the model can request a
restart but cannot approve it.

## How it works

```mermaid
flowchart TD
    U[User message] --> M[Claude]
    M -->|final answer| A[Reply to user]
    M -->|tool call| R[Tool registry]
    R --> D{Needs approval?}
    D -->|no| X[Run tool]
    D -->|yes| H{User says yes?}
    H -->|yes| X
    H -->|no| N[Refuse]
    X -->|result| M
    N -->|error result| M
```

| Tool | What it does | Approval |
|---|---|---|
| `search_knowledge_base` | Keyword search over the support FAQ | no |
| `create_ticket` | Saves a ticket as a JSON file in `tickets/` | no |
| `check_service_status` | Reads a service's state | no |
| `restart_service` | Restarts a service (simulated) | **yes** |

## Design decisions

- **Guardrail in code.** Without an explicit `True` from the confirmation
  callback, a destructive tool does not run. No callback means no.
- **Audit log.** Every tool call, including refusals, is appended to
  `audit.log`. An approval is written *before* the action runs, so if the log
  cannot be written, nothing happens.
- **Errors go back to the model.** A failing or unknown tool returns an error
  result the model can react to, instead of crashing the chat.
- **Bounded loop.** A request stops after 10 model turns.
- **No framework.** The agent loop is written by hand to keep it visible.
- **No vector database.** Weighted keyword overlap is enough for a small FAQ and
  is easy to test.

## Setup

Requires Python 3.11+ and an [Anthropic API key](https://platform.claude.com/)
(API usage is billed).

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # macOS / Linux
pip install -e .
cp .env.example .env          # add your ANTHROPIC_API_KEY
```

The model defaults to `claude-opus-5`; set `OPS_AGENT_MODEL` to change it.

## Usage

```bash
ops-agent
```

Things to try:

- `My VPN connects but internal sites don't load`: answers from the knowledge base
- `That didn't help, open a ticket`: creates a file in `tickets/`
- `The wiki keeps returning 502, can you fix it?`: checks the status, then asks
  you to approve the restart (`y` to allow, anything else to refuse)

## Tests

The tests use a fake API client, so they need no key and cost nothing.

```bash
pip install -e ".[dev]"
pytest
```

## Project structure

```
ops-support-agent/
├── src/ops_agent/
│   ├── agent.py           # Agent loop: Claude API and tool dispatch
│   ├── tools.py           # Tool registry, approval check, tool definitions
│   ├── tickets.py         # File-based ticket store
│   ├── services.py        # Simulated service manager
│   ├── audit.py           # Audit log
│   ├── knowledge_base.py  # FAQ search
│   └── cli.py             # Chat interface
├── data/
│   ├── knowledge_base.json
│   └── services.json
└── tests/
```

## Limitations

- Services are simulated, and their state resets on restart of the agent.
- Knowledge-base search matches words only and understands English queries best.
- Tool inputs, including ticket text, are logged unfiltered.

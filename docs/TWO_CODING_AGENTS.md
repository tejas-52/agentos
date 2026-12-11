# Two coding agents, one memory

AgentOS lets two coding agents, say Claude Code and Cursor (or two Claude Code sessions), share what they learn while they work on the same repo.

## 1. Start AgentOS

```bash
python -m agentos serve          # http://127.0.0.1:8765, MCP at /mcp
```

## 2. Connect the agents

This repo already contains the configs:

- **Claude Code** reads `.mcp.json` (project scope) and `CLAUDE.md`. Or add the server yourself:
  `claude mcp add --transport http agentos http://127.0.0.1:8765/mcp`
- **Cursor** reads `.cursor/mcp.json`, and agents that follow `AGENTS.md` pick up the rules.

If you started the server with a token (`AGENTOS_TOKEN`), add the header to each config:
`"headers": {"Authorization": "Bearer <your token>"}`.

## 3. A two-minute script to record

| Agent | Prompt to type |
|---|---|
| Claude Code (name `claude-code`) | "Read `agentos/guard.py` and remember the maximum text length a memory can have, as a fact with subject `guard`, attribute `max-text`." |
| Cursor (name `cursor`) | "What is the maximum memory text length? Use AgentOS recall before reading any code." It answers from Claude Code's memory without opening the file. |
| Cursor | "Change MAX_TEXT to 4000 in guard.py and record the new value in AgentOS with higher confidence." The fact is superseded. |
| Claude Code | "Check your AgentOS inbox." It is told its belief changed, and by whom. |
| Both | "Claim the task 'add a CHANGELOG entry'." One wins, one is refused. |

Keep the AgentOS board open at http://127.0.0.1:8765 next to the editors: every step appears live in the graph.

## Can't record two editors?

`python examples/two_agents.py` runs the same idea headless: two agents, each step in its own OS process with its own MCP session, sharing one AgentOS server.

"""A separate process acting as an agent through AgentOS's MCP endpoint.

    python -m agentos serve          # terminal 1
    python examples/mcp_agent.py     # terminal 2

Any MCP client (Claude Code, Cursor, your own agent) does the same thing.
"""
import asyncio
import json
import sys

try:
    from mcp.client.streamable_http import streamable_http_client as _http
except ImportError:  # MCP SDK 1.x
    from mcp.client.streamable_http import streamablehttp_client as _http
from mcp import ClientSession

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/mcp"


def _data(res):
    if getattr(res, "structured_content", None) or getattr(res, "structuredContent", None):
        sc = getattr(res, "structured_content", None) or getattr(res, "structuredContent")
        return sc.get("result", sc)
    return [json.loads(c.text) for c in res.content if getattr(c, "text", None)]


async def main():
    async with _http(URL) as streams:
        read, write = streams[0], streams[1]
        async with ClientSession(read, write) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("tools:", ", ".join(t.name for t in tools.tools))
            await s.call_tool("register_agent", {"name": "Ext", "role": "external MCP agent", "color": "#111111"})
            r = await s.call_tool("recall", {"agent": "Ext", "query": "what browsers do we support?", "k": 3})
            for m in _data(r):
                print(f"  recall {m['score']:.2f} [{m['via']}] {m['author']}: {m['text']}")
            r = await s.call_tool("remember", {"agent": "Ext", "text": "Customer success confirmed Safari 15 users on the enterprise plan",
                                               "subject": "safari", "attribute": "min-version", "value": "15", "confidence": 0.8})
            print("  remember ->", _data(r))
            r = await s.call_tool("cypher", {"query": "MATCH (a:Agent)-[:WROTE]->(m:Memory) RETURN a.name AS agent, count(m) AS memories ORDER BY memories DESC"})
            print("  cypher ->", _data(r))


asyncio.run(main())

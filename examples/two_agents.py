"""Two agents, two separate processes, one AgentOS memory, all over MCP.

    python examples/two_agents.py

Starts AgentOS on a temporary store, then runs every agent step as its own
OS process with its own MCP session, the way two coding agents (Claude Code
and Cursor, say) would share memory. Nothing is shared between the agents
except the AgentOS server.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------- one agent step (child process)
async def step(url: str, agent: str, action: str, arg: str):
    try:
        from mcp.client.streamable_http import streamable_http_client as http
    except ImportError:  # MCP SDK 1.x
        from mcp.client.streamable_http import streamablehttp_client as http
    from mcp import ClientSession

    async with http(url) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()

            async def call(tool, **kw):
                r = await s.call_tool(tool, kw)
                sc = getattr(r, "structured_content", None) or getattr(r, "structuredContent", None)
                if sc is not None:
                    return sc.get("result", sc)
                return [json.loads(c.text) for c in r.content if getattr(c, "text", None)]

            await call("register_agent", name=agent, role="coding agent")
            a = json.loads(arg) if arg else {}
            if action == "remember":
                out = await call("remember", agent=agent, **a)
            elif action == "recall":
                out = await call("recall", agent=agent, query=a["query"], k=3)
            elif action == "inbox":
                out = await call("inbox", agent=agent)
            elif action == "claim":
                out = await call("claim_task", agent=agent, task_id=a["task"])
            elif action == "add_task":
                out = await call("add_task", title=a["title"])
            elif action == "why":
                out = await call("why", memory_id=a["id"])
            else:
                out = {"error": "unknown action"}
            if action in ("remember", "claim", "add_task", "why") and isinstance(out, list) and len(out) == 1:
                out = out[0]
            if action in ("recall", "inbox") and isinstance(out, list) and len(out) == 1 and isinstance(out[0], list):
                out = out[0]
            print(json.dumps({"pid": os.getpid(), "out": out}, default=str))


def run_step(url, agent, action, arg=None, wait=True):
    cmd = [sys.executable, __file__, "--child", url, agent, action, json.dumps(arg or {})]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(ROOT))
    if not wait:
        return p
    return collect(p)


def collect(p):
    out, err = p.communicate(timeout=60)
    line = [l for l in out.splitlines() if l.startswith("{")]
    if not line:
        raise RuntimeError(err[-800:])
    return json.loads(line[-1])


# --------------------------------------------------------------------------- orchestration (parent)
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    port = free_port()
    url = f"http://127.0.0.1:{port}/mcp"
    store = os.path.join(tempfile.mkdtemp(prefix="agentos-two-"), "shared.rl")
    server = subprocess.Popen([sys.executable, "-m", "agentos", "--store", store, "serve", "--port", str(port)],
                              cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        print(f"AgentOS server pid {server.pid} on {url}\n")

        pids = set()

        def show(who, msg, r):
            pids.add(r["pid"])
            print(f"[{who:<4} pid {r['pid']}] {msg}")

        r = run_step(url, "Ada", "remember", {"text": "The payments API rate limit is 100 requests per minute",
                                              "subject": "payments-api", "attribute": "rate-limit", "value": "100/min",
                                              "confidence": 0.6, "entities": ["payments-api"]})
        show("Ada", f"remembers the rate limit is 100/min  -> {r['out']['outcome']}", r)
        fact1 = r["out"]["id"]

        r = run_step(url, "Bo", "recall", {"query": "what is the payments api rate limit?"})
        show("Bo", f"recalls (different process): \"{r['out'][0]['text']}\" by {r['out'][0]['author']}", r)

        r = run_step(url, "Bo", "remember", {"text": "Load test shows the payments API rate limit is actually 60 requests per minute",
                                             "subject": "payments-api", "attribute": "rate-limit", "value": "60/min",
                                             "confidence": 0.9, "entities": ["payments-api"], "evidence": [fact1]})
        show("Bo", f"measures 60/min and writes it  -> {r['out']['outcome']} (Ada's fact replaced)", r)

        r = run_step(url, "Ada", "inbox")
        a = r["out"][0] if r["out"] else None
        show("Ada", f"checks inbox -> alert: \"{a['you_believed']}\" is now \"{a['now_true']}\" ({a['updated_by']})" if a else "inbox empty", r)

        r = run_step(url, "Ada", "add_task", {"title": "Add retry with backoff to the payments client"})
        task = r["out"]["id"]
        p1 = run_step(url, "Ada", "claim", {"task": task}, wait=False)
        p2 = run_step(url, "Bo", "claim", {"task": task}, wait=False)
        r1, r2 = collect(p1), collect(p2)
        for who, rr in (("Ada", r1), ("Bo", r2)):
            show(who, "claims the retry task at the same time -> " + ("WON" if rr["out"]["ok"] else f"refused ({rr['out']['reason']})"), rr)

        wins = sum(x["out"]["ok"] for x in (r1, r2))
        print(f"\nResult: {len(pids)} separate agent processes, 1 shared Relate store, {wins} winner for the task, "
              f"and Ada learned about Bo's correction without being in the same process.")
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        asyncio.run(step(*sys.argv[2:6]))
    else:
        main()

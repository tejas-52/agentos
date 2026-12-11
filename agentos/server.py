"""One process owns the Relate store; every agent shares it through here.

  /           web UI (landing + live dashboard)
  /api/*      JSON API for the UI and plain HTTP agents
  /api/events server-sent events: the UI updates as agents write
  /mcp        MCP (streamable HTTP) so Claude Code, Cursor or any MCP agent
              can remember / recall / claim tasks in the same graph

Relate allows one writer per store, so this server is that writer. Many
agents in many processes connect to it instead of opening the file.
"""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path
from typing import Any

from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse

from .crew import run_live, run_scripted
from .llm import LLM
from .store import AgentOSError, MemoryStore

try:  # MCP SDK 2.x
    from mcp.server.mcpserver import MCPServer as _MCP
except ImportError:  # MCP SDK 1.x
    from mcp.server.fastmcp import FastMCP as _MCP

WEB = Path(__file__).resolve().parent.parent / "web"
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")


def build_mcp(store: MemoryStore):
    mcp = _MCP(
        "agentos",
        instructions=(
            "AgentOS is shared memory for a crew of AI agents, stored in a Relate graph. "
            "Always pass your own agent name. Before working: recall() and inbox(). "
            "Write durable findings with remember(); give subject/attribute/value for facts that have a value, "
            "so AgentOS can detect updates and disagreements. Claim tasks before doing them."
        ),
    )

    @mcp.tool()
    def register_agent(name: str, role: str = "", color: str = "#C6F432") -> dict:
        """Join the crew (idempotent)."""
        return store.register_agent(name, role, color)

    @mcp.tool()
    def remember(agent: str, text: str, kind: str = "fact", subject: str = "", attribute: str = "",
                 value: str = "", confidence: float = 0.7, entities: list[str] | None = None,
                 evidence: list[str] | None = None, task: str = "") -> dict:
        """Write a memory to the shared graph. Returns outcome: new | confirmed | superseded | contradiction."""
        return store.remember(agent, text, kind=kind, subject=subject or None, attribute=attribute or None,
                              value=value if value != "" else None, confidence=confidence,
                              entities=entities or [], evidence=evidence or [], task=task or None)

    @mcp.tool()
    def recall(agent: str, query: str, k: int = 6, hops: int = 1) -> list[dict]:
        """Find active memories by meaning, then expand through related entities in the graph."""
        return store.recall(agent, query, k=k, hops=hops)

    @mcp.tool()
    def inbox(agent: str) -> list[dict]:
        """Beliefs you read that another agent has since superseded."""
        return store.inbox(agent)

    @mcp.tool()
    def ack(agent: str, memory_id: str) -> dict:
        """Mark a memory as read (clears the matching inbox alert)."""
        return store.ack(agent, memory_id)

    @mcp.tool()
    def conflicts() -> list[dict]:
        """Open contradictions between agents."""
        return store.conflicts()

    @mcp.tool()
    def resolve(agent: str, winner_id: str, loser_id: str, reason: str = "") -> dict:
        """Settle a contradiction: the loser becomes superseded by the winner."""
        return store.resolve(agent, winner_id, loser_id, reason)

    @mcp.tool()
    def why(memory_id: str) -> dict:
        """Provenance: author, evidence chain, what it replaced, confirmations, disputes, readers."""
        return store.why(memory_id)

    @mcp.tool()
    def believed_at(agent: str, moment: int = 0) -> list[dict]:
        """Time travel: what this agent had read by `moment` (0 = now) and which of it was already outdated."""
        return store.believed_at(agent, moment or None)

    @mcp.tool()
    def needs_review() -> list[dict]:
        """Work that rests on facts which have since been replaced."""
        return store.needs_review()

    @mcp.tool()
    def add_task(title: str, depends_on: list[str] | None = None) -> dict:
        """Create a task, optionally depending on other task ids."""
        return store.add_task(title, depends_on or [])

    @mcp.tool()
    def claim_task(agent: str, task_id: str) -> dict:
        """Atomically claim an open, unblocked task. Only one agent can win."""
        return store.claim_task(agent, task_id)

    @mcp.tool()
    def release_task(agent: str, task_id: str, reason: str = "") -> dict:
        """Hand a claimed task back."""
        return store.release_task(agent, task_id, reason)

    @mcp.tool()
    def complete_task(agent: str, task_id: str, note: str = "", evidence: list[str] | None = None) -> dict:
        """Finish a task and leave a handoff note in shared memory."""
        return store.complete_task(agent, task_id, note, evidence or [])

    @mcp.tool()
    def list_tasks() -> list[dict]:
        """All tasks with status, owner and dependencies."""
        return store.tasks()

    @mcp.tool()
    def post(agent: str, text: str, mentions: list[str] | None = None) -> dict:
        """Say something in the crew chat, optionally linking memory ids."""
        return store.post(agent, text, mentions or [])

    @mcp.tool()
    def cypher(query: str, params: dict | None = None) -> list[dict]:
        """Run a read-only Cypher query against the shared graph."""
        return store.query(query, params or {})

    return mcp



LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient"}


class Security:
    """ASGI middleware in front of the API and MCP.

    * Host check: only the addresses we serve on (blocks DNS rebinding).
    * Cross-site check: a state-changing request must come from this page
      (same Origin) and be JSON, so a website you visit can't POST to your
      local AgentOS (text/plain "simple" requests skip CORS preflight).
    * Token: when AGENTOS_TOKEN is set, every /api and /mcp call needs it
      (Authorization: Bearer, X-AgentOS-Token, or ?token= for EventSource).
      The web page served to a loopback browser gets it injected.
    """

    def __init__(self, app, token: str | None, hosts: set[str]):
        self.app, self.token, self.hosts = app, token, hosts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path, method = scope["path"], scope["method"]
        h = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        host = h.get("host", "")
        client = (scope.get("client") or ("", 0))[0]

        async def deny(code, msg):
            await JSONResponse({"error": msg}, status_code=code)(scope, receive, send)

        if host and host not in self.hosts:
            return await deny(421, "unknown host")
        guarded = path.startswith("/api") or path.startswith("/mcp")
        if guarded and method not in ("GET", "HEAD", "OPTIONS"):
            origin = h.get("origin")
            if origin and origin.split("://", 1)[-1] not in self.hosts:
                return await deny(403, "cross-site request refused")
            if path.startswith("/api") and "application/json" not in h.get("content-type", ""):
                return await deny(415, "send JSON (Content-Type: application/json)")
        if guarded and self.token and path != "/api/info":
            from urllib.parse import parse_qs
            qs = parse_qs(scope.get("query_string", b"").decode())
            got = h.get("x-agentos-token") or (h.get("authorization", "")[7:] if h.get("authorization", "").lower().startswith("bearer ") else "") \
                or (qs.get("token") or [""])[0]
            import hmac
            if not hmac.compare_digest(got, self.token):
                return await deny(401, "missing or wrong AgentOS token")
        scope.setdefault("state", {})["loopback"] = client in LOOPBACK
        return await self.app(scope, receive, send)

def create_app(store_path: str, token: str | None = None, host: str = "127.0.0.1", port: int = 8765,
               allow_reset: bool = True):
    store = MemoryStore(store_path)
    mcp = build_mcp(store)
    app = mcp.streamable_http_app()
    subscribers: set[asyncio.Queue] = set()
    loop_ref: dict[str, Any] = {}
    running = {"job": None}

    def fanout(evt: dict):
        loop = loop_ref.get("loop")
        if not loop:
            return
        for q in list(subscribers):
            loop.call_soon_threadsafe(q.put_nowait, evt)

    store.on_event(fanout)

    def body(fn):
        async def handler(request: Request):
            loop_ref.setdefault("loop", asyncio.get_running_loop())
            try:
                raw = await request.body() if request.method == "POST" else b""
                if len(raw) > 64_000:
                    return JSONResponse({"error": "request too large"}, status_code=413)
                data = json.loads(raw) if raw else {}
                if not isinstance(data, dict):
                    raise ValueError("expected a JSON object")
                out = await asyncio.to_thread(fn, request, data)
                return JSONResponse(out)
            except (AgentOSError, KeyError, ValueError, TypeError) as e:
                return JSONResponse({"error": str(e)}, status_code=400)

        return handler

    async def index(request: Request):
        loop_ref.setdefault("loop", asyncio.get_running_loop())
        html = (WEB / "index.html").read_text(encoding="utf-8")
        html = html.replace('<meta name="agentos-server" content="">', '<meta name="agentos-server" content="1">')
        if token and (request.client and request.client.host in LOOPBACK):
            html = html.replace('<meta name="agentos-token" content="">', f'<meta name="agentos-token" content="{token}">')
        return HTMLResponse(html, headers={"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                                           "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})

    async def snapshot_js(request: Request):
        f = WEB / "snapshot.js"
        return FileResponse(f) if f.exists() else Response("", media_type="text/javascript")

    async def events(request: Request):
        loop_ref.setdefault("loop", asyncio.get_running_loop())
        q: asyncio.Queue = asyncio.Queue()
        subscribers.add(q)

        async def gen():
            try:
                yield "event: hello\ndata: {}\n\n"
                while True:
                    try:
                        evt = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {json.dumps(evt, default=str)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
            finally:
                subscribers.discard(q)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    def _start(job, name):
        if running["job"] and running["job"].is_alive():
            raise AgentOSError("a crew run is already in progress")
        t = threading.Thread(target=job, name=name, daemon=True)
        running["job"] = t
        t.start()
        return {"started": name}

    def _may_reset(request):
        if not allow_reset:
            raise AgentOSError("resetting the store is disabled (started with --no-reset)")
        if not (request.client and request.client.host in LOOPBACK):
            raise AgentOSError("resetting the store is only allowed from this machine")

    def demo(request, data):
        _may_reset(request)
        pace = max(0.0, min(8.0, float(data.get("pace", 1.4))))
        store.reset()
        return _start(lambda: run_scripted(store, pace=pace, log=lambda s: None), "scripted")

    def live(request, data):
        llm = LLM()
        if not llm.available:
            raise AgentOSError("NEBIUS_API_KEY is not set; add it to .env")
        mission = (data.get("mission") or "").strip()[:300] or "Add CSV export to the reports page"
        if data.get("reset", True):
            _may_reset(request)
            store.reset()
        # keep the run's log in the server's console instead of discarding it
        return _start(lambda: run_live(store, mission, llm, log=lambda s: print(s, flush=True)), "live")

    routes = [
        ("/", index, ["GET"]),
        ("/api/events", events, ["GET"]),
        ("/snapshot.js", snapshot_js, ["GET"]),
        ("/api/state", body(lambda r, d: store.snapshot()), ["GET"]),
        ("/api/info", body(lambda r, d: {"store": Path(store.path).name, "llm": LLM().available, "model": LLM().model,
                                          "token_required": bool(token), "guard": __import__("agentos.guard", fromlist=["mode"]).mode(),
                                          "running": bool(running["job"] and running["job"].is_alive())}), ["GET"]),
        ("/api/recall", body(lambda r, d: store.recall(d.get("agent", "You"), d["query"], k=int(d.get("k", 6)),
                                                        mark_read=d.get("agent", "You") != "You")), ["POST"]),
        ("/api/remember", body(lambda r, d: store.remember(d.get("agent", "You"), d["text"], subject=d.get("subject"),
                                                            attribute=d.get("attribute"), value=d.get("value"),
                                                            confidence=float(d.get("confidence", 0.7)))), ["POST"]),
        ("/api/why", body(lambda r, d: store.why(d["id"])), ["POST"]),
        ("/api/at", body(lambda r, d: store.believed_at(d["agent"], int(d["moment"]) if d.get("moment") else None)), ["POST"]),
        ("/api/review", body(lambda r, d: store.needs_review()), ["GET"]),
        ("/api/resolve", body(lambda r, d: store.resolve(d.get("agent", "You"), d["winner"], d["loser"], d.get("reason", ""))), ["POST"]),
        ("/api/demo", body(demo), ["POST"]),
        ("/api/live", body(live), ["POST"]),
    ]
    from starlette.routing import Route

    for path, fn, methods in reversed(routes):
        app.router.routes.insert(0, Route(path, fn, methods=methods))
    from starlette.staticfiles import StaticFiles
    from starlette.routing import Mount

    app.router.routes.append(Mount("/web", app=StaticFiles(directory=str(WEB)), name="web"))
    app.router.routes.append(Mount("/relate", app=StaticFiles(directory=str(WEB / "relate")), name="relate"))
    app.state.store = store
    hosts = {f"{h}:{port}" for h in {host, "127.0.0.1", "localhost", "[::1]"}} | {"testserver", "testclient"}
    secured = Security(app, token, hosts)
    secured.state = app.state
    secured.store = store
    return secured


def serve(store_path: str, host: str = "127.0.0.1", port: int = 8765, token: str | None = None,
          allow_reset: bool = True):
    import os
    import uvicorn

    from .llm import load_env

    load_env()
    token = token or os.environ.get("AGENTOS_TOKEN") or None
    if host not in ("127.0.0.1", "localhost", "::1") and not token:
        raise SystemExit("Refusing to listen on a network address without a token. "
                         "Set AGENTOS_TOKEN in .env or pass --token.")
    app = create_app(store_path, token=token, host=host, port=port, allow_reset=allow_reset)
    print(f"AgentOS on http://{host}:{port}   (MCP: http://{host}:{port}/mcp)   store: {store_path}")
    print(f"  token: {'required' if token else 'off (local only)'}   data guard: "
          f"{__import__('agentos.guard', fromlist=['mode']).mode()}   reset: {'allowed from this machine' if allow_reset else 'disabled'}")
    uvicorn.run(app, host=host, port=port, log_level="warning")

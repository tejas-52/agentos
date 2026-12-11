"""agentos command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .store import DEFAULT_STORE, MemoryStore

ROOT = Path(__file__).resolve().parent.parent


def _p(obj):
    print(json.dumps(obj, indent=2, default=str, ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="agentos", description="Shared graph memory for AI agents, on Relate.")
    ap.add_argument("--store", default=os.environ.get("AGENTOS_STORE", DEFAULT_STORE),
                    help="Relate store file (default: data/agentos.rl)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run the scripted 5-agent story (no API key) into a fresh store")
    d.add_argument("--pace", type=float, default=0.0)
    s = sub.add_parser("serve", help="web UI + HTTP API + MCP endpoint")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--token", default=None, help="require this token for API/MCP (or set AGENTOS_TOKEN)")
    s.add_argument("--no-reset", action="store_true", help="disable the demo/live buttons that rebuild the store")
    c = sub.add_parser("crew", help="run the crew live on Nebius Token Factory")
    c.add_argument("mission")
    c.add_argument("--keep", action="store_true", help="keep existing memories instead of starting fresh")
    c.add_argument("--model", default=None)
    c.add_argument("--transcript", default=None, help="write a markdown transcript, e.g. docs/live-run.md")
    sub.add_parser("check", help="preflight: Relate, store, data guard, Nebius key and model")
    r = sub.add_parser("recall", help="recall as an agent")
    r.add_argument("agent")
    r.add_argument("query")
    r.add_argument("-k", type=int, default=6)
    m = sub.add_parser("remember", help="write a memory")
    m.add_argument("agent")
    m.add_argument("text")
    m.add_argument("--subject")
    m.add_argument("--attribute")
    m.add_argument("--value")
    m.add_argument("--confidence", type=float, default=0.7)
    i = sub.add_parser("inbox", help="stale-belief alerts for an agent")
    i.add_argument("agent")
    w = sub.add_parser("why", help="provenance of a memory")
    w.add_argument("memory_id")
    q = sub.add_parser("cypher", help="read-only Cypher")
    q.add_argument("query")
    sub.add_parser("conflicts", help="open contradictions")
    t = sub.add_parser("at", help="time travel: what an agent believed at a moment")
    t.add_argument("agent")
    t.add_argument("moment", type=int, nargs="?", default=None)
    sub.add_parser("review", help="work resting on facts that were replaced")
    sub.add_parser("tasks", help="task board")
    sub.add_parser("stats", help="graph summary")
    e = sub.add_parser("export", help="write web/snapshot.json for the static UI")
    e.add_argument("--out", default=str(ROOT / "web" / "snapshot.json"))
    sub.add_parser("mcp", help="MCP over stdio (single client; use `serve` for many)")
    x = sub.add_parser("export-cypher", help="write the graph as Cypher for Neo4j Browser / Aura")
    x.add_argument("--out", default=str(ROOT / "data" / "agentos.cypher"))
    pn = sub.add_parser("push-neo4j", help="push the store to Neo4j with Relate's `relate push`")
    pn.add_argument("--to", default="neo4j.env", help="Neo4j connection file (NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE)")
    pn.add_argument("--apply", action="store_true", help="really push (default is a dry run)")
    sub.add_parser("models", help="list Nebius models available to your key")

    a = ap.parse_args(argv)

    if a.cmd == "serve":
        from .server import serve
        return serve(a.store, a.host, a.port, token=a.token, allow_reset=not a.no_reset)

    if a.cmd == "models":
        from .llm import LLM
        llm = LLM()
        if not llm.available:
            sys.exit("Set NEBIUS_API_KEY in .env first.")
        print("\n".join(sorted(llm.models())))
        return

    if a.cmd == "check":
        import relate as _r
        from . import guard as _g
        from .llm import LLM
        print("relate-db      ", getattr(_r, "__version__", "installed"))
        with MemoryStore(a.store) as st:
            print("store          ", a.store, json.dumps(st.snapshot()["stats"]))
        print("data guard     ", _g.mode(), "| test:", _g.scan("key sk-abcdefghijklmnop1234 mail a@b.io")[0])
        res = LLM().check()
        print("nebius         ", json.dumps(res, indent=2))
        if res.get("ok") and not res.get("model_listed", True):
            print("\nYour key works but NEBIUS_MODEL is not in your model list. Set one of the suggestions in .env.")
        return

    if a.cmd == "push-neo4j":
        from .neo4j import push
        raise SystemExit(push(a.store, a.to, dry_run=not a.apply))

    if a.cmd == "mcp":
        from .server import build_mcp
        store = MemoryStore(a.store)
        build_mcp(store).run("stdio")
        return

    with MemoryStore(a.store) as st:
        if a.cmd == "demo":
            st.reset()
            from .crew import run_scripted
            run_scripted(st, pace=a.pace)
        elif a.cmd == "crew":
            from .crew import run_live
            from .llm import LLM
            llm = LLM(a.model)
            if not llm.available:
                sys.exit("Set NEBIUS_API_KEY in .env (see .env.example).")
            if not a.keep:
                st.reset()
            lines = []

            def log(msg):
                print(msg)
                lines.append(msg)

            snap = run_live(st, a.mission, llm, log=log)
            print("\nStats:", json.dumps(snap["stats"]))
            if a.transcript:
                from datetime import datetime
                md = [f"# Live run: {a.mission}", "",
                      f"Model `{llm.model}` on Nebius Token Factory, {datetime.now():%Y-%m-%d %H:%M}. Store: `{a.store}`.", "",
                      "Each agent claims its task, recalls from the shared Relate graph, reads its inbox and open conflicts, "
                      "and writes structured memories. AgentOS decides in one transaction whether each one is new, "
                      "confirms, supersedes or contradicts what the crew believes.", "", "```text", *lines, "```", "",
                      f"Final stats: `{json.dumps(snap['stats'])}`"]
                Path(a.transcript).write_text("\n".join(md), encoding="utf-8")
                print(f"wrote {a.transcript}")
        elif a.cmd == "recall":
            for h in st.recall(a.agent, a.query, k=a.k):
                flag = "  !! disputed" if h["contradicted_by"] else ""
                print(f"{h['score']:.2f} [{h['via']}] {h['author']}: {h['text']}  ({h['id']}){flag}")
        elif a.cmd == "remember":
            _p(st.remember(a.agent, a.text, subject=a.subject, attribute=a.attribute, value=a.value,
                           confidence=a.confidence))
        elif a.cmd == "inbox":
            _p(st.inbox(a.agent))
        elif a.cmd == "why":
            _p(st.why(a.memory_id))
        elif a.cmd == "cypher":
            _p(st.query(a.query))
        elif a.cmd == "at":
            now = st.now()
            m = a.moment if a.moment is not None else now
            print(f"{a.agent} at moment {m} of {now}:")
            for b in st.believed_at(a.agent, m):
                tag = "STALE  " if b["stale"] else ("updated" if b["outdated"] else "current")
                print(f"  [{tag}] {b['author']}: {b['text']}")
                if b["stale"]:
                    print(f"            already replaced by: {b['replaced_by'][0]}")
        elif a.cmd == "review":
            _p(st.needs_review())
        elif a.cmd == "conflicts":
            _p(st.conflicts())
        elif a.cmd == "tasks":
            for t in st.tasks():
                print(f"{t['status']:<8} {t['owner'] or '-':<7} {t['id']:<12} {t['title']}")
        elif a.cmd == "stats":
            _p(st.snapshot()["stats"])
        elif a.cmd == "export-cypher":
            from .neo4j import export_cypher
            text, counts = export_cypher(st)
            Path(a.out).write_text(text, encoding="utf-8")
            print(f"wrote {a.out}: {counts['nodes']} nodes, {counts['relationships']} relationships")
        elif a.cmd == "export":
            snap = st.snapshot()
            snap["store"] = "data/agentos.rl"
            data = json.dumps(snap, default=str, indent=1)
            Path(a.out).write_text(data)
            Path(a.out).with_suffix(".js").write_text("window.AGENTOS_SNAPSHOT = " + data + ";\n")
            print(f"wrote {a.out} (+ .js)  ({snap['stats']['memories']} memories)")


if __name__ == "__main__":
    main()

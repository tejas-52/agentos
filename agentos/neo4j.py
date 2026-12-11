"""Get the crew's memory into Neo4j.

Two routes:

* `agentos export-cypher`  writes plain Cypher (MERGE statements) you can paste
  into Neo4j Browser / Aura or run with cypher-shell. No credentials needed.
* `agentos push-neo4j`     calls Relate's own `relate push` CLI with a Neo4j
  connection file. It merges on the uniqueness constraints AgentOS already has
  (Agent.name, Memory.id, Entity.name, Task.id).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .store import MemoryStore

KEYS = {"Agent": "name", "Memory": "id", "Entity": "name", "Task": "id"}
REL_TYPES = ["WROTE", "READ", "CONFIRMED", "ABOUT", "RELATED_TO", "SUPERSEDES", "CONTRADICTS",
             "DERIVED_FROM", "FOR_TASK", "DEPENDS_ON", "CLAIMED"]


def lit(v) -> str:
    """A Cypher literal for a plain value."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    s = str(v).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "")
    return f"'{s}'"


def props(d: dict) -> str:
    items = [f"`{k}`: {lit(v)}" for k, v in d.items() if v is not None and not isinstance(v, dict)]
    return "{" + ", ".join(items) + "}"


def export_cypher(store: MemoryStore) -> tuple[str, dict]:
    lines = ["// AgentOS memory graph, exported for Neo4j. Run in Neo4j Browser, Aura, or cypher-shell.",
             "// Embeddings are left out; everything else (agents, memories, topics, tasks, relationships) is here."]
    for label, key in KEYS.items():
        lines.append(f"CREATE CONSTRAINT agentos_{label.lower()}_{key} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE;")
    counts = {"nodes": 0, "relationships": 0}
    for label, key in KEYS.items():
        rows = store.query(f"MATCH (n:{label}) RETURN n", limit=100000)
        for r in rows:
            p = {k: v for k, v in r["n"].items() if k not in ("labels", "emb")}
            if p.get(key) is None:
                continue
            rest = {k: v for k, v in p.items() if k != key}
            lines.append(f"MERGE (n:{label} {{{key}: {lit(p[key])}}}) SET n += {props(rest)};")
            counts["nodes"] += 1
    for t in REL_TYPES:
        rows = store.query(
            f"MATCH (a)-[r:{t}]->(b) RETURN labels(a)[0] AS la, coalesce(a.id, a.name) AS ka, "
            f"labels(b)[0] AS lb, coalesce(b.id, b.name) AS kb, r", limit=100000)
        for r in rows:
            if r["la"] not in KEYS or r["lb"] not in KEYS:
                continue
            rp = {k: v for k, v in r["r"].items() if k != "type"}
            lines.append(
                f"MATCH (a:{r['la']} {{{KEYS[r['la']]}: {lit(r['ka'])}}}), (b:{r['lb']} {{{KEYS[r['lb']]}: {lit(r['kb'])}}}) "
                f"MERGE (a)-[r:{t}]->(b) SET r += {props(rp)};")
            counts["relationships"] += 1
    return "\n".join(lines) + "\n", counts


def push(store_path: str, creds: str, dry_run: bool = True) -> int:
    exe = shutil.which("relate")
    if not exe:
        print("The Relate CLI is not installed. Install it with:\n"
              "  macOS/Linux:  curl -sSfL https://relatedb.ai/install.sh | bash\n"
              "  Windows:      irm https://relatedb.ai/install.ps1 | iex\n"
              "or use `python -m agentos export-cypher` and paste the file into Neo4j Browser.")
        return 2
    cmd = [exe, "push", "--to", creds, "--database", store_path, "--labels", ",".join(KEYS)]
    if dry_run:
        cmd.append("--dry-run")
    print("$ " + " ".join(cmd))
    return subprocess.call(cmd)


def load_into(store: MemoryStore, cypher: str):
    """Run an exported file against a store (used by the round-trip test)."""
    for stmt in split_statements(cypher):
        store._call(lambda s=stmt: store._conn.execute(s))


def split_statements(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("//"):
            out.append(line.rstrip(";"))
    return out


if __name__ == "__main__":  # pragma: no cover
    import sys
    with MemoryStore(sys.argv[1]) as s:
        text, c = export_cypher(s)
    print(json.dumps(c))

"""AgentOS shared memory, stored in a Relate graph.

Graph model
-----------
(:Agent {name, role, color})
(:Memory {id, text, kind, subject, attribute, value, confidence, status, seq, created_at, emb})
(:Entity {name})
(:Task {id, title, status, owner, seq})
(:Message {id, text, seq, created_at})

(Agent)-[:WROTE]->(Memory)            who said it
(Agent)-[:READ {seq}]->(Memory)       who has seen it (drives stale-belief alerts)
(Agent)-[:CONFIRMED]->(Memory)        independent agreement
(Memory)-[:ABOUT]->(Entity)           what it is about
(Entity)-[:RELATED_TO {weight}]-(Entity)  co-mentioned entities (graph expansion)
(Memory)-[:SUPERSEDES]->(Memory)      newer, better-supported belief replaced an old one
(Memory)-[:CONTRADICTS]->(Memory)     two agents disagree and nobody has resolved it
(Memory)-[:DERIVED_FROM]->(Memory)    evidence chain ("why do we believe this?")
(Memory)-[:FOR_TASK]->(Task)
(Task)-[:DEPENDS_ON]->(Task)
(Agent)-[:CLAIMED]->(Task)
(Agent)-[:POSTED]->(Message)-[:MENTIONS]->(Memory)

Concurrency
-----------
A Relate store accepts one writer connection, and a connection belongs to
the thread that opened it. AgentOS therefore owns the connection on a single
dedicated worker thread. Every public method is shipped to that thread and
runs inside a Relate transaction, so any number of agent threads (or remote
agents over HTTP/MCP) can share one graph without clobbering each other:
task claims are check-and-set, supersession is all-or-nothing.
"""

from __future__ import annotations

import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import relate

from . import guard
from .embed import DIM, _stem, embed, tokens
from .guard import GuardError

DEFAULT_STORE = str(Path(__file__).resolve().parent.parent / "data" / "agentos.rl")

_ENTITY_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:[ -][A-Z][a-zA-Z0-9]+)*|[a-z0-9]+(?:[-_.][a-z0-9]+)+)\b")
_SKIP_ENTITIES = {"The", "This", "That", "We", "It", "Our", "If", "When", "Then", "Users", "Use"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(v: Any) -> str:
    return str(v).strip().lower() if v is not None else ""


class AgentOSError(Exception):
    pass


class MemoryStore:
    """Shared, transactional, graph-shaped memory for a crew of agents."""

    def __init__(self, path: str = DEFAULT_STORE):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agentos-writer")
        self._conn: relate.Connection = self._ex.submit(relate.connect, path).result()
        self._listeners: list[Callable[[dict], None]] = []
        self._entities: set[str] | None = None   # cache of entity names (writer thread only)
        self._lock = threading.Lock()
        self._call(self._init_schema, tx=False)

    # ------------------------------------------------------------------ plumbing
    def _call(self, fn: Callable, *args, tx: bool = True, **kw):
        def run():
            c = self._conn
            if not tx:
                return fn(*args, **kw)
            c.autocommit = False
            try:
                out = fn(*args, **kw)
                c.commit()
                return out
            except Exception:
                c.rollback()
                self._entities = None
                raise
            finally:
                c.autocommit = True

        return self._ex.submit(run).result()

    def _q(self, cypher: str, params: dict | None = None) -> list[dict]:
        return list(self._conn.execute(cypher, params or {}))

    def _one(self, cypher: str, params: dict | None = None) -> dict | None:
        rows = self._q(cypher, params)
        return rows[0] if rows else None

    def on_event(self, fn: Callable[[dict], None]):
        self._listeners.append(fn)

    def _emit(self, kind: str, **data):
        evt = {"type": kind, "at": _now(), **data}
        for fn in list(self._listeners):
            try:
                fn(evt)
            except Exception:
                pass

    def close(self):
        try:
            self._ex.submit(self._conn.close).result()
        finally:
            self._ex.shutdown(wait=True)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ------------------------------------------------------------------ schema
    def _init_schema(self):
        for stmt in (
            "CREATE CONSTRAINT agent_name IF NOT EXISTS FOR (a:Agent) REQUIRE a.name IS UNIQUE",
            "CREATE CONSTRAINT memory_id IF NOT EXISTS FOR (m:Memory) REQUIRE m.id IS UNIQUE",
            "CREATE CONSTRAINT entity_name IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
            "CREATE CONSTRAINT task_id IF NOT EXISTS FOR (t:Task) REQUIRE t.id IS UNIQUE",
            "CREATE INDEX memory_fact IF NOT EXISTS FOR (m:Memory) ON (m.subject, m.attribute)",
            "CREATE INDEX memory_subject IF NOT EXISTS FOR (m:Memory) ON (m.subject)",
            f"""CREATE VECTOR INDEX memory_embedding IF NOT EXISTS
                FOR (m:Memory) ON (m.emb) WITH [m.status]
                OPTIONS {{indexConfig: {{`vector.dimensions`: {DIM}, `vector.similarity_function`: 'cosine'}}}}""",
        ):
            self._conn.execute(stmt)
        self._conn.execute("MERGE (c:Counter {name:'seq'}) ON CREATE SET c.value = 0")

    def _next_seq(self) -> int:
        return self._one("MATCH (c:Counter {name:'seq'}) SET c.value = c.value + 1 RETURN c.value AS v")["v"]

    # ------------------------------------------------------------------ agents
    def register_agent(self, name: str, role: str = "", color: str = "#C6F432") -> dict:
        name = guard.check_agent(name)
        role = str(role or "")[:60]
        color = color if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(color or "")) else "#C6F432"

        def fn():
            return self._one(
                "MERGE (a:Agent {name:$name}) ON CREATE SET a.joined_at=$now "
                "SET a.role=$role, a.color=$color RETURN a{.name,.role,.color} AS agent",
                {"name": name, "role": role, "color": color, "now": _now()},
            )["agent"]

        agent = self._call(fn)
        self._emit("agent", agent=agent)
        return agent

    def _require_agent(self, name: str):
        if not self._one("MATCH (a:Agent {name:$n}) RETURN a.name AS n", {"n": name}):
            self._conn.execute("MERGE (a:Agent {name:$n}) SET a.role='', a.color='#C6F432', a.joined_at=$now",
                               {"n": name, "now": _now()})

    # ------------------------------------------------------------------ entities
    def _extract_entities(self, text: str, given: Iterable[str]) -> list[str]:
        text = re.sub(r"\[REDACTED:[a-z_]+\]", " ", text)   # markers are not topics
        names = {_norm(g) for g in given if g and str(g).strip()}
        if self._entities is None:
            self._entities = {r["n"] for r in self._q("MATCH (e:Entity) RETURN e.name AS n")}
        low = text.lower()
        for k in self._entities:
            if k in low and re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", low):
                names.add(k)
        for match in _ENTITY_RE.finditer(text):
            m = match.group(1)
            if m in _SKIP_ENTITIES or len(m) < 3:
                continue
            before = text[: match.start()].rstrip()
            sentence_start = before == "" or before[-1] in ".!?:;\n"
            if any(ch in m for ch in "-_.") or (m[0].isupper() and not sentence_start) or \
                    (m[0].isupper() and any(c.isupper() or c.isdigit() for c in m[1:])):
                names.add(_norm(m))
        return sorted(n for n in names if n and len(n) <= 60)

    def _link_entities(self, mid: str, ents: list[str]):
        if not ents:
            return
        if self._entities is not None:
            self._entities.update(ents)
        self._conn.execute(
            "MATCH (m:Memory {id:$id}) UNWIND $ents AS name "
            "MERGE (e:Entity {name:name}) MERGE (m)-[:ABOUT]->(e)",
            {"id": mid, "ents": ents},
        )
        pairs = [(a, b) for i, a in enumerate(ents) for b in ents[i + 1 :]]
        if pairs:
            self._conn.execute(
                "UNWIND $pairs AS p MATCH (a:Entity {name:p[0]}), (b:Entity {name:p[1]}) "
                "MERGE (a)-[r:RELATED_TO]->(b) ON CREATE SET r.weight = 0 SET r.weight = r.weight + 1",
                {"pairs": [list(p) for p in pairs]},
            )

    # ------------------------------------------------------------------ remember
    def remember(
        self,
        agent: str,
        text: str,
        *,
        kind: str = "fact",
        subject: str | None = None,
        attribute: str | None = None,
        value: Any = None,
        confidence: float = 0.7,
        entities: Iterable[str] = (),
        evidence: Iterable[str] = (),
        task: str | None = None,
    ) -> dict:
        """Write a memory. If it states a value for a (subject, attribute) that
        another active memory already holds, AgentOS decides in the same
        transaction whether it CONFIRMS, SUPERSEDES or CONTRADICTS it."""
        agent = guard.check_agent(agent)
        confidence = max(0.0, min(1.0, float(confidence)))
        text, found = guard.clean(text, "text")
        if not text or not text.strip():
            raise GuardError("text is empty")
        if value is not None:
            value, f2 = guard.clean(str(value), "value", 200)
            found += f2
        subject = str(subject)[:80] if subject else subject
        attribute = str(attribute)[:80] if attribute else attribute
        ents_in = []
        for e in list(entities)[: guard.MAX_ENTITIES]:
            e2, f3 = guard.clean(str(e)[: guard.MAX_ENTITY_LEN], "entity", guard.MAX_ENTITY_LEN)
            if not f3:
                ents_in.append(e2)
        entities = ents_in
        evidence = [str(e) for e in list(evidence)[: guard.MAX_EVIDENCE]]
        kind = str(kind or "fact")[:20]
        redactions = sorted(set(found))

        def fn():
            self._require_agent(agent)
            subj, attr = _norm(subject), _norm(attribute)
            val = None if value is None else str(value).strip()
            outcome, related = "new", []

            if subj and attr and val is not None:
                existing = self._q(
                    "MATCH (w:Agent)-[:WROTE]->(m:Memory {subject:$s, attribute:$a, status:'active'}) "
                    "RETURN m.id AS id, m.value AS value, m.confidence AS conf, w.name AS author",
                    {"s": subj, "a": attr},
                )
                same = [e for e in existing if _norm(e["value"]) == _norm(val)]
                if same:
                    old = same[0]
                    # Only independent agreement counts: the author repeating itself, or an
                    # agent confirming twice, must not raise confidence (it would let one
                    # agent push its own fact to 1.0 and win every disagreement).
                    already = old["author"] == agent or self._one(
                        "MATCH (:Agent {name:$agent})-[:CONFIRMED]->(:Memory {id:$id}) RETURN 1 AS x",
                        {"agent": agent, "id": old["id"]},
                    )
                    if not already:
                        self._conn.execute(
                            "MATCH (a:Agent {name:$agent}), (m:Memory {id:$id}) MERGE (a)-[:CONFIRMED]->(m) "
                            "SET m.confidence = CASE WHEN m.confidence + 0.1 > 1.0 THEN 1.0 ELSE m.confidence + 0.1 END",
                            {"agent": agent, "id": old["id"]},
                        )
                    return {"outcome": "confirmed", "id": old["id"], "author": old["author"], "counted": not already}
                for e in existing:
                    if confidence >= (e["conf"] or 0):
                        outcome = "superseded"
                    else:
                        outcome = "contradiction" if outcome == "new" else outcome
                    related.append({**e, "relation": "SUPERSEDES" if confidence >= (e["conf"] or 0) else "CONTRADICTS"})

            mid = "m_" + uuid.uuid4().hex[:10]
            seq = self._next_seq()
            self._conn.execute(
                "MATCH (a:Agent {name:$agent}) "
                "CREATE (a)-[:WROTE]->(m:Memory {id:$id, text:$text, kind:$kind, subject:$s, attribute:$attr, "
                "value:$val, confidence:$conf, status:'active', seq:$seq, created_at:$now, redactions:$red, "
                "emb: vector($emb, $dim, FLOAT32)})",
                {"agent": agent, "id": mid, "text": text, "kind": kind, "s": subj or None,
                 "attr": attr or None, "val": val, "conf": confidence, "seq": seq, "now": _now(),
                 "emb": embed(f"{text} {subj} {attr} {val or ''}"), "dim": DIM, "red": redactions},
            )
            ents = self._extract_entities(text, [*entities, subj] if subj else entities)
            self._link_entities(mid, ents)

            for r in related:
                if r["relation"] == "SUPERSEDES":
                    self._conn.execute(
                        "MATCH (n:Memory {id:$new}), (o:Memory {id:$old}) "
                        "CREATE (n)-[:SUPERSEDES {seq:$seq}]->(o) SET o.status='superseded', o.superseded_by=$new",
                        {"new": mid, "old": r["id"], "seq": seq},
                    )
                else:
                    self._conn.execute(
                        "MATCH (n:Memory {id:$new}), (o:Memory {id:$old}) CREATE (n)-[:CONTRADICTS {seq:$seq, resolved:false}]->(o)",
                        {"new": mid, "old": r["id"], "seq": seq},
                    )
            ev = [e for e in evidence if e]
            if ev:
                self._conn.execute(
                    "MATCH (n:Memory {id:$id}) UNWIND $ev AS eid MATCH (e:Memory {id:eid}) MERGE (n)-[:DERIVED_FROM]->(e)",
                    {"id": mid, "ev": ev},
                )
            if task:
                self._conn.execute(
                    "MATCH (n:Memory {id:$id}), (t:Task {id:$t}) MERGE (n)-[:FOR_TASK]->(t)", {"id": mid, "t": task}
                )
            # the writer has obviously "read" its own memory
            self._conn.execute(
                "MATCH (a:Agent {name:$agent}), (m:Memory {id:$id}) MERGE (a)-[r:READ]->(m) ON CREATE SET r.first_seq=$seq SET r.seq=$seq",
                {"agent": agent, "id": mid, "seq": seq},
            )
            return {"outcome": outcome, "id": mid, "entities": ents, "related": related, "seq": seq,
                    "redacted": redactions, "text": text}

        res = self._call(fn)
        if redactions:
            self._emit("redacted", agent=agent, kinds=redactions, id=res["id"])
        self._emit("memory", agent=agent, **{k: v for k, v in res.items() if k != "related"},
                   related=[{"id": r["id"], "relation": r["relation"], "author": r["author"]} for r in res.get("related", [])])
        return res

    # ------------------------------------------------------------------ recall
    def recall(self, agent: str, query: str, k: int = 6, hops: int = 1, mark_read: bool = True) -> list[dict]:
        """Hybrid recall: vector search finds seed memories, then the graph
        pulls in memories about the same or related entities that share no
        words with the query. Only *active* beliefs are returned; each
        result carries its author, confidence and any open contradiction."""
        hops = max(0, min(2, int(hops)))
        k = max(1, min(guard.MAX_K, int(k)))
        query = str(query or "")
        if len(query) > guard.MAX_QUERY:
            raise GuardError(f"query is longer than {guard.MAX_QUERY} characters")
        agent = guard.check_agent(agent)

        def fn():
            seeds = self._q(
                "MATCH (m:Memory) "
                "SEARCH m IN (VECTOR INDEX memory_embedding FOR vector($q, $dim, FLOAT32) "
                "WHERE m.status = 'active' LIMIT $k) SCORE AS score "
                "RETURN m.id AS id, score",
                {"q": embed(query), "dim": DIM, "k": k},
            )
            seeds = [s for s in seeds if s["score"] > 0.05]
            scores = {s["id"]: float(s["score"]) for s in seeds}
            via: dict[str, str] = {s["id"]: "vector" for s in seeds}
            # entity anchoring: the query names something the graph knows
            qstems = {_stem(t) for t in tokens(query)}
            boosted: set[str] = set()
            if qstems:
                names = [r["n"] for r in self._q("MATCH (e:Entity) RETURN e.name AS n")]
                hit = []
                for nme in names:
                    parts = {_stem(x) for x in re.split(r"[-_. ]", nme) if len(x) > 2}
                    if (parts and parts <= qstems) or _stem(nme) in qstems:
                        hit.append(nme)
                if hit:
                    anchored = self._q(
                        "UNWIND $ents AS en MATCH (e:Entity {name:en})<-[:ABOUT]-(m:Memory {status:'active'}) "
                        "WITH en, m ORDER BY m.confidence DESC, m.seq DESC "
                        "WITH en, collect(m.id)[..$cap] AS ms RETURN en, ms", {"ents": hit[:8], "cap": 6})
                    for row in anchored:
                        for mid in row["ms"]:
                            if mid in boosted:
                                continue
                            boosted.add(mid)
                            scores[mid] = max(0.5, scores.get(mid, 0) + 0.25)
                            via[mid] = f"entity:{row['en']}"
            if scores and hops:
                # 1) topics of the seed memories (indexed lookups by id)
                seed_ids = list(scores)
                rows = self._q(
                    "UNWIND $ids AS sid MATCH (s:Memory {id:sid})-[:ABOUT]->(e:Entity) RETURN sid, e.name AS ent",
                    {"ids": seed_ids})
                topic_seed: dict[str, tuple[float, int]] = {}
                for r in rows:
                    sc = scores[r["sid"]]
                    if sc > topic_seed.get(r["ent"], (0, 0))[0]:
                        topic_seed[r["ent"]] = (sc, 0)
                # 2) one hop to related topics, strongest co-mentions first
                if hops >= 1 and topic_seed:
                    rel = self._q(
                        "UNWIND $ents AS en MATCH (e:Entity {name:en})-[r:RELATED_TO]-(e2:Entity) "
                        "WITH en, e2, r ORDER BY r.weight DESC WITH en, collect(e2.name)[..6] AS near "
                        "RETURN en, near", {"ents": list(topic_seed)})
                    for r in rel:
                        base = topic_seed[r["en"]][0]
                        for n2 in r["near"]:
                            if n2 not in topic_seed:
                                topic_seed[n2] = (base, 1)
                # 3) best active memories per topic, capped so hub topics can't flood the result
                mem = self._q(
                    "UNWIND $ents AS en MATCH (e:Entity {name:en})<-[:ABOUT]-(m:Memory {status:'active'}) "
                    "WITH en, m ORDER BY m.confidence DESC, m.seq DESC "
                    "WITH en, collect(m.id)[..$cap] AS ms RETURN en, ms",
                    {"ents": list(topic_seed), "cap": 6})
                for r in mem:
                    base, dist = topic_seed[r["en"]]
                    sc_new = base * (0.55 if dist == 0 else 0.35)
                    for mid in r["ms"]:
                        if mid in seed_ids:
                            continue
                        if sc_new > scores.get(mid, 0):
                            scores[mid] = sc_new
                            via[mid] = f"graph:{r['en']}"
            if not scores:
                return []
            rows = self._q(
                "UNWIND $ids AS mid MATCH (w:Agent)-[:WROTE]->(m:Memory {id:mid}) "
                "OPTIONAL MATCH (m)-[c:CONTRADICTS]-(o:Memory {status:'active'}) WHERE c.resolved = false "
                "OPTIONAL MATCH (m)-[:ABOUT]->(e:Entity) "
                "RETURN m.id AS id, m.text AS text, m.kind AS kind, m.subject AS subject, m.attribute AS attribute, "
                "m.value AS value, m.confidence AS confidence, m.seq AS seq, w.name AS author, "
                "collect(DISTINCT o.id) AS contradicted_by, collect(DISTINCT e.name) AS entities",
                {"ids": list(scores)},
            )
            for r in rows:
                r["score"] = round(scores[r["id"]], 4)
                r["via"] = via[r["id"]]
            rows.sort(key=lambda r: -r["score"])
            rows = rows[: k + 4]
            if mark_read:
                self._require_agent(agent)
                seq = self._next_seq()
                self._conn.execute(
                    "MATCH (a:Agent {name:$agent}) UNWIND $ids AS mid MATCH (m:Memory {id:mid}) "
                    "MERGE (a)-[r:READ]->(m) ON CREATE SET r.first_seq=$seq SET r.seq=$seq",
                    {"agent": agent, "ids": [r["id"] for r in rows], "seq": seq},
                )
            return rows

        res = self._call(fn)
        self._emit("recall", agent=agent, query=query, ids=[r["id"] for r in res])
        return res

    # ------------------------------------------------------------------ alerts
    def inbox(self, agent: str) -> list[dict]:
        """Stale-belief alerts: memories this agent READ that have since been
        superseded, with the newest replacement it has not read yet. The
        alert is pure graph: READ -> old <-SUPERSEDES*- latest."""

        def fn():
            return self._q(
                "MATCH (a:Agent {name:$agent})-[:READ]->(old:Memory {status:'superseded'}) "
                "MATCH (latest:Memory {status:'active'})-[:SUPERSEDES*1..5]->(old) "
                "WHERE NOT (a)-[:READ]->(latest) "
                "MATCH (w:Agent)-[:WROTE]->(latest) "
                "RETURN old.id AS stale_id, old.text AS you_believed, latest.id AS current_id, "
                "latest.text AS now_true, w.name AS updated_by, latest.confidence AS confidence "
                "ORDER BY latest.seq",
                {"agent": agent},
            )

        return self._call(fn, tx=False)

    def ack(self, agent: str, memory_id: str) -> dict:
        agent = guard.check_agent(agent)

        def fn():
            seq = self._next_seq()
            self._conn.execute(
                "MATCH (a:Agent {name:$agent}), (m:Memory {id:$id}) MERGE (a)-[r:READ]->(m) ON CREATE SET r.first_seq=$seq SET r.seq=$seq",
                {"agent": agent, "id": memory_id, "seq": seq},
            )
            return {"ok": True}

        return self._call(fn)

    # ------------------------------------------------------------------ time travel
    def now(self) -> int:
        return self._call(lambda: self._one("MATCH (c:Counter {name:'seq'}) RETURN c.value AS v")["v"], tx=False)

    def believed_at(self, agent: str, t: int | None = None) -> list[dict]:
        """What `agent` had read by moment `t`, and whether each fact was
        already outdated at that moment without the agent knowing."""
        agent = guard.check_agent(agent)

        def fn():
            tt = t if t is not None else self._one("MATCH (c:Counter {name:'seq'}) RETURN c.value AS v")["v"]
            return self._q(
                "MATCH (a:Agent {name:$agent})-[r:READ]->(m:Memory)<-[:WROTE]-(w:Agent) "
                "WHERE coalesce(r.first_seq, r.seq) <= $t "
                "OPTIONAL MATCH (n:Memory)-[s:SUPERSEDES]->(m) WHERE s.seq <= $t "
                "OPTIONAL MATCH (a)-[r2:READ]->(n) WHERE coalesce(r2.first_seq, r2.seq) <= $t "
                "WITH m, w, collect(DISTINCT n.text) AS replaced_by, count(r2) AS knew "
                "RETURN m.id AS id, m.text AS text, w.name AS author, m.seq AS written, "
                "size(replaced_by) > 0 AS outdated, size(replaced_by) > 0 AND knew = 0 AS stale, "
                "replaced_by ORDER BY written",
                {"agent": agent, "t": int(tt)},
            )

        return self._call(fn, tx=False)

    def needs_review(self) -> list[dict]:
        """Active memories built on evidence that has since been replaced.
        `stale_when_written` marks ones that were already built on an
        outdated fact at the moment they were written."""

        def fn():
            return self._q(
                "MATCH (wd:Agent)-[:WROTE]->(d:Memory {status:'active'})-[:DERIVED_FROM]->(e:Memory {status:'superseded'}) "
                "MATCH (n:Memory)-[s:SUPERSEDES]->(e) WHERE n <> d AND NOT (d)-[:SUPERSEDES]->(e) "
                "RETURN d.id AS id, d.text AS text, wd.name AS author, e.id AS rests_on, e.text AS replaced_fact, "
                "n.id AS replacement_id, n.text AS replacement, s.seq < d.seq AS stale_when_written ORDER BY d.seq"
            )

        return self._call(fn, tx=False)

    # ------------------------------------------------------------------ conflicts
    def conflicts(self) -> list[dict]:
        def fn():
            return self._q(
                "MATCH (wa:Agent)-[:WROTE]->(a:Memory)-[c:CONTRADICTS]->(b:Memory)<-[:WROTE]-(wb:Agent) "
                "WHERE c.resolved = false AND a.status='active' AND b.status='active' "
                "RETURN a.id AS a_id, a.text AS a_text, a.value AS a_value, a.confidence AS a_conf, wa.name AS a_author, "
                "b.id AS b_id, b.text AS b_text, b.value AS b_value, b.confidence AS b_conf, wb.name AS b_author, "
                "a.subject AS subject, a.attribute AS attribute, a.seq AS seq ORDER BY seq"
            )

        return self._call(fn, tx=False)

    def resolve(self, agent: str, winner_id: str, loser_id: str, reason: str = "") -> dict:
        """Settle an open contradiction. Refuses anything else, so an agent
        cannot use it to retire a memory nobody disputes."""
        agent = guard.check_agent(agent)
        reason, _ = guard.clean(reason or "", "reason", 500)
        if winner_id == loser_id:
            raise AgentOSError("winner and loser must be different memories")

        def fn():
            open_c = self._one(
                "MATCH (w:Memory {id:$w, status:'active'})-[c:CONTRADICTS]-(l:Memory {id:$l, status:'active'}) "
                "WHERE c.resolved = false RETURN count(c) AS n",
                {"w": winner_id, "l": loser_id},
            )
            if not open_c or not open_c["n"]:
                raise AgentOSError("no open contradiction between these two active memories")
            seq = self._next_seq()
            row = self._one(
                "MATCH (w:Memory {id:$w}), (l:Memory {id:$l}) "
                "MATCH (w)-[c:CONTRADICTS]-(l) WHERE c.resolved = false "
                "SET c.resolved = true, c.resolved_by=$agent, c.resolved_seq=$seq "
                "WITH DISTINCT w, l "
                "SET l.status='superseded', l.superseded_by=$w, w.confidence = CASE WHEN w.confidence < 0.9 THEN 0.9 ELSE w.confidence END "
                "MERGE (w)-[s:SUPERSEDES]->(l) SET s.reason=$reason, s.resolved_by=$agent, s.seq=$seq "
                "RETURN w.id AS winner, l.id AS loser",
                {"w": winner_id, "l": loser_id, "agent": agent, "reason": reason, "seq": seq},
            )
            if not row:
                raise AgentOSError("memory not found")
            return row

        res = self._call(fn)
        self._emit("resolve", agent=agent, winner=winner_id, loser=loser_id, reason=reason)
        return res

    # ------------------------------------------------------------------ provenance
    def why(self, memory_id: str) -> dict:
        """Explain a belief: author, evidence chain, what it replaced,
        who confirmed it, who disputes it, who has read it."""

        def fn():
            base = self._one(
                "MATCH (w:Agent)-[:WROTE]->(m:Memory {id:$id}) "
                "RETURN m{.id,.text,.kind,.subject,.attribute,.value,.confidence,.status,.seq,.created_at} AS memory, w.name AS author",
                {"id": memory_id},
            )
            if not base:
                raise AgentOSError(f"no memory {memory_id}")
            evidence = self._q(
                "MATCH p=(m:Memory {id:$id})-[:DERIVED_FROM*1..4]->(e:Memory) MATCH (w:Agent)-[:WROTE]->(e) "
                "RETURN e.id AS id, e.text AS text, w.name AS author, length(p) AS depth, e.status AS status ORDER BY depth",
                {"id": memory_id},
            )
            history = self._q(
                "MATCH p=(m:Memory {id:$id})-[:SUPERSEDES*1..5]->(o:Memory) MATCH (w:Agent)-[:WROTE]->(o) "
                "RETURN o.id AS id, o.text AS text, o.value AS value, w.name AS author, length(p) AS depth ORDER BY depth",
                {"id": memory_id},
            )
            confirmed = [r["n"] for r in self._q(
                "MATCH (a:Agent)-[:CONFIRMED]->(:Memory {id:$id}) RETURN a.name AS n", {"id": memory_id})]
            disputes = self._q(
                "MATCH (:Memory {id:$id})-[c:CONTRADICTS]-(o:Memory)<-[:WROTE]-(w:Agent) "
                "RETURN o.id AS id, o.text AS text, w.name AS author, c.resolved AS resolved",
                {"id": memory_id},
            )
            readers = [r["n"] for r in self._q(
                "MATCH (a:Agent)-[:READ]->(:Memory {id:$id}) RETURN a.name AS n ORDER BY n", {"id": memory_id})]
            used_by = self._q(
                "MATCH (d:Memory)-[:DERIVED_FROM]->(:Memory {id:$id}) MATCH (w:Agent)-[:WROTE]->(d) "
                "RETURN d.id AS id, d.text AS text, w.name AS author", {"id": memory_id})
            return {**base, "evidence": evidence, "replaced": history, "confirmed_by": confirmed,
                    "disputed_by": disputes, "read_by": readers, "used_by": used_by}

        return self._call(fn, tx=False)

    # ------------------------------------------------------------------ tasks
    def add_task(self, title: str, depends_on: Iterable[str] = (), task_id: str | None = None) -> dict:
        title, _ = guard.clean(str(title or ""), "title", 200)
        if not title.strip():
            raise GuardError("title is empty")
        depends_on = [str(d) for d in list(depends_on)[: guard.MAX_EVIDENCE]]
        tid = task_id or "t_" + uuid.uuid4().hex[:8]

        def fn():
            seq = self._next_seq()
            self._conn.execute(
                "MERGE (t:Task {id:$id}) ON CREATE SET t.title=$title, t.status='open', t.seq=$seq, t.created_at=$now",
                {"id": tid, "title": title, "seq": seq, "now": _now()},
            )
            deps = [d for d in depends_on if d]
            if deps:
                self._conn.execute(
                    "MATCH (t:Task {id:$id}) UNWIND $deps AS d MATCH (x:Task {id:d}) MERGE (t)-[:DEPENDS_ON]->(x)",
                    {"id": tid, "deps": deps},
                )
            return {"id": tid, "title": title, "status": "open"}

        res = self._call(fn)
        self._emit("task", **res)
        return res

    def claim_task(self, agent: str, task_id: str) -> dict:
        """Atomic check-and-set. Exactly one agent can win a task, and only
        once every task it DEPENDS_ON is done."""
        agent = guard.check_agent(agent)

        def fn():
            self._require_agent(agent)
            t = self._one(
                "MATCH (t:Task {id:$id}) OPTIONAL MATCH (t)-[:DEPENDS_ON]->(d:Task) WHERE d.status <> 'done' "
                "RETURN t.status AS status, t.owner AS owner, collect(d.title) AS blocked_by",
                {"id": task_id},
            )
            if not t:
                return {"ok": False, "reason": "no such task"}
            if t["status"] != "open":
                return {"ok": False, "reason": f"already {t['status']} by {t['owner']}", "owner": t["owner"]}
            if t["blocked_by"]:
                return {"ok": False, "reason": "blocked by: " + ", ".join(t["blocked_by"])}
            seq = self._next_seq()
            self._conn.execute(
                "MATCH (a:Agent {name:$agent}), (t:Task {id:$id}) SET t.status='claimed', t.owner=$agent "
                "CREATE (a)-[:CLAIMED {seq:$seq}]->(t)",
                {"agent": agent, "id": task_id, "seq": seq},
            )
            return {"ok": True, "owner": agent}

        res = self._call(fn)
        self._emit("claim", agent=agent, task=task_id, **res)
        return res

    def release_task(self, agent: str, task_id: str, reason: str = "") -> dict:
        """Give a claimed task back so the right agent can take it."""
        agent = guard.check_agent(agent)
        reason, _ = guard.clean(reason or "", "reason", 500)

        def fn():
            row = self._one(
                "MATCH (a:Agent {name:$agent})-[c:CLAIMED]->(t:Task {id:$id, status:'claimed'}) "
                "DELETE c SET t.status='open', t.owner=null RETURN t.title AS title",
                {"agent": agent, "id": task_id},
            )
            if not row:
                raise AgentOSError(f"{agent} does not hold task {task_id}")
            return {"ok": True, "task": row["title"]}

        res = self._call(fn)
        self._emit("release", agent=agent, task=task_id, reason=reason)
        return res

    def complete_task(self, agent: str, task_id: str, note: str = "", evidence: Iterable[str] = ()) -> dict:
        agent = guard.check_agent(agent)

        def fn():
            t = self._one("MATCH (t:Task {id:$id}) RETURN t.owner AS owner, t.status AS status, t.title AS title", {"id": task_id})
            if not t or t["owner"] != agent or t["status"] != "claimed":
                raise AgentOSError(f"{agent} does not hold task {task_id}")
            self._conn.execute("MATCH (t:Task {id:$id}) SET t.status='done', t.done_at=$now, t.done_seq=$seq",
                               {"id": task_id, "now": _now(), "seq": self._next_seq()})
            return t["title"]

        title = self._call(fn)
        mem = None
        if note:
            mem = self.remember(agent, note, kind="handoff", task=task_id, evidence=evidence, confidence=0.9)
        self._emit("done", agent=agent, task=task_id)
        return {"ok": True, "task": title, "handoff": mem}

    def tasks(self) -> list[dict]:
        def fn():
            return self._q(
                "MATCH (t:Task) OPTIONAL MATCH (t)-[:DEPENDS_ON]->(d:Task) OPTIONAL MATCH (:Agent)-[c:CLAIMED]->(t) "
                "RETURN t.id AS id, t.title AS title, t.status AS status, t.owner AS owner, collect(DISTINCT d.id) AS depends_on, "
                "t.seq AS seq, max(c.seq) AS claimed_seq, t.done_seq AS done_seq "
                "ORDER BY seq"
            )

        return self._call(fn, tx=False)

    # ------------------------------------------------------------------ chat
    def post(self, agent: str, text: str, mentions: Iterable[str] = ()) -> dict:
        agent = guard.check_agent(agent)
        text, found = guard.clean(text, "message", 1000)
        mentions = list(mentions)[:10]

        def fn():
            self._require_agent(agent)
            seq = self._next_seq()
            mid = "msg_" + uuid.uuid4().hex[:8]
            self._conn.execute(
                "MATCH (a:Agent {name:$agent}) CREATE (a)-[:POSTED]->(:Message {id:$id, text:$text, seq:$seq, created_at:$now})",
                {"agent": agent, "id": mid, "text": text, "seq": seq, "now": _now()},
            )
            ms = [m for m in mentions if m]
            if ms:
                self._conn.execute(
                    "MATCH (msg:Message {id:$id}) UNWIND $ms AS x MATCH (m:Memory {id:x}) MERGE (msg)-[:MENTIONS]->(m)",
                    {"id": mid, "ms": ms},
                )
            return {"id": mid, "seq": seq}

        res = self._call(fn)
        self._emit("message", agent=agent, text=text, **res)
        return res

    def reset(self) -> dict:
        """Wipe the graph (keeps indexes). Used by the demo button."""

        def fn():
            self._conn.execute("MATCH (n) DETACH DELETE n")
            self._entities = None
            self._conn.execute("MERGE (c:Counter {name:'seq'}) ON CREATE SET c.value = 0")
            return {"ok": True}

        res = self._call(fn)
        self._emit("reset")
        return res

    # ------------------------------------------------------------------ views
    def snapshot(self) -> dict:
        """Everything the web UI needs, in one read."""

        def fn():
            agents = self._q("MATCH (a:Agent) RETURN a.name AS name, a.role AS role, a.color AS color ORDER BY a.joined_at, a.name")
            memories = self._q(
                "MATCH (w:Agent)-[:WROTE]->(m:Memory) OPTIONAL MATCH (m)-[:ABOUT]->(e:Entity) "
                "OPTIONAL MATCH (m)-[:FOR_TASK]->(t:Task) "
                "RETURN m.id AS id, t.id AS task, m.text AS text, m.kind AS kind, m.subject AS subject, m.attribute AS attribute, "
                "m.value AS value, m.confidence AS confidence, m.status AS status, m.seq AS seq, w.name AS author, "
                "coalesce(m.redactions, []) AS redactions, collect(DISTINCT e.name) AS entities ORDER BY seq"
            )
            entities = self._q("MATCH (e:Entity) RETURN e.name AS name")
            edges = self._q(
                "MATCH (a)-[r]->(b) WHERE type(r) IN ['SUPERSEDES','CONTRADICTS','DERIVED_FROM','RELATED_TO','CONFIRMED','FOR_TASK','DEPENDS_ON','CLAIMED'] "
                "RETURN coalesce(a.id, a.name) AS source, coalesce(b.id, b.name) AS target, type(r) AS type, "
                "r.seq AS seq, r.resolved_seq AS resolved_seq"
            )
            messages = self._q(
                "MATCH (a:Agent)-[:POSTED]->(m:Message) OPTIONAL MATCH (m)-[:MENTIONS]->(x:Memory) "
                "RETURN m.id AS id, a.name AS agent, m.text AS text, m.seq AS seq, collect(x.id) AS mentions ORDER BY seq"
            )
            reads = self._q("MATCH (a:Agent)-[r:READ]->(m:Memory) RETURN a.name AS agent, m.id AS memory, r.seq AS seq, "
                            "coalesce(r.first_seq, r.seq) AS first_seq")
            return {"agents": agents, "memories": memories, "entities": entities, "edges": edges,
                    "messages": messages, "reads": reads}

        snap = self._call(fn, tx=False)
        snap["tasks"] = self.tasks()
        snap["conflicts"] = self.conflicts()
        snap["inboxes"] = {a["name"]: self.inbox(a["name"]) for a in snap["agents"]}
        snap["needs_review"] = self.needs_review()
        snap["now"] = self.now()
        snap["stats"] = {
            "agents": len(snap["agents"]),
            "memories": len(snap["memories"]),
            "active": sum(1 for m in snap["memories"] if m["status"] == "active"),
            "superseded": sum(1 for m in snap["memories"] if m["status"] == "superseded"),
            "entities": len(snap["entities"]),
            "open_conflicts": len(snap["conflicts"]),
            "stale_alerts": sum(len(v) for v in snap["inboxes"].values()),
            "redactions": sum(len(m.get("redactions") or []) for m in snap["memories"]),
            "needs_review": len(snap["needs_review"]),
        }
        snap["store"] = self.path
        return snap

    def query(self, cypher: str, params: dict | None = None, limit: int = 200) -> list[dict]:
        """Read-only Cypher for power users and the MCP `cypher` tool."""
        if len(cypher) > guard.MAX_CYPHER:
            raise GuardError("query too long")
        # Look for write keywords only in the query's code, not inside string
        # literals, comments, `quoted names` or after a dot (m.set). The
        # query_type check below is the real guarantee; this is the early refusal.
        code = re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`[^`]*`|//[^\n]*|/\*[\s\S]*?\*/", " ", cypher)
        if re.search(r"(?i)(?<![.\w])(load\s+csv|call|create|merge|delete|detach|set|remove|drop)\b", code):
            raise AgentOSError("cypher tool is read-only (no CALL, LOAD CSV or write clauses)")
        limit = max(1, min(500, int(limit)))

        def fn():
            cur = self._conn.execute(cypher, params or {})
            out = []
            for i, row in enumerate(cur):
                if i >= limit:
                    break
                out.append({k: _plain(v) for k, v in row.items()})
            summary = cur.consume()
            if summary.query_type != "r":
                raise AgentOSError("cypher tool is read-only")
            return out

        return self._call(fn)  # rolled back if it tried to write


def _plain(v):
    if isinstance(v, relate.Node):
        return {"labels": list(v.labels), **{k: x for k, x in v.properties.items() if k != "emb"}}
    if isinstance(v, relate.Relationship):
        return {"type": v.type, **dict(v.properties)}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)

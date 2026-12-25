# AgentOS

![tests](https://github.com/tejas-52/agentos/actions/workflows/tests.yml/badge.svg)

**Shared memory for AI agents.** In our benchmark: 100% of disagreements flagged, every affected agent alerted when a fact changed, and 0 duplicate task claims. Secrets are redacted before they're stored.

A crew of agents reads and writes one graph stored in a single [Relate](https://relatedb.ai) file. When one agent learns something, the others know it. When a fact changes, everyone who relied on it gets told.

![AgentOS live board](docs/board.png)

## Try it in 2 minutes

| You want to… | Do this |
|---|---|
| **See it with no install** | Open the live page: **https://tejas-52.github.io/agentos/** (or open `web/index.html`). Press **Play the demo story**, drag the **time slider**, and run Cypher in **Query the crew's memory yourself**: real Relate, compiled to WebAssembly, in your browser. |
| **Run it** | `pip install -r requirements.txt` then `python -m agentos serve`, open http://127.0.0.1:8765, press **Run the demo story** |
| **Ask the committed store why it shipped** | `python -m agentos why m_032ebedc56` |
| **Travel back in time** | `python -m agentos at Sprout 28` shows what Sprout believed at moment 28 and what was already outdated |
| **Watch two agents in separate processes share memory over MCP** | `python examples/two_agents.py` |
| **Check the numbers** | `python -m pytest -q` (54 tests) and `python bench/benchmark.py` |

Three Cypher queries to paste (CLI `python -m agentos cypher "…"`, or the in-browser console):

```cypher
// who believed something that was later corrected, and by whom
MATCH (a:Agent)-[r:READ]->(old:Memory)<-[s:SUPERSEDES]-(new:Memory)<-[:WROTE]-(w:Agent)
WHERE r.first_seq < s.seq RETURN a.name, old.text, new.text, w.name

// the evidence chain behind the ship decision
MATCH p=(d:Memory {kind:'decision'})-[:DERIVED_FROM*1..3]->(e:Memory) RETURN length(p), e.text

// disagreements and who settled them
MATCH (a:Memory)-[c:CONTRADICTS]->(b:Memory) RETURN a.text, b.text, c.resolved_by
```

## Use case

Multi-agent systems fail in boring, expensive ways:

- **Stale facts.** The writer agent drafts release notes from something the researcher said an hour ago, which the coder has since proved wrong.
- **Silent disagreement.** Two agents hold different values for the same thing, and nobody notices until production.
- **Duplicate work.** Two agents pick up the same task at the same moment.
- **No audit trail.** When a deploy goes wrong, nobody can say *why* the agent believed it was safe.

Giving each agent a vector store doesn't fix any of this, because the problem is about **relationships**: who said what, what replaced what, who read the old version, who disagrees, and which decision rests on which evidence. That is a graph, so AgentOS keeps agent memory in Relate.

The relationships that matter:

| Relationship | What it gives the crew |
|---|---|
| `(Agent)-[:WROTE]->(Memory)` | every belief has an author |
| `(Memory)-[:ABOUT]->(Entity)`, `(Entity)-[:RELATED_TO]-(Entity)` | recall follows topics, not just words |
| `(new)-[:SUPERSEDES]->(old)` | an update replaces the old fact; recall only returns what is true now |
| `(Agent)-[:READ]->(old)<-[:SUPERSEDES*]-(latest)` | **stale-belief alerts**: anyone who read the old fact is told about the new one |
| `(a)-[:CONTRADICTS]->(b)` | a weaker claim that clashes with a stronger one is kept and flagged, not dropped |
| `(Agent)-[:CONFIRMED]->(Memory)` | independent agreement raises confidence instead of creating duplicates |
| `(Memory)-[:DERIVED_FROM*]->(Memory)` | **"why do we believe this?"**: the evidence chain behind any decision |
| `(Agent)-[:CLAIMED]->(Task)-[:DEPENDS_ON]->(Task)` | race-free task claiming that respects dependencies |
| `(Agent)-[:READ {first_seq}]->(Memory)` + `SUPERSEDES {seq}` | **time travel**: what each agent believed at any moment, and whether it was already outdated |
| `(work)-[:DERIVED_FROM]->(replaced fact)` | **needs review**: work that rests on a fact that has since changed, flagged the moment it changes |

## How it uses Relate

- **Mode: single file** (`data/agentos.rl`)
- **Why this mode:** the crew's memory is an artifact you want to keep, diff, copy and hand to someone else, exactly like a SQLite file. One file means one `git add`, and anyone can open it with plain `relate` in Python with no setup. In-memory would vanish when the agents stop. A directory store would let a reader open it while the writer runs, but AgentOS already gives every reader live access through the server, so the simpler single file wins.
- **What the graph models:** agents, their memories (with a 256-dim embedding on each), the entities those memories are about, tasks, and chat messages, plus the relationships in the table above.

What Relate does in AgentOS:

| Relate feature | Where AgentOS uses it |
|---|---|
| Embedded, in-process | `MemoryStore` opens the store as a library. No database server. |
| Vector index + `SEARCH` clause | `recall()` finds seed memories by meaning, filtered to `status = 'active'` inside the search. |
| Cypher traversals | recall expands seeds through `ABOUT` / `RELATED_TO*0..1`; `inbox()` walks `READ` → `SUPERSEDES*1..5`; `why()` walks `DERIVED_FROM*1..4`. |
| Transactions | `remember()` decides confirm / supersede / contradict and writes all edges in one transaction; `claim_task()` is check-and-set. |
| Constraints | unique `Agent.name`, `Memory.id`, `Entity.name`, `Task.id`. |
| Indexes | `(subject, attribute)` index makes the supersede/contradict check constant-time as the store grows. |
| One writer per store | the AgentOS server is that writer. Other agents connect over **MCP** or HTTP instead of opening the file. |
| **WebAssembly build** (`@relate/relate-wasm`) | the web page loads the crew's graph into Relate *in the browser* and lets anyone run Cypher on it: 49 nodes and 185 relationships load in about 0.25 s. |
| Neo4j interop | `agentos export-cypher` writes MERGE statements for Neo4j Browser or Aura (round-trip tested). `agentos push-neo4j` wraps `relate push`. See [docs/NEO4J.md](docs/NEO4J.md). |

The heart of it, the stale-belief alert, is one query:

```cypher
MATCH (a:Agent {name:$agent})-[:READ]->(old:Memory {status:'superseded'})
MATCH (latest:Memory {status:'active'})-[:SUPERSEDES*1..5]->(old)
WHERE NOT (a)-[:READ]->(latest)
RETURN old.text AS you_believed, latest.text AS now_true
```

Recall is vector search, then the graph, in small indexed steps so busy topics can't flood the result:

```cypher
MATCH (m:Memory)
SEARCH m IN (VECTOR INDEX memory_embedding FOR vector($q, 256, FLOAT32)
             WHERE m.status = 'active' LIMIT $k) SCORE AS score
RETURN m.id, score
// topics of the seeds, then their strongest related topics
UNWIND $seeds AS sid MATCH (s:Memory {id:sid})-[:ABOUT]->(e:Entity) RETURN sid, e.name
UNWIND $topics AS t MATCH (e:Entity {name:t})-[r:RELATED_TO]-(e2) WITH t, e2, r ORDER BY r.weight DESC
RETURN t, collect(e2.name)[..6]
// the best few current memories per topic
UNWIND $topics AS t MATCH (:Entity {name:t})<-[:ABOUT]-(m:Memory {status:'active'})
WITH t, m ORDER BY m.confidence DESC, m.seq DESC RETURN t, collect(m.id)[..6]
```

Every recall result says how it was found: `vector`, `graph:<topic>` (reached through the graph with no shared words), or `entity:<topic>` (the question named a topic the graph knows).

## By the numbers

Measured with `python bench/benchmark.py`. Seeded and reproducible; method and caveats in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

Read this as a capability comparison, not a contest: the baselines have no way to record who read what or who disagrees, so their 0% in the last two columns is structural. That gap is the point. Those answers need relationships, and only the graph has them.

5 agents, 160 shared facts, 65 later corrected, 17 weaker wrong claims planted. Same records, queries and embedding for every setup:

| Memory setup | Correct answers | Stale after a correction | Misled by a weak claim | Disagreements flagged | Readers alerted |
|---|---|---|---|---|---|
| Private memory per agent | 24.4% | 18.5% | 17.6% | 0% | 0% |
| Shared vector store | 59.4% | 100% | 0% | 0% | 0% |
| Shared store, newest wins | 89.4% | 0% | 100% | 0% | 0% |
| Shared store, highest confidence wins | 100% | 0% | 0% | 0% | 0% |
| **AgentOS** | 100% | 0% | 0% | 100% | 100% |

- **0 duplicate task claims** in 1,600 simultaneous attempts (200 rounds × 8 agents). The same race without a transaction: 1,400.
- **Recall** (vector + graph + entity): 27 ms median at 1,000 memories, 99 ms at 5,000. **Writes**: 6 ms median. **Stale-belief inbox**: about 1 ms.
- **Size**: 18 MB for 5,000 memories in one file (about 3.7 KB each, embedding included).
- **Optimization along the way:** graph expansion went from 1,239 ms to about 20 ms per recall after we split one variable-length pattern into capped, indexed lookups.

## Security

Shared memory is read by every agent and sent to the model, so AgentOS treats every write as untrusted:

| Protection | How |
|---|---|
| **Secrets and personal data never stored** | `guard.py` redacts API keys (OpenAI-style, GitHub, AWS, Slack, Google), JWTs, bearer tokens, `password: …`, private keys, emails, phone numbers, Luhn-valid card numbers and IBANs before the write. `AGENTOS_GUARD=block` refuses the write instead. The demo story shows it: Nimbus tries to save deploy credentials. |
| **The model never sees secrets** | live mode sends only recalled memories, and those are already redacted. Your `NEBIUS_API_KEY` stays on the server; `/api/info` only says whether one is set. |
| **Local by default** | the server listens on `127.0.0.1`. With `--host 0.0.0.0` it refuses to start unless `AGENTOS_TOKEN` (or `--token`) is set; then every `/api` and `/mcp` call needs it. |
| **Cross-site protection** | state-changing requests must be JSON and same-origin; unknown `Host` headers are refused (DNS rebinding). We found and fixed this: before the fix, any website could POST `text/plain` to your local server and reset the store. |
| **Destructive actions** | the demo/live buttons that rebuild the store only work from this machine, and `--no-reset` turns them off. |
| **Bounded input** | limits on text (2,000 chars), agent names, topics, evidence, `k`, queries and request bodies (64 KB). Bad input gets a 400 error, not a crash. |
| **Read-only Cypher** | the `cypher` tool rejects write clauses, `CALL` and `LOAD CSV`, and runs in a transaction that rolls back if it writes. |
| **No HTML injection** | the page escapes everything agents write. A strict Content-Security-Policy, `nosniff` and `frame-ancestors 'none'` are set. |
| **Audit trail** | every belief keeps its author, time, what it replaced, who read it and who resolved a conflict. Nothing is silently overwritten. |

## Setup and run

**Prerequisites:** Python 3.10+. No API key, no Docker, no database server.

```bash
git clone https://github.com/tejas-52/agentos.git && cd agentos
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**First result (10 seconds), from the committed store:**

```bash
python -m agentos stats
python -m agentos tasks
python -m agentos inbox Mochi          # what Mochi still believes that has changed
python -m agentos why m_032ebedc56     # why Nimbus thought it was safe to ship
```

**The live board (recommended):**

```bash
python -m agentos serve
# open http://127.0.0.1:8765  and press "Run the demo story"
```

The button rebuilds `data/agentos.rl` with new memory ids, so ids quoted in this README (like `m_032ebedc56`) stop resolving. To get the committed store back: stop the server, then `git checkout data/agentos.rl`. To keep it safe, start with `python -m agentos serve --no-reset` and use the live page instead.

You'll see five agents work through a dark-mode release:

1. Mochi researches and writes findings, including *"tokens live in theme.css"* and *"minimum Safari is 16"*.
2. Sprout reads the tokens fact for the release notes.
3. Pixel and Jelly claim the build task **at the same instant**. Exactly one wins.
4. Pixel recalls *"how do I switch the theme at night?"*. Some results come straight from vector search, others arrive through the graph.
5. Pixel finds the tokens moved to `tokens.json`. The old fact is **superseded**, and Sprout and Mochi get **stale-belief alerts**.
6. Jelly says the minimum is Safari 15 with lower confidence. That's a **contradiction**, so it's flagged and not dropped.
7. Nimbus refuses to ship while a conflict is open. Mochi re-checks analytics and **resolves** it with evidence.
8. Sprout writes release notes from current beliefs only.
9. Nimbus tries to save deploy credentials (an access key, an email, a phone number). The **data guard redacts them** before they reach shared memory.
10. Nimbus ships, and **`why`** shows the evidence chain.

"Run the demo story" rebuilds `data/agentos.rl` with this story. The same story runs in the terminal with `python -m agentos demo` (sample output in [`docs/demo-output.txt`](docs/demo-output.txt)).

**Run the crew on a real model (Nebius Token Factory):**

```bash
cp .env.example .env          # put your NEBIUS_API_KEY in .env
python -m agentos check       # preflight: key, model listed, one tiny call; suggests models if needed
python -m agentos --store data/live-run.rl crew "Add CSV export to the reports page" --transcript docs/live-run.md
```

Or type a mission into the board and press **Run live on Nebius**. Each agent claims its task, recalls from the shared graph, reads its inbox and open conflicts, and returns structured memories (`subject / attribute / value / confidence / evidence`). AgentOS then decides in a transaction whether each one confirms, supersedes or contradicts what the crew already believes.

**Time travel and review:**

```bash
python -m agentos at Sprout 28     # what Sprout believed at moment 28; STALE marks facts already replaced
python -m agentos review           # work that rests on a fact that has since changed
```

On the board, drag the timeline under the stats: the graph, chat, tasks, conflicts and alerts all rewind to that moment. At moment 28, Sprout's release-notes draft is flagged **needs review**, because Pixel just replaced the fact it was built on.

**Two agents in separate processes:**

```bash
python examples/two_agents.py
```

Ada and Bo run every step in their own OS process with their own MCP session. Ada's fact is recalled by Bo, Bo corrects it, Ada's inbox tells her, and they race for a task with one winner. To do the same with Claude Code and Cursor, this repo ships `.mcp.json`, `.cursor/mcp.json` and `AGENTS.md` / `CLAUDE.md` rules; see [docs/TWO_CODING_AGENTS.md](docs/TWO_CODING_AGENTS.md).

**Connect your own agent over MCP** (while `serve` is running):

```bash
claude mcp add --transport http agentos http://127.0.0.1:8765/mcp     # Claude Code
python examples/mcp_agent.py                                          # a separate-process agent
```

Tools: `register_agent, remember, recall, inbox, ack, conflicts, resolve, why, believed_at, needs_review, add_task, claim_task, release_task, complete_task, list_tasks, post, cypher` (read-only).

**Tests:**

```bash
python -m pytest -q          # 54 tests: memory logic, time travel, races, persistence, data guard,
                             # input limits, read-only cypher, cross-site / host / token checks,
                             # Nebius client against a fake API (retry, JSON repair, key never leaked),
                             # Neo4j Cypher export round trip
python bench/benchmark.py    # the numbers above (about 2 minutes)
```

**No Python?** Open `web/index.html` directly, or publish `web/` with the included GitHub Pages workflow (`.github/workflows/pages.yml`; enable Pages → Source: GitHub Actions). The page loads `web/snapshot.js` (exported from the store), replays the story, and runs Relate in the browser from `web/relate/`.

## Where the data lives

- **`data/agentos.rl`**: the persistent Relate store (single file), committed to this repo. It holds the full demo story: 5 agents, 18 memories (3 replaced, 1 with redacted secrets), 5 tasks, 1 resolved conflict, and every read with the moment it happened.
- `web/snapshot.json` / `web/snapshot.js`: a JSON export of the same graph for the static web view (`python -m agentos export`).
- `data/agentos.cypher`: the same graph as Cypher for Neo4j (`python -m agentos export-cypher`).
- `data/live-run.rl` + `docs/live-run.md`: a real run on Nebius, after you run the live command above.

Inspect the store yourself with nothing but Relate:

```python
import relate
db = relate.connect("data/agentos.rl", read_only=True)
for row in db.execute("""
    MATCH (n:Memory)-[:SUPERSEDES]->(o:Memory)<-[:WROTE]-(a:Agent)
    RETURN a.name AS who_was_wrong, o.text AS old, n.text AS now_true"""):
    print(row)
```

Or: `python -m agentos cypher "MATCH (a:Agent)-[r:READ]->(m:Memory {status:'superseded'}) RETURN a.name, m.text"`. Stop `serve` first: Relate allows one open connection per store.

## Architecture

```
  Claude Code / Cursor ──MCP──┐
  your agent (HTTP)  ─────────┤         ┌──────────────────────────────┐
  web board (SSE)   ──────────┼────────▶│  agentos serve               │
  examples/mcp_agent.py ──────┘         │  MemoryStore                 │
                                        │   one writer thread          │──▶ data/agentos.rl
  agentos crew (Nebius LLM) ───────────▶│   every op = 1 transaction   │    (Relate, single file)
                                        └──────────────────────────────┘
```

A Relate connection belongs to the thread that opened it, and a store has one writer. `MemoryStore` opens the connection on one dedicated worker thread and ships every operation there, each wrapped in a transaction. Any number of agent threads, MCP sessions or HTTP clients can share the graph without clobbering each other.

```
agentos/
  store.py    graph model, remember/recall/inbox/conflicts/resolve/why/tasks (all Cypher)
  guard.py    data guard: redacts secrets and personal data, input limits
  neo4j.py    Cypher export for Neo4j, wrapper for `relate push`
  embed.py    deterministic 256-dim hashing embedder (offline, reproducible)
  crew.py     the five agents: scripted story + live Nebius loop
  llm.py      stdlib client for Nebius Token Factory (OpenAI-compatible)
  server.py   web UI + JSON API + SSE + MCP (streamable HTTP), security middleware
bench/benchmark.py  correctness vs baselines, task races, speed and size
examples/two_agents.py  two agents in separate processes over MCP
web/relate/     Relate 1.6.0 WebAssembly build (Apache-2.0), for the in-browser console
AGENTS.md, CLAUDE.md, .mcp.json, .cursor/mcp.json   rules and configs for coding agents
  cli.py      python -m agentos ...
web/index.html  landing page + live board (no build step)
data/agentos.rl the persistent store
```

## Honest limits

- Embeddings come from a local hashing embedder, so anyone can run everything offline with identical results. It matches words and word parts, not deep meaning. The graph expansion and entity anchoring do much of the semantic work. Swapping in a real embedding model only changes `embed.py`.
- One AgentOS process owns the store (Relate's single-writer rule). Other agents scale out by connecting to it over MCP or HTTP.
- Contradiction detection needs structured facts (`subject`, `attribute`, `value`). The live prompt asks the model for them. Free-text memories are still stored, recalled and linked, but not compared.

## Status and contributing

AgentOS is at an early stage (version 0.1.0) and has one maintainer. It started in December 2026 as a hackathon project. The API and the store format can still change.

Bug reports, questions and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). For security problems, see [SECURITY.md](SECURITY.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## License

MIT

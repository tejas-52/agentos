# AgentOS — Devpost submission text

**Tagline:** Shared memory for AI agents. One Relate graph: every disagreement flagged, every affected agent alerted, secrets never stored.

## Inspiration

Every multi-agent demo looks great until two agents disagree, or one keeps working from something another agent already proved wrong. Each agent has its own context window and maybe its own vector store, but no shared sense of *what is true now, who said it, and who needs to hear that it changed*. That's a relationships problem, so we built it on a graph.

## What it does

AgentOS gives a crew of AI agents one memory, stored in a single Relate file.

- **Remember:** an agent writes a memory. If it states a value for something the crew already has a belief about, AgentOS decides in one transaction whether it **confirms** it, **supersedes** it (better supported) or **contradicts** it (weaker, so it's flagged and kept).
- **Recall:** vector search finds memories by meaning, then the graph follows shared topics to memories that use completely different words. Every result says how it was found (`vector`, `graph:<topic>`, `entity:<topic>`), and only current beliefs come back.
- **Stale-belief alerts:** anyone who *read* a fact that has since been superseded gets an inbox alert pointing at the new one. This is one Cypher pattern: `(agent)-[:READ]->(old)<-[:SUPERSEDES*]-(latest)`.
- **Conflicts:** open contradictions are listed and can be resolved with evidence. Our deployer agent refuses to ship while one is open.
- **Why:** any belief explains itself: author, evidence chain (`DERIVED_FROM*`), what it replaced, who confirmed it, who disputed it, who read it.
- **Tasks:** claiming is check-and-set in a Relate transaction and respects `DEPENDS_ON`. Eight threads racing for one task always produce exactly one winner.
- **Time travel:** every read and replacement carries its moment. Drag a slider to see what each agent believed at any point, and what was already outdated without them knowing.
- **Needs review:** when a fact changes, any work built on it (`DERIVED_FROM`) is flagged at once. In the demo, Sprout's release-notes draft gets flagged the second Pixel replaces the fact it rested on.
- **Relate in the browser:** the page loads the crew's graph into Relate's WebAssembly build so anyone can run Cypher on it in their tab, with no install.
- **Neo4j:** `export-cypher` writes MERGE statements for Neo4j Browser or Aura (round-trip tested), and `push-neo4j` wraps `relate push`.

Two agents in separate processes can share memory over MCP (`examples/two_agents.py`), and the repo ships configs and rules for Claude Code and Cursor. It also ships with a five-agent crew (Mochi the researcher, Pixel the coder, Jelly the tester, Sprout the writer, Nimbus the deployer), a scripted story that needs no API key, a live mode where every agent thinks with an LLM on **Nebius Token Factory**, an **MCP server** so Claude Code or any MCP agent can join the same memory, and a live web board that streams the graph as agents write.

## By the numbers

On a seeded benchmark (5 agents, 160 shared facts, 65 corrected, 17 weaker wrong claims), against private memory and three shared-vector-store setups:
- AgentOS answered **100%** correctly. A plain shared vector store got 59.4% and returned the **old value after every correction**.
- **100% of disagreements flagged and 35/35 affected agents alerted.** Every baseline: 0%, including the one that also answered correctly.
- **0 duplicate task claims** in 1,600 simultaneous attempts, versus 1,400 without a transaction.
- Recall: 27 ms at 1,000 memories, 99 ms at 5,000. 18 MB for 5,000 memories in one file.

## Security

- **Data guard:** API keys, tokens, passwords, private keys, emails, phone numbers, card numbers and IBANs are redacted before anything is stored, so neither other agents nor the LLM ever see them.
- **Local by default:** the server won't listen on a network address without an access token.
- **Cross-site protection:** requests from other websites and unknown hosts are refused. We found and fixed a real hole where any webpage could wipe the local store.
- **Bounded inputs and read-only Cypher.**
- **Audit trail:** every write has an author and a history.
- 54 automated tests, run in CI on Linux, macOS and Windows.

## How we built it

- **Relate** (`relate-db` Python package), **single-file mode**: `data/agentos.rl` is committed to the repo.
  - vector index with an in-search filter (`WHERE m.status = 'active'`) for recall
  - variable-length traversals for graph expansion, alerts and provenance
  - transactions for supersede/contradict decisions and task claims
  - uniqueness constraints on agents, memories, entities and tasks
- Relate allows one writer per store, and a connection belongs to its thread. `MemoryStore` therefore runs every operation on one dedicated writer thread, each inside a transaction. The server (Starlette + MCP SDK streamable HTTP) is that single writer, and other agents connect over MCP or HTTP.
- A deterministic 256-dim hashing embedder keeps everything reproducible offline.
- The web UI is one HTML file with no build step: a choreographed hero (the mascots land, then a fan of memory "feathers" opens behind a giant AGENTOS set with `mix-blend-mode: darken`), and a live board with a canvas force-directed graph, SSE updates, conflict resolution buttons and provenance.

## Challenges

- **One writer, many agents.** Our first design let every agent open the store, and the second connection failed with `storage locked`. Routing everything through one transactional writer turned that constraint into a feature: there's no way for two agents to interleave half-written beliefs.
- **Supersede or contradict?** Overwriting silently loses information, but keeping everything returns stale facts. Confidence decides: a better-supported claim supersedes, a weaker one is kept and flagged until someone resolves it with evidence.
- **Replaying history.** We record a sequence number on every memory, claim, completion, supersession and resolution, so the board can rebuild the graph exactly as it was at any moment.

## Accomplishments

- Recall went from 1,239 ms to about 20 ms after we replaced one exploding variable-length pattern with capped, indexed lookups.

- Stale-belief alerts with no alert table: they are pure graph.
- A real race test: 8 threads, 1 task, 1 winner, every run.
- Judges can clone, run `python -m agentos why <id>` and see why the deploy happened, in under a minute, with no keys.

## What we learned

Agent memory isn't a list of embeddings. The valuable part is the edges between memories: authorship, replacement, disagreement, evidence and readership.

## What's next

- Pluggable real embeddings (Nebius embedding models) behind the same `embed()` call
- Pull a subgraph from a team's Neo4j instance as seed knowledge for the crew
- Per-agent permissions: who may resolve conflicts or write to which topics

## Built with

relate, relate-wasm, webassembly, neo4j, cypher, python, mcp, starlette, nebius-token-factory, deepseek, javascript, html, css

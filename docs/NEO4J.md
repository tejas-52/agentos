# AgentOS memory in Neo4j

AgentOS keeps the crew's memory in a local Relate file. When you want it in Neo4j (a team instance, Aura, or to explore it in Bloom), there are two routes.

## 1. Paste-able Cypher (no credentials, tested)

```bash
python -m agentos export-cypher          # writes data/agentos.cypher
```

The file has uniqueness constraints, then `MERGE` statements for every agent, memory, topic and task, then every relationship (`WROTE`, `READ`, `SUPERSEDES`, `CONTRADICTS`, `DERIVED_FROM`, `CONFIRMED`, `ABOUT`, `RELATED_TO`, `FOR_TASK`, `DEPENDS_ON`, `CLAIMED`). Run it in Neo4j Browser, the Aura console, or `cypher-shell -f data/agentos.cypher`. Because it uses `MERGE`, running it twice changes nothing.

`tests/test_neo4j_export.py` loads the export into a fresh graph and checks that every relationship type arrives with the same count, and that the stale-belief pattern gives the same answer.

Try this in Neo4j afterwards:

```cypher
MATCH (a:Agent)-[r:READ]->(old:Memory)<-[s:SUPERSEDES]-(new:Memory)
WHERE r.first_seq < s.seq
RETURN a, old, new
```

## 2. Relate's own push (needs the Relate CLI)

```bash
# neo4j.env (chmod 600):
#   NEO4J_URI=neo4j+s://<instance-id>.databases.neo4j.io
#   NEO4J_USERNAME=neo4j
#   NEO4J_PASSWORD=<password>
#   NEO4J_DATABASE=neo4j
python -m agentos push-neo4j --to neo4j.env            # dry run: shows what would change
python -m agentos push-neo4j --to neo4j.env --apply    # push
```

This wraps `relate push --to neo4j.env --database data/agentos.rl --labels Agent,Memory,Entity,Task`. Relate merges on the uniqueness constraints AgentOS already defines. Stop `agentos serve` first, because Relate allows one open connection per store. We couldn't run this route in our build environment (the Relate CLI installer was unreachable there), so try the dry run first.

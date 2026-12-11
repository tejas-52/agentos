"""The Cypher export loads back into a fresh graph with nothing lost."""
from agentos.crew import run_scripted
from agentos.neo4j import export_cypher, load_into, lit
from agentos.store import MemoryStore


def test_cypher_literals_escape():
    assert lit("it's a \\ path\nnext") == "'it\\'s a \\\\ path\\nnext'"
    assert lit([1, "a", None]) == "[1, 'a', null]"


def test_export_round_trip(tmp_path):
    with MemoryStore(str(tmp_path / "a.rl")) as a:
        run_scripted(a, log=lambda *_: None)
        text, counts = export_cypher(a)
        src_rels = a.query("MATCH (x)-[r]->(y) WHERE NOT x:Message AND NOT y:Message AND NOT type(r) IN ['POSTED'] "
                           "RETURN type(r) AS t, count(*) AS n ORDER BY t")
        src_stale = a.query("MATCH (a:Agent)-[:READ]->(o:Memory)<-[:SUPERSEDES]-(n:Memory) RETURN count(*) AS c")
    with MemoryStore(str(tmp_path / "b.rl")) as b:
        load_into(b, text)
        nodes = b.query("MATCH (n) WHERE n:Agent OR n:Memory OR n:Entity OR n:Task RETURN count(n) AS c")[0]["c"]
        assert nodes == counts["nodes"]
        assert b.query("MATCH (x)-[r]->(y) RETURN type(r) AS t, count(*) AS n ORDER BY t") == src_rels
        assert b.query("MATCH (a:Agent)-[:READ]->(o:Memory)<-[:SUPERSEDES]-(n:Memory) RETURN count(*) AS c") == src_stale

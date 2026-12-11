"""Security tests: data guard, input limits, and the HTTP surface."""
import json

import pytest
from starlette.testclient import TestClient

from agentos import guard
from agentos.guard import GuardError, scan
from agentos.server import create_app
from agentos.store import AgentOSError, MemoryStore

SECRETS = {
    "api_key": "use sk-live9f8e7d6c5b4a3f2e1d0c to call the model",
    "aws": "creds AKIAIOSFODNN7EXAMPLE in the runbook",
    "github": "ghp_1234567890abcdefghijABCDEFGHIJ123456 is the bot token",
    "jwt": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
    "email": "ask jane.doe@acme.example",
    "phone": "call +49 151 2345 6789 tonight",
    "card": "card 4242 4242 4242 4242 on file",
    "iban": "IBAN DE89 3704 0044 0532 0130 00",
    "password": "password: hunter2xyz",
    "private_key": "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----",
}
SAFE = [
    "Safari 15.4 is 9.1% of checkout sessions",
    "38% of support tickets ask for dark mode",
    "Deploy v2.3.1 to 3 regions on 2026-12-11",
    "Design tokens moved to tokens.json",
    "Order 1234 5678 shipped",           # not a valid card (fails Luhn)
]


@pytest.mark.parametrize("name,text", SECRETS.items())
def test_guard_catches_secrets(name, text):
    red, kinds = scan(text)
    assert kinds, name
    assert "REDACTED" in red


@pytest.mark.parametrize("text", SAFE)
def test_guard_leaves_facts_alone(text):
    assert scan(text) == (text, [])


@pytest.fixture
def mem(tmp_path):
    s = MemoryStore(str(tmp_path / "s.rl"))
    yield s
    s.close()


def test_secrets_never_reach_the_store(mem):
    r = mem.remember("Nimbus", "key sk-live9f8e7d6c5b4a3f2e1d0c, mail jane.doe@acme.example",
                     subject="deploy", attribute="key", value="sk-live9f8e7d6c5b4a3f2e1d0c")
    assert set(r["redacted"]) == {"api_key", "email"}
    raw = json.dumps(mem.query("MATCH (m:Memory) RETURN m.text AS t, m.value AS v"))
    assert "sk-live" not in raw and "jane.doe" not in raw
    mem.post("Nimbus", "token is ghp_1234567890abcdefghijABCDEFGHIJ123456")
    assert "ghp_" not in json.dumps(mem.query("MATCH (x:Message) RETURN x.text AS t"))


def test_block_mode_refuses(mem, monkeypatch):
    monkeypatch.setenv("AGENTOS_GUARD", "block")
    with pytest.raises(GuardError):
        mem.remember("A", "password: hunter2xyz")
    assert mem.query("MATCH (m:Memory) RETURN count(m) AS c")[0]["c"] == 0


def test_input_limits(mem):
    with pytest.raises(GuardError):
        mem.remember("A", "x" * (guard.MAX_TEXT + 1))
    with pytest.raises(GuardError):
        mem.remember("bad name; DROP", "hello")
    with pytest.raises(GuardError):
        mem.recall("A", "q" * (guard.MAX_QUERY + 1))
    with pytest.raises(GuardError):
        mem.remember("A", "   ")
    r = mem.remember("A", "many topics", entities=[f"topic-{i}" for i in range(50)])
    assert len(r["entities"]) <= guard.MAX_ENTITIES + 2


@pytest.mark.parametrize("q", ["CREATE (:X)", "MATCH (n) DETACH DELETE n", "MATCH (n) SET n.x = 1",
                               "LOAD CSV FROM 'file:///etc/passwd' AS l RETURN l", "CALL db.labels()"])
def test_cypher_tool_refuses_writes(mem, q):
    with pytest.raises(AgentOSError):
        mem.query(q)


# ------------------------------------------------------------------ HTTP
@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "h.rl"))
    with TestClient(app) as c:
        yield c
    app.store.close()


@pytest.fixture
def locked(tmp_path):
    app = create_app(str(tmp_path / "t.rl"), token="s3cret-token")
    with TestClient(app) as c:
        yield c
    app.store.close()


def test_api_roundtrip(client):
    r = client.post("/api/remember", json={"agent": "Ops", "text": "Tokens live in tokens.json",
                                           "subject": "tokens", "attribute": "location", "value": "tokens.json"})
    assert r.status_code == 200 and r.json()["outcome"] == "new"
    hits = client.post("/api/recall", json={"query": "where do tokens live"}).json()
    assert hits[0]["text"] == "Tokens live in tokens.json"
    assert client.get("/api/state").json()["stats"]["memories"] == 1


def test_cross_site_post_is_refused(client):
    r = client.post("/api/demo", content='{"pace":0}', headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    r = client.post("/api/demo", json={"pace": 0}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_unknown_host_is_refused(client):
    assert client.get("/api/state", headers={"Host": "evil.example"}).status_code == 421


def test_bad_input_is_400_not_500(client):
    assert client.post("/api/remember", json={"agent": "x" * 80, "text": "hi"}).status_code == 400
    assert client.post("/api/remember", json=["not", "an", "object"]).status_code == 400
    assert client.post("/api/remember", json={"agent": "A", "text": "a" * 70000}).status_code == 413


def test_token_required_when_set(locked):
    assert locked.get("/api/state").status_code == 401
    assert locked.get("/api/state", headers={"X-AgentOS-Token": "wrong"}).status_code == 401
    assert locked.get("/api/state", headers={"Authorization": "Bearer s3cret-token"}).status_code == 200
    assert locked.post("/mcp", json={}).status_code == 401
    info = locked.get("/api/info").json()
    assert info["token_required"] is True and "s3cret" not in json.dumps(info)


def test_api_key_never_exposed(client, monkeypatch):
    monkeypatch.setenv("NEBIUS_API_KEY", "nb-very-secret-value-123")
    assert "nb-very-secret" not in client.get("/api/info").text
    assert "nb-very-secret" not in client.get("/").text


def test_page_has_security_headers(client):
    r = client.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"


def test_redaction_markers_are_not_topics(mem):
    r = mem.remember("Nimbus", "use key AKIAIOSFODNN7EXAMPLE for the deploy", entities=["deploy"])
    assert "redacted" not in r["entities"] and "api_key" not in r["entities"]

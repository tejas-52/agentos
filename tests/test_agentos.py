"""Run with: python -m pytest -q"""
import threading

import pytest

from agentos.crew import run_live, run_scripted
from agentos.store import AgentOSError, MemoryStore


@pytest.fixture
def mem(tmp_path):
    s = MemoryStore(str(tmp_path / "t.rl"))
    for n in ("A", "B", "C"):
        s.register_agent(n)
    yield s
    s.close()


def test_supersede_and_inbox(mem):
    old = mem.remember("A", "Tokens live in theme.css", subject="tokens", attribute="location", value="theme.css", confidence=0.6)
    mem.recall("C", "where do tokens live")
    new = mem.remember("B", "Tokens moved to tokens.json", subject="tokens", attribute="location", value="tokens.json", confidence=0.9)
    assert new["outcome"] == "superseded"
    ids = [r["id"] for r in mem.recall("C", "tokens location", mark_read=False)]
    assert old["id"] not in ids and new["id"] in ids
    alerts = mem.inbox("C")
    assert alerts and alerts[0]["current_id"] == new["id"]
    mem.ack("C", new["id"])
    assert mem.inbox("C") == []


def test_confirm_and_contradict(mem):
    a = mem.remember("A", "min safari 16", subject="safari", attribute="min", value="16", confidence=0.7)
    assert mem.remember("B", "safari 16", subject="safari", attribute="min", value="16")["outcome"] == "confirmed"
    c = mem.remember("C", "min safari 15", subject="safari", attribute="min", value="15", confidence=0.4)
    assert c["outcome"] == "contradiction"
    assert len(mem.conflicts()) == 1
    mem.resolve("A", c["id"], a["id"], "new analytics")
    assert mem.conflicts() == []
    assert mem.why(c["id"])["replaced"][0]["id"] == a["id"]


def test_task_race_has_one_winner(mem):
    t = mem.add_task("build")
    results, barrier = [], threading.Barrier(8)

    def grab(i):
        barrier.wait()
        results.append(mem.claim_task(f"agent{i}", t["id"]))

    ths = [threading.Thread(target=grab, args=(i,)) for i in range(8)]
    [x.start() for x in ths]
    [x.join() for x in ths]
    assert sum(r["ok"] for r in results) == 1


def test_dependencies_block_claims(mem):
    a = mem.add_task("research")
    b = mem.add_task("build", [a["id"]])
    assert not mem.claim_task("B", b["id"])["ok"]
    mem.claim_task("A", a["id"])
    mem.complete_task("A", a["id"], "done")
    assert mem.claim_task("B", b["id"])["ok"]
    with pytest.raises(AgentOSError):
        mem.complete_task("C", b["id"])


def test_graph_expansion_finds_unworded_memory(mem):
    mem.remember("A", "Night shift users asked for dark mode", entities=["dark-mode"])
    mem.remember("B", "Contrast checker passes on every screen", entities=["dark-mode"])
    hits = mem.recall("C", "night shift users", k=1)
    vias = {h["text"]: h["via"] for h in hits}
    assert vias["Contrast checker passes on every screen"].startswith("graph:")


def test_cypher_is_read_only(mem):
    with pytest.raises(AgentOSError):
        mem.query("CREATE (:Nope)")
    assert mem.query("MATCH (n:Nope) RETURN count(n) AS c")[0]["c"] == 0


def test_scripted_story(tmp_path):
    with MemoryStore(str(tmp_path / "s.rl")) as s:
        snap = run_scripted(s, log=lambda *_: None)
    st = snap["stats"]
    assert st["agents"] == 5 and st["superseded"] == 3 and st["open_conflicts"] == 0 and st["needs_review"] == 0
    assert all(t["status"] == "done" for t in snap["tasks"])


def test_persists_to_single_file(tmp_path):
    p = str(tmp_path / "p.rl")
    with MemoryStore(p) as s:
        s.remember("A", "persist me")
    with MemoryStore(p) as s:
        assert s.snapshot()["stats"]["memories"] == 1


class FakeLLM:
    """Each agent repeats one shared fact and adds one of its own; the tester
    records a verdict. `lazy` agents only repeat the shared fact."""
    model = "fake"
    available = True

    def __init__(self, verdict="pass", lazy=()):
        self.verdict, self.lazy, self.calls = verdict, set(lazy), 0

    def chat_json(self, system, user, **kw):
        self.calls += 1
        name = system.split(",")[0].replace("You are ", "")
        mems = [{"text": f"{name} found the export uses UTF-8", "subject": "export", "attribute": "encoding",
                 "value": "utf-8", "confidence": 0.8, "entities": ["csv-export"]}]
        if name not in self.lazy:
            mems.append({"text": f"{name} did its own part of the CSV export", "kind": "change", "confidence": 0.6})
            if name == "Jelly" and self.verdict:
                mems.append({"text": f"CSV export tests: {self.verdict}", "kind": "test", "subject": "csv-export",
                             "attribute": "test-result", "value": self.verdict, "confidence": 0.9})
        return {"say": f"{name} done", "handoff": "next", "memories": mems}


def test_live_loop_with_fake_llm(tmp_path):
    with MemoryStore(str(tmp_path / "l.rl")) as s:
        snap = run_live(s, "Add CSV export", FakeLLM(), log=lambda *_: None)
    assert all(t["status"] == "done" for t in snap["tasks"])
    assert snap["stats"]["active"] >= 1


@pytest.mark.parametrize("verdict, reason", [("fail", "tests did not pass"), (None, "no test verdict")])
def test_live_deployer_will_not_ship_without_a_pass(tmp_path, verdict, reason):
    with MemoryStore(str(tmp_path / "l.rl")) as s:
        snap = run_live(s, "Add CSV export", FakeLLM(verdict=verdict), log=lambda *_: None)
    status = {t["title"].split(":")[0]: t["status"] for t in snap["tasks"]}
    assert status["Test"] == "done" and status["Ship"] == "open"
    assert any(reason in m["text"] for m in snap["memories"] if m["author"] == "Nimbus" and m["kind"] == "decision")


def test_live_agent_that_only_repeats_hands_the_task_back(tmp_path):
    llm = FakeLLM(lazy={"Sprout"})
    with MemoryStore(str(tmp_path / "l.rl")) as s:
        snap = run_live(s, "Add CSV export", llm, log=lambda *_: None)
    status = {t["title"].split(":")[0]: t["status"] for t in snap["tasks"]}
    assert status["Test"] == "done" and status["Document"] == "open" and status["Ship"] == "open"
    assert llm.calls == 3 + 2            # researcher, coder, tester once; writer twice (one retry); deployer never


def test_time_travel_and_needs_review(mem):
    old = mem.remember("A", "Tokens live in theme.css", subject="tokens", attribute="location", value="theme.css", confidence=0.6)
    mem.recall("C", "tokens theme.css")
    t_before = mem.now()
    draft = mem.remember("C", "Draft notes: colours from theme.css", evidence=[old["id"]])
    mem.remember("B", "Tokens moved to tokens.json", subject="tokens", attribute="location", value="tokens.json", confidence=0.9)
    before = {b["id"]: b for b in mem.believed_at("C", t_before)}
    assert before[old["id"]]["stale"] is False            # it was true when C read it
    after = {b["id"]: b for b in mem.believed_at("C")}
    assert after[old["id"]]["stale"] is True              # replaced, and C hasn't seen the update
    review = mem.needs_review()
    assert [r["id"] for r in review] == [draft["id"]] and review[0]["stale_when_written"] is False
    late = mem.remember("C", "Final notes: colours from theme.css", evidence=[old["id"]])
    flagged = {r["id"]: r["stale_when_written"] for r in mem.needs_review()}
    assert flagged[late["id"]] is True                    # built on a fact that was already replaced


# --- regression tests for the 2026-12-11 review -------------------------------

def test_repeating_a_fact_does_not_inflate_confidence(mem):
    a = mem.remember("A", "API limit is 100", subject="api", attribute="limit", value="100", confidence=0.5)
    for _ in range(5):
        r = mem.remember("A", "API limit is 100", subject="api", attribute="limit", value="100", confidence=0.5)
        assert r["outcome"] == "confirmed" and r["counted"] is False
    assert mem.why(a["id"])["memory"]["confidence"] == 0.5
    # an independent agent counts once, however often it repeats
    assert mem.remember("B", "limit 100", subject="api", attribute="limit", value="100")["counted"] is True
    assert mem.remember("B", "limit 100", subject="api", attribute="limit", value="100")["counted"] is False
    assert mem.why(a["id"])["memory"]["confidence"] == pytest.approx(0.6)
    assert mem.why(a["id"])["confirmed_by"] == ["B"]


def test_resolve_needs_an_open_contradiction(mem):
    x = mem.remember("A", "Deploy day is Friday", subject="deploy", attribute="day", value="friday")
    y = mem.remember("B", "Colour is blue", subject="ui", attribute="colour", value="blue")
    with pytest.raises(AgentOSError):
        mem.resolve("C", x["id"], y["id"])                     # nothing in dispute
    with pytest.raises(AgentOSError):
        mem.resolve("C", x["id"], x["id"])                     # same memory twice
    assert mem.why(y["id"])["memory"]["status"] == "active"
    assert mem.why(x["id"])["memory"]["status"] == "active"
    a = mem.remember("A", "region eu", subject="r", attribute="region", value="eu", confidence=0.6)
    b = mem.remember("B", "region us", subject="r", attribute="region", value="us", confidence=0.3)
    mem.resolve("C", a["id"], b["id"], "contract says eu")
    with pytest.raises(AgentOSError):
        mem.resolve("C", a["id"], b["id"])                     # already settled


def test_task_and_resolve_inputs_go_through_the_guard(mem):
    t = mem.add_task("deploy with password = hunter2secret, mail a@b.com")
    title = [k["title"] for k in mem.tasks() if k["id"] == t["id"]][0]
    assert "hunter2secret" not in title and "a@b.com" not in title
    for bad in ("x" * 500, "<script>", ""):
        with pytest.raises(ValueError):
            mem.claim_task(bad, t["id"])
    a = mem.remember("A", "region eu", subject="r", attribute="region", value="eu", confidence=0.6)
    b = mem.remember("B", "region us", subject="r", attribute="region", value="us", confidence=0.3)
    mem.resolve("C", a["id"], b["id"], reason="token = sk-abcdefghijklmnopqrstuv")
    reasons = [r["r"] for r in mem.query("MATCH ()-[s:SUPERSEDES]->() RETURN s.reason AS r")]
    assert not any("sk-abcdefghijklmnopqrstuv" in (r or "") for r in reasons)


@pytest.mark.parametrize("q", [
    "MATCH (m:Memory) WHERE m.text CONTAINS 'set' RETURN count(m) AS n",
    "MATCH (m:Memory) WHERE m.text CONTAINS \"create\" RETURN count(m) AS n",
    "MATCH (m:Memory) RETURN count(m) AS n // delete nothing",
])
def test_cypher_allows_reads_that_mention_write_words(mem, q):
    assert mem.query(q)[0]["n"] >= 0

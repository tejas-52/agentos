"""The Nebius client against a local fake OpenAI-compatible server."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from agentos.crew import run_live
from agentos.llm import LLM
from agentos.store import MemoryStore

SEEN = []


class Fake(BaseHTTPRequestHandler):
    calls = 0

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, {"data": [{"id": "meta-llama/Llama-3.3-70B-Instruct"}, {"id": "Qwen/Qwen3-32B"}]})

    def do_POST(self):
        Fake.calls += 1
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append({"auth": self.headers.get("Authorization"), "body": req})
        if Fake.calls == 1:                       # first call: transient overload
            return self._send(503, {"error": "busy"})
        name = req["messages"][0]["content"].split(",")[0].replace("You are ", "")
        content = "```json\n" + json.dumps({
            "say": f"{name} here", "handoff": "next",
            "memories": [{"text": f"{name}: CSV export must escape commas", "subject": "csv-export", "attribute": "escaping",
                          "value": "rfc4180", "confidence": 0.8, "entities": ["csv-export"],
                          "evidence": []},
                         {"text": f"{name} did its own part", "kind": "change", "confidence": 0.6}]
            + ([{"text": "CSV export tests pass", "kind": "test", "subject": "csv-export", "attribute": "test-result",
                 "value": "pass", "confidence": 0.9}] if name == "Jelly" else [])}) + "\n```"
        if "Say OK" in req["messages"][1]["content"]:
            content = "OK"
        self._send(200, {"choices": [{"message": {"content": content}}]})


@pytest.fixture
def fake(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("NEBIUS_API_KEY", "nb-test-key-123456")
    monkeypatch.setenv("NEBIUS_BASE_URL", f"http://127.0.0.1:{srv.server_port}/v1/")
    monkeypatch.setenv("NEBIUS_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
    Fake.calls = 0
    SEEN.clear()
    yield
    srv.shutdown()


def test_check_and_live_run(fake, tmp_path):
    llm = LLM()
    res = llm.check()
    assert res["ok"] and res["model_listed"] and res["reply"] == "OK"
    assert SEEN[-1]["auth"] == "Bearer nb-test-key-123456"
    with MemoryStore(str(tmp_path / "live.rl")) as s:
        snap = run_live(s, "Add CSV export", llm, log=lambda *_: None)
    assert all(t["status"] == "done" for t in snap["tasks"])
    # 5 agents wrote the same fact: one memory, confirmed by the others
    facts = [m for m in snap["memories"] if m["attribute"] == "escaping"]
    assert len(facts) == 1 and facts[0]["confidence"] > 0.8
    assert SEEN[-1]["body"]["model"] == "meta-llama/Llama-3.3-70B-Instruct"


def test_key_never_in_errors(monkeypatch):
    monkeypatch.setenv("NEBIUS_API_KEY", "nb-secret-should-not-leak")
    monkeypatch.setenv("NEBIUS_BASE_URL", "http://127.0.0.1:9/v1/")
    res = LLM().check()
    assert res["ok"] is False and "nb-secret" not in json.dumps(res)

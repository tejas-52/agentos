"""AgentOS benchmark: correctness vs. common baselines, plus speed and size.

    python bench/benchmark.py            # full run (~1 min), writes bench/results.json
    python bench/benchmark.py --quick    # smaller, for CI

The workload is synthetic and seeded, so every run gives the same numbers.
A crew of 5 agents shares facts about N things (services, configs, owners):

  * every thing gets an initial fact from one agent
  * 35% are later CORRECTED by another agent with stronger evidence
  * 15% get a WEAKER dissenting claim that is wrong (a disagreement)
  * 20% get an independent CONFIRMATION of the current value
  * agents ask about each thing before and after the changes

All systems see exactly the same records and the same queries, and answer
with the same rule: retrieve the top 5 by the same embedding, take the first
hit about the thing asked. They differ only in what the memory does.

  private      each agent only has its own memories (no sharing)
  shared       one shared vector store, append-only (a typical RAG memory)
  shared+newest  shared store, newest matching record wins (a common patch)
  shared+best    shared store, highest-confidence record wins (a smarter patch)
  agentos      AgentOS on Relate
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentos.embed import embed  # noqa: E402
from agentos.store import MemoryStore  # noqa: E402

AGENTS = ["Mochi", "Pixel", "Jelly", "Sprout", "Nimbus"]
WORDS_A = ["checkout", "billing", "search", "auth", "reports", "payments", "catalog", "inbox", "export", "profile",
           "pricing", "orders", "ledger", "notify", "upload", "gateway", "session", "invoice", "metrics", "audit"]
WORDS_B = ["service", "api", "worker", "db", "cache", "queue", "ui", "job"]
ATTRS = [("owner", ["team-red", "team-blue", "team-green", "team-gold", "team-plum"]),
         ("region", ["eu-west", "us-east", "ap-south", "eu-central"]),
         ("version", ["2.1", "2.2", "2.3", "3.0", "3.1"]),
         ("timeout", ["5s", "10s", "30s", "60s"]),
         ("min-safari", ["14", "15", "16", "17"])]


def make_world(n: int, seed: int = 7):
    rnd = random.Random(seed)
    names = [f"{a}-{b}" for a in WORDS_A for b in WORDS_B]
    rnd.shuffle(names)
    things = []
    for i in range(n):
        attr, vals = ATTRS[i % len(ATTRS)]
        v0 = rnd.choice(vals)
        t = {"subject": names[i], "attribute": attr, "initial": v0, "truth": v0,
             "author": rnd.choice(AGENTS), "conf": round(rnd.uniform(0.5, 0.75), 2), "events": []}
        r = rnd.random()
        if r < 0.35:
            v1 = rnd.choice([v for v in vals if v != v0])
            t["events"].append(("correct", rnd.choice([a for a in AGENTS if a != t["author"]]), v1, round(rnd.uniform(0.85, 0.95), 2)))
            t["truth"] = v1
        elif r < 0.50:
            vw = rnd.choice([v for v in vals if v != v0])
            t["events"].append(("dissent", rnd.choice([a for a in AGENTS if a != t["author"]]), vw, round(rnd.uniform(0.3, 0.45), 2)))
            t["disputed"] = True
        elif r < 0.70:
            t["events"].append(("confirm", rnd.choice([a for a in AGENTS if a != t["author"]]), v0, 0.8))
        things.append(t)
    return things


def text_for(kind, subject, attr, value):
    if kind == "initial":
        return f"The {attr} of {subject} is {value}"
    if kind == "correct":
        return f"Correction after checking: {subject} {attr} is now {value}"
    if kind == "dissent":
        return f"I think {subject} {attr} might be {value}"
    return f"Confirmed: {subject} {attr} is {value}"


def query_for(t):
    return f"what is the {t['attribute']} of {t['subject']}?"


# --------------------------------------------------------------------------- baselines
def cos(a, b):
    return sum(x * y for x, y in zip(a, b))


class VectorList:
    """Append-only shared memory: records + embeddings, top-k by cosine."""

    def __init__(self):
        self.recs = []

    def add(self, rec):
        rec = dict(rec, emb=embed(f"{rec['text']} {rec['subject']} {rec['attribute']} {rec['value']}"), seq=len(self.recs))
        self.recs.append(rec)

    def top(self, q, k=5, pool=None):
        qe = embed(q)
        pool = self.recs if pool is None else pool
        return sorted(pool, key=lambda r: -cos(qe, r["emb"]))[:k]


def answer(hits, t, newest=False, best=False):
    m = [h for h in hits if h["subject"] == t["subject"] and h["attribute"] == t["attribute"]]
    if not m:
        return None
    if newest:
        m = sorted(m, key=lambda h: -h["seq"])
    if best:
        m = sorted(m, key=lambda h: (-h["conf"], -h["seq"]))
    return m[0]["value"]


def run_baselines(things):
    out = {}
    shared, private = VectorList(), {a: VectorList() for a in AGENTS}
    rnd = random.Random(11)
    for t in things:
        rec = {"subject": t["subject"], "attribute": t["attribute"], "value": t["initial"], "conf": t["conf"],
               "text": text_for("initial", t["subject"], t["attribute"], t["initial"])}
        shared.add(rec)
        private[t["author"]].add(rec)
    for t in things:
        for kind, agent, val, conf in t["events"]:
            rec = {"subject": t["subject"], "attribute": t["attribute"], "value": val, "conf": conf,
                   "text": text_for(kind, t["subject"], t["attribute"], val)}
            shared.add(rec)
            private[agent].add(rec)
    askers = [rnd.choice(AGENTS) for _ in things]
    for name, fn in [
        ("private", lambda t, a: answer(private[a].top(query_for(t)), t, newest=True)),
        ("shared", lambda t, a: answer(shared.top(query_for(t)), t)),
        ("shared+newest", lambda t, a: answer(shared.top(query_for(t)), t, newest=True)),
        ("shared+best", lambda t, a: answer(shared.top(query_for(t)), t, best=True)),
    ]:
        out[name] = score(things, [fn(t, a) for t, a in zip(things, askers)], flagged=[False] * len(things))
        out[name]["stale_alerts_delivered_pct"] = 0.0
    return out


def score(things, answers, flagged):
    n = len(things)
    correct = sum(a == t["truth"] for t, a in zip(things, answers))
    unknown = sum(a is None for a in answers)
    corrected = [i for i, t in enumerate(things) if any(e[0] == "correct" for e in t["events"])]
    stale = sum(answers[i] == things[i]["initial"] for i in corrected)
    disputed = [i for i, t in enumerate(things) if t.get("disputed")]
    misled = sum(answers[i] not in (None, things[i]["truth"]) for i in disputed)
    caught = sum(flagged[i] for i in disputed)
    return {
        "correct_pct": round(100 * correct / n, 1),
        "unknown_pct": round(100 * unknown / n, 1),
        "stale_on_corrected_pct": round(100 * stale / max(1, len(corrected)), 1),
        "misled_on_disputed_pct": round(100 * misled / max(1, len(disputed)), 1),
        "disagreements_flagged_pct": round(100 * caught / max(1, len(disputed)), 1),
        "n_things": n, "n_corrected": len(corrected), "n_disputed": len(disputed),
    }


def run_agentos(things, path):
    rnd = random.Random(11)
    with MemoryStore(path) as s:
        for a in AGENTS:
            s.register_agent(a)
        for t in things:
            s.remember(t["author"], text_for("initial", t["subject"], t["attribute"], t["initial"]),
                       subject=t["subject"], attribute=t["attribute"], value=t["initial"], confidence=t["conf"])
        # phase 1: agents read the initial facts (they will need alerts later)
        readers = {}
        for t in things:
            a = rnd.choice(AGENTS)
            s.recall(a, query_for(t), k=5)
            readers[t["subject"]] = a
        for t in things:
            for kind, agent, val, conf in t["events"]:
                s.remember(agent, text_for(kind, t["subject"], t["attribute"], val),
                           subject=t["subject"], attribute=t["attribute"], value=val, confidence=conf)
        # alerts: every reader of a corrected fact should be told
        need = [(readers[t["subject"]], t) for t in things if any(e[0] == "correct" for e in t["events"])
                and readers[t["subject"]] not in (t["author"], next(e[1] for e in t["events"] if e[0] == "correct"))]
        inbox_cache = {a: {x["now_true"] for x in s.inbox(a)} for a in AGENTS}
        delivered = sum(any(t["subject"] in txt for txt in inbox_cache[a]) for a, t in need)
        # phase 2: ask again
        rnd2 = random.Random(11)
        answers, flagged = [], []
        for t in things:
            a = rnd2.choice(AGENTS)
            hits = s.recall(a, query_for(t), k=5, mark_read=False)
            m = [h for h in hits if h["subject"] == t["subject"] and h["attribute"] == t["attribute"]]
            answers.append(m[0]["value"] if m else None)
            flagged.append(bool(m and m[0]["contradicted_by"]))
        res = score(things, answers, flagged)
        res["stale_alerts_delivered_pct"] = round(100 * delivered / max(1, len(need)), 1)
        res["stale_alerts_needed"] = len(need)
    return res


# --------------------------------------------------------------------------- races
def race_naive(rounds, threads, latency=0.002):
    dup = 0
    for _ in range(rounds):
        board = {"owner": None}
        wins = []
        bar = threading.Barrier(threads)

        def go(i):
            bar.wait()
            if board["owner"] is None:          # check ...
                time.sleep(latency)              # ... agent/tool round-trip ...
                board["owner"] = i               # ... then act
                wins.append(i)

        ths = [threading.Thread(target=go, args=(i,)) for i in range(threads)]
        [x.start() for x in ths]
        [x.join() for x in ths]
        dup += len(wins) - 1
    return dup


def race_agentos(rounds, threads, path):
    dup = 0
    with MemoryStore(path) as s:
        for r in range(rounds):
            tid = s.add_task(f"task {r}")["id"]
            wins = []
            bar = threading.Barrier(threads)

            def go(i):
                bar.wait()
                if s.claim_task(f"agent{i}", tid)["ok"]:
                    wins.append(i)

            ths = [threading.Thread(target=go, args=(i,)) for i in range(threads)]
            [x.start() for x in ths]
            [x.join() for x in ths]
            dup += len(wins) - 1
    return dup


# --------------------------------------------------------------------------- speed / size
def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(math.ceil(p / 100 * len(xs))) - 1)]


def perf(n, path):
    rnd = random.Random(3)
    lat_w, lat_r, lat_i = [], [], []
    t0 = time.perf_counter()
    with MemoryStore(path) as s:
        for a in AGENTS:
            s.register_agent(a)
        for i in range(n):
            a = AGENTS[i % 5]
            subj = f"{rnd.choice(WORDS_A)}-{rnd.choice(WORDS_B)}-{i % 400}"
            t = time.perf_counter()
            s.remember(a, f"{subj} uses {rnd.choice(['redis', 'postgres', 'kafka', 's3'])} in {rnd.choice(['eu-west', 'us-east'])}",
                       subject=subj, attribute="backend", value=str(rnd.randint(1, 6)), confidence=rnd.uniform(0.4, 0.95),
                       entities=[subj.split('-')[0]])
            lat_w.append((time.perf_counter() - t) * 1000)
        write_s = time.perf_counter() - t0
        for i in range(200):
            q = f"which backend does {rnd.choice(WORDS_A)} {rnd.choice(WORDS_B)} use"
            t = time.perf_counter()
            s.recall(AGENTS[i % 5], q, k=8)
            lat_r.append((time.perf_counter() - t) * 1000)
        for a in AGENTS:
            t = time.perf_counter()
            s.inbox(a)
            lat_i.append((time.perf_counter() - t) * 1000)
        stats = s.snapshot()["stats"]
    t = time.perf_counter()
    MemoryStore(path).close()
    reopen = (time.perf_counter() - t) * 1000
    size = os.path.getsize(path)
    return {
        "memories": n, "superseded": stats["superseded"], "open_conflicts": stats["open_conflicts"],
        "write_p50_ms": round(statistics.median(lat_w), 2), "write_p95_ms": round(pct(lat_w, 95), 2),
        "writes_per_s": round(n / write_s, 1),
        "recall_p50_ms": round(statistics.median(lat_r), 2), "recall_p95_ms": round(pct(lat_r, 95), 2),
        "inbox_p50_ms": round(statistics.median(lat_i), 2),
        "reopen_ms": round(reopen, 1), "file_bytes": size, "bytes_per_memory": round(size / n),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default=str(Path(__file__).with_name("results.json")))
    a = ap.parse_args()
    n_things = 60 if a.quick else 160
    perf_sizes = [500] if a.quick else [1000, 5000]
    rounds = 50 if a.quick else 200

    tmp = tempfile.mkdtemp(prefix="agentos-bench-")
    things = make_world(n_things)
    print(f"Correctness: {n_things} things, 5 agents ...", flush=True)
    results = {"correctness": run_baselines(things)}
    results["correctness"]["agentos"] = run_agentos(things, os.path.join(tmp, "c.rl"))
    for k, v in results["correctness"].items():
        print(f"  {k:<14} {v}")

    print(f"Task races: {rounds} rounds x 8 agents ...", flush=True)
    results["races"] = {"rounds": rounds, "agents_per_round": 8,
                        "naive_duplicate_claims": race_naive(rounds, 8),
                        "agentos_duplicate_claims": race_agentos(rounds, 8, os.path.join(tmp, "r.rl"))}
    print("  ", results["races"])

    results["performance"] = []
    for n in perf_sizes:
        print(f"Speed and size at {n} memories ...", flush=True)
        r = perf(n, os.path.join(tmp, f"p{n}.rl"))
        results["performance"].append(r)
        print("  ", r)
    import platform
    import relate
    results["env"] = {"python": platform.python_version(), "platform": platform.platform(terse=True),
                      "relate_db": getattr(relate, "__version__", "1.6"), "cpus": os.cpu_count(),
                      "embedder": "local hashing, 256 dims", "seed": 7}
    Path(a.out).write_text(json.dumps(results, indent=2))
    print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()

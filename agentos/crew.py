"""The demo crew: five agents that share one AgentOS memory.

Two ways to run them:

* scripted  - deterministic, no API key. Reproduces the story in the README
              (supersession, stale-belief alerts, a task race, a conflict
              and its resolution, provenance). This is what built the
              committed store in data/agentos.rl.
* live      - every agent thinks with an LLM on Nebius Token Factory. Each
              turn the agent recalls from the shared graph, reads its inbox
              and open conflicts, then writes structured memories back.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Callable

from .store import MemoryStore

CREW = [
    {"name": "Mochi", "role": "researcher", "color": "#F7B39B", "does": "researches the problem, users and constraints"},
    {"name": "Pixel", "role": "coder", "color": "#4F5BF5", "does": "writes the code"},
    {"name": "Jelly", "role": "tester", "color": "#FF6F91", "does": "tests the work and checks facts"},
    {"name": "Sprout", "role": "writer", "color": "#7CCB4E", "does": "writes docs and release notes"},
    {"name": "Nimbus", "role": "deployer", "color": "#8CC4FF", "does": "ships to production when it is safe"},
]


def _say(store: MemoryStore, log: Callable[[str], None], agent: str, text: str, mentions=()):
    store.post(agent, text, mentions)
    log(f"  {agent:>6} > {text}")


# --------------------------------------------------------------------------- scripted
def run_scripted(store: MemoryStore, pace: float = 0.0, log: Callable[[str], None] = print) -> dict:
    """The README story. `pace` adds a pause between beats (for the live UI)."""

    def beat(title: str):
        log(f"\n== {title}")
        if pace:
            time.sleep(pace)

    for a in CREW:
        store.register_agent(a["name"], a["role"], a["color"])

    beat("1. Mission and task graph")
    t_research = store.add_task("Research dark mode for the Acme web app", task_id="t_research")["id"]
    t_build = store.add_task("Implement the dark theme", [t_research], task_id="t_build")["id"]
    t_test = store.add_task("Test dark mode across browsers", [t_build], task_id="t_test")["id"]
    t_docs = store.add_task("Write release notes", [t_test], task_id="t_docs")["id"]
    t_ship = store.add_task("Ship to production", [t_test, t_docs], task_id="t_ship")["id"]
    _say(store, log, "Nimbus", "Mission: ship dark mode for the Acme web app. Five tasks, wired with DEPENDS_ON.")

    beat("2. Mochi researches")
    store.claim_task("Mochi", t_research)
    m_demand = store.remember("Mochi", "38% of support tickets this quarter ask for dark mode, mostly from night-shift users",
                              kind="insight", subject="dark-mode", attribute="demand", value="38% of tickets",
                              confidence=0.85, entities=["dark-mode"], task=t_research)["id"]
    m_tokens = store.remember("Mochi", "Colour design tokens live in theme.css",
                              subject="design-tokens", attribute="location", value="theme.css",
                              confidence=0.6, entities=["design-tokens"], task=t_research)["id"]
    m_scheme = store.remember("Mochi", "Dark mode should follow the OS setting via prefers-color-scheme, mapped onto the design-tokens",
                              kind="decision", confidence=0.8, entities=["dark-mode", "prefers-color-scheme", "design-tokens"],
                              task=t_research)["id"]
    m_safari = store.remember("Mochi", "Analytics: oldest browser we must support is Safari 16",
                              subject="safari", attribute="min-version", value="16", confidence=0.6,
                              entities=["Safari", "browser-support"], task=t_research)["id"]
    store.complete_task("Mochi", t_research, "Research done: build on prefers-color-scheme and the design tokens.",
                        evidence=[m_demand, m_scheme])
    _say(store, log, "Mochi", "Research is in shared memory. Build on prefers-color-scheme + design tokens.", [m_scheme])

    beat("3. Sprout pre-reads and drafts the release notes")
    store.recall("Sprout", "where are the colour tokens defined for the release notes")
    m_draft = store.remember("Sprout", "Release notes draft: dark mode colours come from theme.css",
                             kind="doc", subject="release-notes", attribute="colour-source", value="theme.css",
                             confidence=0.6, entities=["release-notes", "design-tokens"], evidence=[m_tokens])["id"]
    _say(store, log, "Sprout", "Drafted the release notes from Mochi's research.", [m_draft])

    beat("4. Race: Pixel and Jelly both grab 'Implement' at the same instant")
    results: dict[str, dict] = {}
    barrier = threading.Barrier(2)

    def grab(agent):
        barrier.wait()
        results[agent] = store.claim_task(agent, t_build)

    th = [threading.Thread(target=grab, args=(a,)) for a in ("Pixel", "Jelly")]
    [t.start() for t in th]
    [t.join() for t in th]
    winner = next(a for a, r in results.items() if r["ok"])
    loser = next(a for a, r in results.items() if not r["ok"])
    _say(store, log, winner, "Claimed 'Implement the dark theme'.")
    _say(store, log, loser, f"Claim rejected: {results[loser]['reason']}. Moving on, no duplicate work.")
    if winner != "Pixel":  # the tester won the race, but building is the coder's job
        store.release_task(winner, t_build, "coder should build")
        store.claim_task("Pixel", t_build)
        _say(store, log, winner, "Actually this is Pixel's job. Released the task; Pixel has it now.")

    beat("5. Pixel recalls: memory found by meaning AND by graph")
    hits = store.recall("Pixel", "how do I switch the theme at night?", k=3)
    for h in hits:
        log(f"         recall [{h['via']:<26}] {h['score']:.2f}  {h['text']}")

    beat("6. Pixel finds the tokens moved: SUPERSEDES")
    m_tokens2 = store.remember("Pixel", "Design tokens moved from theme.css to tokens.json in the v3 refactor",
                               subject="design-tokens", attribute="location", value="tokens.json",
                               confidence=0.95, entities=["design-tokens", "tokens.json"], evidence=[m_tokens], task=t_build)["id"]
    m_impl = store.remember("Pixel", "Dark theme implemented as a [data-theme=dark] layer over tokens.json, toggled by prefers-color-scheme",
                            kind="change", confidence=0.9, entities=["dark-mode", "tokens.json", "prefers-color-scheme"],
                            evidence=[m_scheme, m_tokens2], task=t_build)["id"]
    store.complete_task("Pixel", t_build, "Dark theme built. Tokens are in tokens.json now, not theme.css.", evidence=[m_impl])
    _say(store, log, "Pixel", "Heads up: tokens moved to tokens.json. Old belief superseded.", [m_tokens2])
    for name in ("Sprout", "Mochi"):
        for alert in store.inbox(name):
            log(f"         inbox[{name}] you believed '{alert['you_believed']}' -> now '{alert['now_true']}' ({alert['updated_by']})")
    for r in store.needs_review():
        log(f"         NEEDS REVIEW ({r['author']}): '{r['text']}' rests on replaced fact '{r['replaced_fact']}'")

    beat("7. Jelly tests and disagrees about Safari: CONTRADICTS")
    store.claim_task("Jelly", t_test)
    m_safari_j = store.remember("Jelly", "Test matrix says Safari 15.4 still has 9% of our traffic, so the minimum is Safari 15",
                                subject="safari", attribute="min-version", value="15", confidence=0.55,
                                entities=["Safari", "browser-support"], task=t_test)["id"]
    m_contrast = store.remember("Jelly", "All dark-mode screens pass WCAG AA contrast on tokens.json colours",
                                kind="test", confidence=0.9, entities=["dark-mode", "tokens.json", "wcag"],
                                evidence=[m_impl], task=t_test)["id"]
    for c in store.conflicts():
        log(f"         CONFLICT {c['subject']}.{c['attribute']}: {c['a_author']} says {c['a_value']} vs {c['b_author']} says {c['b_value']}")
    _say(store, log, "Jelly", "I disagree with Mochi on minimum Safari. Flagged as a conflict.", [m_safari_j, m_safari])

    beat("8. Nimbus refuses to ship on an open conflict; Mochi resolves it with evidence")
    open_c = store.conflicts()
    _say(store, log, "Nimbus", f"Ship check: {len(open_c)} open conflict(s). Not shipping until resolved.")
    m_safari_ev = store.remember("Mochi", "Re-ran analytics for the last 90 days: Safari 15.4 is 9.1% of checkout sessions",
                                 kind="evidence", confidence=0.95, entities=["Safari", "analytics"], evidence=[m_safari_j])["id"]
    store.resolve("Mochi", m_safari_j, m_safari, reason="90-day analytics confirm Safari 15 traffic")
    store.remember("Nimbus", "Safari 15 traffic is real", subject="safari", attribute="min-version", value="15")  # confirms
    _say(store, log, "Mochi", "Jelly was right: minimum is Safari 15. Resolved, with evidence attached.", [m_safari_ev])
    store.complete_task("Jelly", t_test, "Tests pass on Safari 15+, Chrome, Firefox. Contrast AA.", evidence=[m_contrast, m_safari_j])

    beat("9. Sprout writes release notes and catches up on stale beliefs")
    store.claim_task("Sprout", t_docs)
    for alert in store.inbox("Sprout"):
        store.ack("Sprout", alert["current_id"])
    notes = store.remember("Sprout", "Release notes: dark mode follows your OS, colours from tokens.json, supported from Safari 15",
                           kind="doc", subject="release-notes", attribute="colour-source", value="tokens.json",
                           confidence=0.9, entities=["dark-mode", "release-notes"],
                           evidence=[m_demand, m_impl, m_safari_j], task=t_docs)["id"]
    store.complete_task("Sprout", t_docs, "Release notes written from current beliefs only.", evidence=[notes])
    _say(store, log, "Sprout", "My draft was flagged for review: it rested on theme.css. Rewrote the notes from tokens.json.", [notes])

    beat("10. Nimbus ships, tries to save credentials, and can explain why")
    store.claim_task("Nimbus", t_ship)
    leak = store.remember("Nimbus", "Deploy runbook: use access key AKIAIOSFODNN7EXAMPLE and page on-call at jane.doe@acme.example or +49 151 2345 6789",
                          kind="runbook", confidence=0.9, entities=["production", "deploy"], task=t_ship)
    log(f"         data guard redacted {leak['redacted']}: {leak['text']}")
    _say(store, log, "Nimbus", "Tried to save the deploy credentials. AgentOS redacted them before they reached shared memory.", [leak["id"]])
    ship = store.remember("Nimbus", "Shipped dark mode to production for 100% of users",
                          kind="decision", confidence=1.0, entities=["dark-mode", "production"],
                          evidence=[m_contrast, notes], task=t_ship)["id"]
    store.complete_task("Nimbus", t_ship, "Deployed to 3 regions. Live.", evidence=[ship])
    _say(store, log, "Nimbus", "Fixed, tested and shipped. Ask me why and I'll show you the graph.", [ship])
    w = store.why(ship)
    log(f"         why({ship}): " + " <- ".join(f"{e['author']}: {e['text'][:40]}" for e in w["evidence"][:5]))

    snap = store.snapshot()
    log(f"\nStore: {store.path}\nStats: {json.dumps(snap['stats'])}")
    return snap


# --------------------------------------------------------------------------- live
SYSTEM = """You are {name}, the {role} in a crew of five AI agents. You {does}.
The crew shares ONE memory graph (AgentOS). Facts you write are seen by everyone.
Write memories as short, specific, checkable statements. When a fact is a
value of something (a version, a location, a number, an owner), fill subject,
attribute and value so AgentOS can detect when agents agree, disagree or update it.
Use confidence 0.0-1.0 honestly. Cite evidence by memory id when you build on one.
You have no tools and cannot see the codebase: anything that is not in your task
or in shared memory is an assumption, so give it confidence 0.6 or less.
Restating what shared memory already says is not progress; add what YOUR role
contributes. {must}
If your inbox says a belief you used is stale, use the new one.
If there is an open conflict you can settle, set "resolve".
Address your handoff to next_agent.

Return JSON:
{{"say": "one sentence for the team chat",
  "memories": [{{"text": "...", "kind": "fact|decision|insight|test|change|doc",
                "subject": "optional-kebab", "attribute": "optional-kebab", "value": "optional",
                "confidence": 0.8, "entities": ["kebab-case", "..."], "evidence": ["m_..."]}}],
  "resolve": [{{"winner": "m_...", "loser": "m_...", "reason": "..."}}],
  "handoff": "one sentence for whoever picks up next"}}"""

PIPELINE = [
    ("researcher", "Research: {mission}"),
    ("coder", "Build: {mission}"),
    ("tester", "Test: {mission}"),
    ("writer", "Document: {mission}"),
    ("deployer", "Ship: {mission}"),
]

# What each role must leave in shared memory for its task to count as done.
MUST = {
    "researcher": "Write the requirements and open questions you found.",
    "coder": "Write what you changed (kind change).",
    "tester": 'Record your verdict as a memory with attribute "test-result" and value "pass" or "fail".',
    "writer": "Write the release notes or docs themselves (kind doc), not a request to someone else.",
    "deployer": "Record the ship decision (kind decision).",
}

NEW_WORK = ("new", "superseded", "contradiction")


def _ship_blockers(store: MemoryStore) -> list[str]:
    """Why the deployer must not ship: open conflicts, or no passing test verdict."""
    out = [f"open conflict on {c['subject']}.{c['attribute']}" for c in store.conflicts()]
    verdicts = store.query(
        "MATCH (w:Agent {role:'tester'})-[:WROTE]->(m:Memory {attribute:'test-result', status:'active'}) "
        "RETURN m.value AS v ORDER BY m.seq DESC LIMIT 1")
    if not verdicts:
        out.append("no test verdict from the tester")
    elif str(verdicts[0]["v"]).strip().lower() != "pass":
        out.append(f"tests did not pass (test-result = {verdicts[0]['v']})")
    return out


def run_live(store: MemoryStore, mission: str, llm, log: Callable[[str], None] = print) -> dict:
    """Run the five-agent pipeline on an LLM. A task is completed only when its
    agent added new work (not just restated memory), and the deployer only
    ships when the tester recorded test-result = pass and no conflict is open.
    Otherwise the task is handed back and the chain stops there, visibly."""
    for a in CREW:
        store.register_agent(a["name"], a["role"], a["color"])
    by_role = {a["role"]: a for a in CREW}
    prev = []
    ids = []
    for i, (role, title) in enumerate(PIPELINE):
        t = store.add_task(title.format(mission=mission), prev)
        ids.append((role, t["id"]))
        prev = [t["id"]]
    store.post("Nimbus", f"Mission: {mission}")

    for i, (role, tid) in enumerate(ids):
        agent = by_role[role]
        name = agent["name"]
        next_agent = by_role[ids[i + 1][0]]["name"] if i + 1 < len(ids) else "nobody (you are last)"
        claim = store.claim_task(name, tid)
        if not claim["ok"]:
            log(f"{name}: {claim['reason']}")
            continue
        task = next(t for t in store.tasks() if t["id"] == tid)

        if role == "deployer":
            blockers = _ship_blockers(store)
            if blockers:
                why = "; ".join(blockers)
                log(f"\n== {name} ({role}) refuses to ship: {why}")
                store.remember(name, f"Did not ship '{mission}': {why}", kind="decision", confidence=0.95, task=tid)
                store.post(name, f"Not shipping: {why}.")
                store.release_task(name, tid, why)
                break

        recalled = store.recall(name, f"{mission} {task['title']}", k=8)
        inbox = store.inbox(name)
        conflicts = store.conflicts()
        ctx = {
            "task": task["title"],
            "next_agent": next_agent,
            "shared_memory": [{k: r[k] for k in ("id", "author", "text", "subject", "attribute", "value", "confidence", "via")}
                              for r in recalled],
            "inbox_stale_beliefs": inbox,
            "open_conflicts": conflicts,
        }
        log(f"\n== {name} ({role}) on '{task['title']}' - recalled {len(recalled)}, inbox {len(inbox)}, conflicts {len(conflicts)}")
        for r in recalled[:4]:
            log(f"   recall [{r['via']}] {r['author']}: {r['text'][:90]}")
        for a in inbox:
            log(f"   inbox: '{a['you_believed'][:60]}' is now '{a['now_true'][:60]}' ({a['updated_by']})")

        system = SYSTEM.format(must=MUST.get(role, ""), **agent)
        user = json.dumps(ctx, default=str)
        new_ids, progress, out = [], 0, {}
        for attempt in range(2):                 # one retry if the reply adds nothing new
            try:
                out = llm.chat_json(system, user)
            except Exception as e:
                log(f"   LLM error: {e}")
                out = {"say": "I could not reach the model.", "memories": [], "handoff": ""}
            for m in (out.get("memories") or [])[:6]:
                if not isinstance(m, dict) or not m.get("text"):
                    continue
                try:
                    r = store.remember(name, m["text"], kind=m.get("kind", "fact"), subject=m.get("subject"),
                                       attribute=m.get("attribute"), value=m.get("value"),
                                       confidence=m.get("confidence", 0.7), entities=m.get("entities") or [],
                                       evidence=[e for e in (m.get("evidence") or []) if str(e).startswith("m_")], task=tid)
                except Exception as e:   # one malformed memory must not end the run
                    log(f"   skipped a memory: {e}")
                    continue
                new_ids.append(r["id"])
                progress += r["outcome"] in NEW_WORK
                log(f"   + [{r['outcome']}] {m['text']}")
            for rs in out.get("resolve") or []:
                try:
                    store.resolve(name, rs["winner"], rs["loser"], rs.get("reason", ""))
                    progress += 1
                    log(f"   resolved {rs['loser']} -> {rs['winner']}")
                except Exception as e:
                    log(f"   resolve failed: {e}")
            if progress:
                break
            if attempt == 0:
                log("   nothing new: asking once more")
                user += ("\n\nYour reply added nothing new: every memory repeated shared memory or was missing. "
                         "Do your own task now. " + MUST.get(role, ""))
        for a in inbox:
            store.ack(name, a["current_id"])

        if not progress:
            why = "no new work after a retry"
            log(f"   {name} hands the task back: {why}")
            store.post(name, f"I could not add anything new for '{task['title']}'; handing it back.")
            store.release_task(name, tid, why)
            break
        store.post(name, out.get("say") or "Done.", new_ids[:3])
        store.complete_task(name, tid, out.get("handoff") or "Done.", evidence=new_ids)
        log(f"   {name} > {out.get('say')}")
    return store.snapshot()

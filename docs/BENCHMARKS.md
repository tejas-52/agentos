# Benchmarks

Measured with `python bench/benchmark.py` (results in [`results.json`](results.json)). The workload is synthetic and seeded, so a rerun gives the same correctness and race numbers. Speed depends on the machine.

Machine: 2 CPU cores, Python 3.13.18, Linux-6.18.44-fc-v1523-x86_64-with-glibc2.39, relate-db 1.6.0, local hashing, 256 dims embedder.

## 1. Do agents answer from current, agreed facts?

5 agents share facts about 160 things (service owners, regions, versions, timeouts, browser minimums):
- 65 facts are later **corrected** by another agent with stronger evidence.
- 17 get a **weaker, wrong** dissenting claim.
- Others get confirmations.

Agents then ask about every thing. Every system sees the same records and queries, and answers with the same rule: top 5 by the same embedding, then the first hit about the thing asked.

| Memory setup | Correct answers | Stale answer after a correction | Misled by a weak dissent | Disagreements flagged | Readers alerted when a fact they read changed |
|---|---|---|---|---|---|
| Private memory per agent | 24.4% | 18.5% | 17.6% | 0.0% | 0.0% |
| Shared vector store (append-only) | 59.4% | 100.0% | 0.0% | 0.0% | 0.0% |
| Shared store, newest wins | 89.4% | 0.0% | 100.0% | 0.0% | 0.0% |
| Shared store, highest confidence wins | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| **AgentOS** | **100.0%** | **0.0%** | **0.0%** | **100.0%** | **100.0%** |

What this shows:
- **Private memory** can't answer two thirds of questions (66.2% unknown), because the fact lives in another agent's head.
- **A shared vector store** answers everything but returns the **old value 100% of the time after a correction**: the original phrasing still ranks highest.
- **"Newest wins"** fixes that, but then **a weaker, wrong claim wins 100% of disputes**.
- **"Highest confidence wins"** gets every answer right, but nobody learns that a disagreement exists (0.0% flagged), and agents who acted on the old fact are never told (0.0% alerted).
- **AgentOS** answers correctly, **flags 100% of disagreements**, and **alerts 100% of the 35 agents** who had read a fact that later changed. Those last two need relationships (`CONTRADICTS`, `READ` → `SUPERSEDES`), which a list of embeddings doesn't have.

## 2. Can two agents take the same task?

200 rounds, 8 agents claiming one task at the same instant (thread barrier).

| Claiming method | Duplicate claims |
|---|---|
| Check-then-act, no transaction (2 ms agent/tool round-trip between check and write) | 1400 (every agent "won", every round) |
| **AgentOS** `claim_task` (one Relate transaction, check-and-set) | **0** |

## 3. Speed and size (single file store)

| | 1,000 memories | 5,000 memories |
|---|---|---|
| Write (remember, incl. supersede/conflict check), median / p95 | 5.96 / 8.04 ms | 10.74 / 17.59 ms |
| Writes per second (one writer) | 164.8 | 91.4 |
| Recall (vector + graph + entity), median / p95 | 27.11 / 31.91 ms | 99.33 / 113.39 ms |
| Stale-belief inbox, median | 0.48 ms | 1.07 ms |
| Reopen the store | 38.3 ms | 158.9 ms |
| File size | 4.0 MB (4,002 B / memory) | 18.3 MB (3,651 B / memory) |

Optimization: the first version of graph expansion was one variable-length Cypher pattern. A topic shared by many memories made it explode: **1,239 ms per recall at 500 memories**. Splitting it into indexed lookups (seed topics, then the top 6 related topics, then at most 6 memories per topic) brought it to **about 20 ms** with the same results. Adding a `(subject, attribute)` index made writes stay flat as the store grows.

## Caveats

- The correctness workload is synthetic and uses structured facts (`subject`, `attribute`, `value`, `confidence`). That's what AgentOS asks agents to write, and in live mode the LLM is prompted for it. Free-text memories are still stored and recalled, but can't be compared for conflicts.
- Confidence comes from the agents. A confidently wrong agent can still supersede a right one. AgentOS records who did it and keeps the old belief and its readers, so `why` and `resolve` can undo it.
- The race baseline is deliberately simple. It stands for any "read the task list, then mark it taken" flow without a transaction, which is common in agent tool calls.

# Working with AgentOS shared memory

This repo is connected to an AgentOS server (`python -m agentos serve`), exposed over MCP as `agentos`.
Other agents use the same memory, so follow these rules.

1. **Pick a name and keep it.** Pass the same `agent` name on every call (for example `claude-code` or `cursor`). Call `register_agent` once with your role.
2. **Before you start a task:** call `inbox` (facts you relied on that have changed), then `recall` with what you're about to do, then `conflicts`.
3. **Claim before you work:** `add_task` if it doesn't exist, then `claim_task`. If the claim is refused, someone else has it. Pick something else and don't duplicate it.
4. **Write down what you learn,** as short checkable facts with `remember`. When a fact has a value (a version, a path, a limit, an owner), fill `subject`, `attribute` and `value`, and set an honest `confidence`. Cite the memory ids you built on in `evidence`.
5. **Never put secrets in memory.** AgentOS redacts keys, tokens, passwords, emails and phone numbers anyway, but don't try.
6. **If you disagree,** write your claim with evidence. Don't delete or overwrite. If an open conflict is yours to settle, `resolve` it and give a reason.
7. **When you finish,** `complete_task` with a one-line handoff note.
8. **To explain a decision,** use `why <memory id>`. To check what you knew at an earlier point, use `believed_at`.

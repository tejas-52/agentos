# Demo video script (1:55)

Setup before recording (1440×900 window):
- Run `python -m agentos serve` (not `--no-reset`: the demo button needs to rebuild the store), then open `http://127.0.0.1:8765/?pace=2.5` (`pace` = seconds per story beat).
- After recording, stop the server and run `git checkout data/agentos.rl`: the button rebuilds the store with new memory ids, and the README's `why m_032ebedc56` needs the committed one.
- Keep a terminal open in the repo folder.
- If your Nebius key works, run the live mission beforehand (see the end) so the transcript exists. It takes about 2 minutes on DeepSeek V4.1 Flash, and Nebius is sometimes overloaded, so don't leave it to the last minute.

| Time | On screen | Voiceover |
|---|---|---|
| 0:00–0:10 | Reload. The mascots land, the fan opens, the headline reveals. | "AI agents working together each keep their own memory. So they repeat work, act on facts that changed, and quietly disagree. AgentOS gives a crew one shared memory, built on Relate." |
| 0:10–0:18 | Scroll to **By the numbers**. | "On the same data, a shared vector store returned the old value after every correction. AgentOS flagged every disagreement, alerted every affected agent, and never let two agents grab the same task." |
| 0:18–0:30 | Scroll to the board and press **Run the demo story**. Point at the Pixel/Jelly lines. | "Five agents ship a dark-mode release. Pixel and Jelly claim the build task at the same instant. It's a Relate transaction, so exactly one wins." |
| 0:30–0:45 | The dashed (replaced) node appears; click **Alerts**. | "Pixel finds the design tokens moved. His fact replaces Mochi's, and everyone who read the old one is told. Sprout's release-notes draft is flagged: it was built on the fact that just changed." |
| 0:45–0:57 | Red dashed edge pulses; click **Conflicts**, then it clears. | "Jelly disagrees about the minimum Safari version, with less confidence. AgentOS keeps both and flags the conflict. Nimbus won't ship until Mochi settles it with evidence." |
| 0:57–1:07 | Click Nimbus's credentials chip; the red **Data guard** box shows. | "Nimbus tries to save an access key, an email and a phone number. They're redacted before they reach memory, so other agents and the model never see them." |
| 1:07–1:20 | Drag the **time slider** back to moment 28, then press **Now**. | "Everything is in the graph, including time. Drag back and you see what each agent believed at that moment, and what was already outdated without them knowing." |
| 1:20–1:35 | Scroll to **Query the crew's memory yourself**; click two presets. | "And this is real Relate, compiled to WebAssembly, running in the browser. Judges can query the crew's memory themselves: who believed what, and the evidence behind the ship decision." |
| 1:35–1:47 | Terminal: `python examples/two_agents.py`. | "Agents in separate processes share it over MCP. Bo corrects Ada, Ada is told, and only one of them wins the task. Claude Code and Cursor connect the same way." |
| 1:47–1:55 | Show `data/agentos.rl` in the file tree, then back to the hero. | "All of it lives in one Relate file you can commit, inspect or push to Neo4j. AgentOS: your agents, finally on the same page." |

**With a working Nebius key:** swap 1:35–1:47 for the live run. Type a mission on the board and press **Run live on Nebius**, or show `docs/live-run.md`. Say: "Here the same crew thinks with a real model on Nebius Token Factory, and AgentOS decides whether each fact it writes is new, confirms, replaces or contradicts what the crew knows. And it won't let them fake it: an agent that only repeats what's already known gets its task handed back, and Nimbus refuses to ship until the tester records a pass."

If the run ends with **"Not shipping: tests did not pass"**, show it: that line is the feature, not a failure.

Live run command:
```bash
python -m agentos check
python -m agentos --store data/live-run.rl crew "Add CSV export to the reports page" --transcript docs/live-run.md
```

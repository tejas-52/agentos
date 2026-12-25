# Contributing to AgentOS

Bug reports, questions, documentation fixes and code are all welcome. AgentOS is early and has one maintainer, so replies can take a few days.

## Set up

You need Python 3.10 or newer. No API key, Docker or database server is needed.

```bash
git clone https://github.com/tejas-52/agentos.git && cd agentos
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q
```

## Before you change code

- For anything larger than a small fix, open an issue first so we can agree on the approach.
- `agentos/store.py` holds the graph model. Every operation runs in one transaction on the single writer thread. Please keep it that way.
- Everything an agent writes is untrusted. New inputs need limits and must pass through `agentos/guard.py`.

## Pull requests

1. Keep each pull request to one change.
2. Add or update a test for changed behaviour.
3. Run `python -m pytest -q`. The same tests run on Linux, macOS and Windows for every pull request.
4. If you change recall or conflict handling, run `python bench/benchmark.py` and include the result.
5. Don't commit a changed `data/agentos.rl` unless the pull request is about the demo store. The demo button rebuilds it; `git checkout data/agentos.rl` restores it.
6. Never commit real keys or personal data. Tests use made-up values.

AI-assisted contributions are fine if you have read, understood and tested the code yourself.

## Good places to start

- An optional real embedding model behind the same `embed()` call in `agentos/embed.py`
- Trying AgentOS with more MCP clients and reporting what breaks
- Making the project installable as a package, including the files in `web/`

By contributing, you agree that your work is released under the [MIT license](LICENSE).

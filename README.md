# caucel

An ORM for vector databases. Describe your data as Python classes, then save, search and evolve it in any supported vector database, with optional enforced data isolation and migrations generated from your classes.

**Status:** phase 1 works (define classes, save, search and filter on Qdrant, with vectors you compute yourself). Auto-embedding and enforced isolation come next.

## Documentation

| Document | What's in it | Read it when... |
|---|---|---|
| [`docs/project-overview.md`](docs/project-overview.md) | What the library is, why it exists, vector databases explained simply, competitors, design decisions, phases | You're new to the project |
| [`docs/how-it-works.html`](docs/how-it-works.html) | Illustrated walkthrough: one search call followed step by step through the code, the layers, connections. Download it and open it in a browser (GitHub shows the source) | You want to see how the code fits together |
| [`docs/api-reference.md`](docs/api-reference.md) | Every class, function and option, with examples (man-page style). The spec: later phases are marked as planned | You're writing code with caucel |
| [`tests/README.md`](tests/README.md) | Every test and what it checks: unit, database, scenarios (shop, RAG documents, photos), fuzz | You're adding a feature or a test |
| [`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md) | How to contribute: setup, checks to run before a pull request, the CI pipeline (security scans and their vulnerability databases, coverage), one-time GitHub settings | You're opening a pull request or setting up the repository |
| [`.github/pull_request_template.md`](.github/pull_request_template.md) | The description every new pull request starts with: why, what changed, how it was tested, and a checklist | You're opening a pull request |
| [`.github/SECURITY.md`](.github/SECURITY.md) | How to report a vulnerability privately, what counts as one, how fast we respond, and how to use caucel safely | You found a security problem |
| [`src/caucel_bench/README.md`](src/caucel_bench/README.md) | The search quality benchmark: the dataset, how Recall@10 and nDCG@10 are calculated (with an example), how the baseline was set and when to change it | You want to know whether a change made search results better or worse |
| [`CLAUDE.md`](CLAUDE.md) | Project context, key decisions and their reasons, and the rules every change follows | You're contributing (with or without Claude Code) |

License: [MIT](LICENSE). You can use, change and share caucel freely, including commercially; keep the copyright notice when you copy or redistribute it.

Runnable entry points: [`scripts/phase0_explore.py`](scripts/phase0_explore.py) shows the problem caucel solves on real data, and [`src/caucel_bench/`](src/caucel_bench/README.md) measures search quality on the LongMemEval benchmark.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev,embed]"
pre-commit install --hook-type commit-msg   # checks commit messages (Conventional Commits)
pytest                             # runs the tests, no database needed
python scripts/phase0_explore.py   # see why the library exists, on real data
python -m caucel_bench.run         # measure search quality on real data
docker compose up -d               # optional: local Qdrant on http://localhost:6333
```

To use it in another project, install it with the extra for your database: `pip install "caucel[qdrant] @ git+https://github.com/ukfungr/caucel"`.

## Planned usage

```python
import caucel
from datetime import datetime
from caucel import VectorModel, Embedded, IsolationKey

class Memory(VectorModel, collection="memories"):
    user_id: str = IsolationKey()
    kind: str
    created_at: datetime
    content: str = Embedded(model="all-MiniLM-L6-v2")

caucel.connect(":memory:")
Memory.create_collection()
Memory(user_id="user-42", kind="fact", created_at=datetime.now(),
       content="Allergic to peanuts").save()

Memory.search("what should I cook tonight?").within("user-42").limit(5).all()
```
